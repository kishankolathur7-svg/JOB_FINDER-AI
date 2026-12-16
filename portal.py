"""Start Job Finder AI with the local account and application dashboard."""

import hmac
import os
import re
import secrets
import sqlite3
from datetime import timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from flask import (
    Blueprint, abort, flash, g, redirect, render_template, request, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from app import app
from portal_store import (
    STATUSES, change_status, find_user, get_dashboard, init_database,
    insert_application, insert_user,
)

portal = Blueprint("portal", __name__)
EMAIL = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
DUMMY_HASH = generate_password_hash(secrets.token_urlsafe(32))


def clip(value, limit):
    return (value or "").strip()[:limit]


def listing_url(value):
    if not value:
        return ""
    if len(value) > 2048 or any(c.isspace() or ord(c) < 32 for c in value) or "\\" in value:
        return ""
    try:
        link = urlsplit(value)
        if link.scheme == "https" and link.hostname and not link.username and not link.password:
            return value
    except ValueError:
        pass
    return ""


def next_dashboard(value):
    if not value or len(value) > 6000 or any(ord(c) < 32 for c in value):
        return url_for("portal.dashboard")
    try:
        parts = urlsplit(value)
        if parts.netloc or parts.scheme or parts.path != "/dashboard":
            return url_for("portal.dashboard")
        fields = parse_qs(parts.query, max_num_fields=8)
    except ValueError:
        return url_for("portal.dashboard")
    title = clip(fields.get("title", [""])[0], 160)
    company = clip(fields.get("company", [""])[0], 120)
    url = listing_url(fields.get("url", [""])[0])
    return url_for("portal.dashboard", **{k: v for k, v in {
        "title": title, "company": company, "url": url,
    }.items() if v})


def csrf_token():
    if "portal_csrf" not in session:
        session["portal_csrf"] = secrets.token_urlsafe(32)
    return session["portal_csrf"]


@portal.before_request
def check_request():
    g.portal_user = find_user(user_id=session["user_id"]) if "user_id" in session else None
    if request.method == "POST":
        expected = session.get("portal_csrf", "")
        submitted = request.form.get("csrf_token", "")
        if not expected or not hmac.compare_digest(expected.encode(), submitted.encode()):
            abort(400, "This form expired. Reload the page and try again.")


@portal.after_request
def private_response(response):
    response.headers["Cache-Control"] = "no-store"
    return response


def auth_page(page, target, status=200):
    return render_template(
        "portal.html", page=page, next_path=target,
        csrf_token=csrf_token(), user=g.portal_user,
    ), status


def signin(user_id):
    session.clear()
    session.permanent = True
    session["user_id"] = user_id


@portal.route("/register", methods=["GET", "POST"])
def register():
    target = next_dashboard(request.values.get("next"))
    if g.portal_user is not None:
        return redirect(target)
    if request.method == "GET":
        return auth_page("register", target)
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    if not 1 <= len(name) <= 80 or len(email) > 254 or not EMAIL.fullmatch(email):
        flash("Enter a name and a valid email address.", "error")
        return auth_page("register", target, 400)
    if not 12 <= len(password) <= 128:
        flash("Use a password between 12 and 128 characters.", "error")
        return auth_page("register", target, 400)
    try:
        user_id = insert_user(name, email, generate_password_hash(password))
    except sqlite3.IntegrityError:
        flash("Could not create that account. Try signing in if you registered before.", "error")
        return auth_page("register", target, 400)
    signin(user_id)
    return redirect(target, code=303)


@portal.route("/login", methods=["GET", "POST"])
def login():
    target = next_dashboard(request.values.get("next"))
    if g.portal_user is not None:
        return redirect(target)
    if request.method == "GET":
        return auth_page("login", target)
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    user = find_user(email=email) if len(email) <= 254 else None
    candidate_hash = user["password_hash"] if user is not None else DUMMY_HASH
    if not 1 <= len(password) <= 128 or not check_password_hash(candidate_hash, password) or user is None:
        flash("That email or password didn’t match.", "error")
        return auth_page("login", target, 401)
    signin(user["id"])
    return redirect(target, code=303)


@portal.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("portal.login"), code=303)


@portal.get("/dashboard")
def dashboard():
    if g.portal_user is None:
        return redirect(url_for("portal.login", next=next_dashboard(request.full_path)))
    selected = request.args.get("status", "")
    if selected not in STATUSES:
        selected = ""
    query = clip(request.args.get("q"), 120)
    counts, applications = get_dashboard(g.portal_user["id"], selected, query)
    return render_template(
        "portal.html", page="dashboard", user=g.portal_user, csrf_token=csrf_token(),
        statuses=STATUSES, counts=counts, applications=applications,
        selected_status=selected, query=query,
        prefill={
            "title": clip(request.args.get("title"), 160),
            "company": clip(request.args.get("company"), 120),
            "url": listing_url(request.args.get("url")),
        },
    )


@portal.post("/applications")
def add_application():
    if g.portal_user is None:
        abort(401)
    title = request.form.get("title", "").strip()
    company = request.form.get("company", "").strip()
    raw_url = request.form.get("url", "").strip()
    url = listing_url(raw_url)
    status = request.form.get("status", "Saved")
    notes = request.form.get("notes", "").strip()
    if (not 1 <= len(title) <= 160 or len(company) > 120 or len(notes) > 2000
            or status not in STATUSES or (raw_url and not url)):
        flash("Enter a title, keep notes under 2,000 characters, and use an HTTPS listing link.", "error")
        return redirect(url_for("portal.dashboard", title=clip(title, 160),
                                company=clip(company, 120), url=url), code=303)
    insert_application(g.portal_user["id"], title, company, url, status, notes)
    flash("Job added to your tracker.", "success")
    return redirect(url_for("portal.dashboard"), code=303)


@portal.post("/applications/<int:application_id>/status")
def update_status(application_id):
    if g.portal_user is None:
        abort(401)
    status = request.form.get("status", "")
    note = request.form.get("note", "").strip()
    if status not in STATUSES or len(note) > 1000:
        abort(400, "Choose a valid status and keep your update under 1,000 characters.")
    if not change_status(g.portal_user["id"], application_id, status, note):
        abort(404)
    flash("Application history updated.", "success")
    return redirect(url_for("portal.dashboard"), code=303)


def install_portal(site):
    instance = Path(site.instance_path)
    instance.mkdir(parents=True, exist_ok=True)
    if not site.secret_key:
        key_file = instance / "portal-secret.key"
        try:
            fd = os.open(key_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(secrets.token_hex(32))
        site.secret_key = key_file.read_text(encoding="utf-8").strip()
        if len(site.secret_key) < 32:
            raise RuntimeError("The local portal signing key is empty or invalid.")
    site.config.update(
        SESSION_COOKIE_NAME="job_finder_portal",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
    )
    site.config.setdefault("PORTAL_DATABASE", str(instance / "applications.sqlite3"))
    init_database(site)
    site.register_blueprint(portal)


if __name__ == "__main__":
    install_portal(app)
    app.run(host="127.0.0.1", port=5052)