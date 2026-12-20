"""SQLite storage for accounts, tracked jobs, and their status timelines."""

import sqlite3
from pathlib import Path

from flask import current_app, g

STATUSES = ("Saved", "Applied", "Interview", "Offer", "Rejected", "Withdrawn")


def database():
    if "portal_db" not in g:
        db = sqlite3.connect(current_app.config["PORTAL_DATABASE"], timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        g.portal_db = db
    return g.portal_db


def close_database(_error=None):
    db = g.pop("portal_db", None)
    if db is not None:
        db.close()


def init_database(app):
    path = Path(app.config["PORTAL_DATABASE"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
    app.teardown_appcontext(close_database)
    with app.app_context():
        database().executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                title TEXT NOT NULL, company TEXT NOT NULL, url TEXT NOT NULL,
                status TEXT NOT NULL, notes TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS applications_user
                ON applications(user_id, updated_at);
            CREATE TABLE IF NOT EXISTS application_events (
                id INTEGER PRIMARY KEY,
                application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
                status TEXT NOT NULL, note TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS events_application
                ON application_events(application_id, id);
        """)


def find_user(email=None, user_id=None):
    if email is not None:
        return database().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    return database().execute(
        "SELECT id, email, name FROM users WHERE id = ?", (user_id,)
    ).fetchone()


def insert_user(name, email, password_hash):
    db = database()
    with db:
        row = db.execute(
            "INSERT INTO users(name,email,password_hash) VALUES (?,?,?)",
            (name, email, password_hash),
        )
    return row.lastrowid


def insert_application(user_id, title, company, url, status, notes):
    db = database()
    with db:
        row = db.execute(
            """INSERT INTO applications(user_id,title,company,url,status,notes)
               VALUES (?,?,?,?,?,?)""",
            (user_id, title, company, url, status, notes),
        )
        db.execute(
            """INSERT INTO application_events(application_id,status,note)
               VALUES (?,?,?)""",
            (row.lastrowid, status, "Added to the tracker."),
        )


def change_status(user_id, application_id, status, note):
    db = database()
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute(
            "SELECT status FROM applications WHERE id = ? AND user_id = ?",
            (application_id, user_id),
        ).fetchone()
        if old is None:
            return False
        if old["status"] == status and not note:
            return True
        db.execute(
            """UPDATE applications SET status = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ? AND user_id = ?""",
            (status, application_id, user_id),
        )
        db.execute(
            """INSERT INTO application_events(application_id,status,note)
               VALUES (?,?,?)""",
            (application_id, status, note),
        )
    return True


def get_dashboard(user_id, selected_status, query):
    db = database()
    counts = {status: 0 for status in STATUSES}
    for row in db.execute(
        "SELECT status, COUNT(*) AS total FROM applications WHERE user_id = ? GROUP BY status",
        (user_id,),
    ):
        counts[row["status"]] = row["total"]

    rows = db.execute(
        "SELECT * FROM applications WHERE user_id = ? ORDER BY updated_at DESC, id DESC",
        (user_id,),
    )
    apps = {}
    query = query.casefold()
    for row in rows:
        if selected_status and row["status"] != selected_status:
            continue
        if query and query not in (row["title"] + " " + row["company"]).casefold():
            continue
        apps[row["id"]] = dict(row, history=[])

    if apps:
        events = db.execute(
            """SELECT e.* FROM application_events e
               JOIN applications a ON a.id = e.application_id
               WHERE a.user_id = ? ORDER BY e.id DESC""",
            (user_id,),
        )
        for event in events:
            app = apps.get(event["application_id"])
            if app is not None:
                app["history"].append(dict(event))
    return counts, list(apps.values())