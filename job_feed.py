"""Read Jobicy's public feed. Search preferences and résumés never leave Flask."""

import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from threading import Lock
from time import monotonic
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

FEED_URL = "https://jobicy.com/api/jobs?count=100"
FRESH_SECONDS = 3600
STALE_SECONDS = 4 * FRESH_SECONDS
MAX_RESPONSE = 4 * 1024 * 1024
TYPES = {"internship", "full-time", "part-time", "contract"}
LOCATION_ALIASES = {
    "india": ("india", "indian", "asia", "apac", "asia pacific"),
    "usa": ("usa", "us", "united states", "north america"),
    "united states": ("usa", "us", "united states", "north america"),
    "uk": ("uk", "united kingdom", "europe", "emea"),
    "united kingdom": ("uk", "united kingdom", "europe", "emea"),
}
WORD = re.compile(r"[a-z0-9]+(?:[+#]+|\.[a-z0-9]+)*", re.IGNORECASE)
IGNORE = {"a", "and", "the", "with", "for", "remote", "jobs", "job", "role"}
_lock = Lock()
_cache = None
_retry_at = 0


class FeedUnavailable(RuntimeError):
    pass


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1
        elif tag in {"p", "br", "li", "div", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)
        elif tag in {"p", "li", "div", "h1", "h2", "h3", "h4"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain_text(value, limit):
    if not isinstance(value, str):
        return ""
    parser = TextExtractor()
    parser.feed(value[:100000])
    parser.close()
    return "\n".join(clean for line in "".join(parser.parts).splitlines()
                     if (clean := " ".join(line.split())))[:limit]


def safe_listing_url(value):
    if not isinstance(value, str) or len(value) > 2048:
        return ""
    try:
        parts = urlsplit(value)
        if parts.scheme == "https" and parts.netloc.lower() in {
            "jobicy.com", "www.jobicy.com", "jobi.cy", "www.jobi.cy"
        } and parts.path.startswith("/") and len(parts.path) > 1:
            return value
    except ValueError:
        pass
    return ""


def normalize(raw):
    if not isinstance(raw, dict):
        return None
    title = plain_text(raw.get("jobTitle"), 160)
    url = safe_listing_url(raw.get("url"))
    if not title or not url:
        return None
    expiry = raw.get("expiryDate")
    if isinstance(expiry, str):
        try:
            end = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
            if end.tzinfo and end <= datetime.now(timezone.utc):
                return None
        except ValueError:
            pass
    display_types = raw.get("jobType")
    if isinstance(display_types, list):
        display_types = ", ".join(t for t in display_types if isinstance(t, str))
    slugs = raw.get("jobTypeSlugs")
    if not isinstance(slugs, list):
        slugs = re.split(r",\s*", display_types or "") if isinstance(display_types, str) else []
    return {
        "title": title,
        "company": plain_text(raw.get("companyName"), 120) or "Company not listed",
        "location": plain_text(raw.get("jobGeo"), 120) or "Eligibility not listed",
        "url": url,
        "description": plain_text(raw.get("jobDescription") or raw.get("jobExcerpt"), 16000),
        "type": plain_text(display_types, 120),
        "published": plain_text(raw.get("pubDate"), 40),
        "_types": {t.lower().strip().replace(" ", "-") for t in slugs if isinstance(t, str)},
    }


def fetch_feed():
    req = Request(FEED_URL, headers={"Accept": "application/json", "User-Agent": "JobFinderAI/2 (local demo)"})
    with urlopen(req, timeout=7) as response:
        payload = response.read(MAX_RESPONSE + 1)
    if len(payload) > MAX_RESPONSE:
        raise FeedUnavailable("The job feed returned too much data.")
    data = json.loads(payload)
    if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
        raise FeedUnavailable("The job feed returned an unexpected format.")
    seen = set()
    jobs = []
    for raw in data["jobs"][:100]:
        job = normalize(raw)
        if job and job["url"] not in seen:
            seen.add(job["url"])
            jobs.append(job)
    return jobs


def load_feed():
    global _cache, _retry_at
    with _lock:
        now = monotonic()
        if _cache and now - _cache[0] < FRESH_SECONDS:
            return _cache[1], False
        if now < _retry_at:
            if _cache and now - _cache[0] < STALE_SECONDS:
                return _cache[1], True
            raise FeedUnavailable("The live job feed is temporarily unavailable.")
        try:
            jobs = fetch_feed()
        except (OSError, ValueError, FeedUnavailable) as exc:
            _retry_at = monotonic() + 300
            if _cache and now - _cache[0] < STALE_SECONDS:
                return _cache[1], True
            raise FeedUnavailable("The live job feed is unavailable. Try again later or rank pasted jobs.") from exc
        _cache = (monotonic(), jobs)
        _retry_at = 0
        return jobs, False


def words(value):
    return set(WORD.findall(value.casefold())) - IGNORE


def location_match(location, reported):
    if not location or location in {"remote", "anywhere", "worldwide", "any"}:
        return True
    actual = re.sub(r"[^a-z0-9]+", " ", reported.casefold()).strip()
    if any(re.search(rf"\b{token}\b", actual) for token in ("anywhere", "worldwide", "global")):
        return True
    requested = re.sub(r"[^a-z0-9]+", " ", location).strip()
    if not requested:
        return False
    return any(re.search(rf"\b{re.escape(term)}\b", actual)
               for term in LOCATION_ALIASES.get(requested, (requested,)))


def search(resume, role, location, interests, employment_type, find_skills, rank_jobs):
    jobs, stale = load_feed()
    role_words = words(role)
    interest_words = words(interests)
    candidates = []
    for job in jobs:
        if employment_type and employment_type not in job["_types"]:
            continue
        if not location_match(location.casefold().strip(), job["location"]):
            continue
        title_words = words(job["title"])
        all_words = title_words | words(job["description"])
        if role_words and not role_words.intersection(all_words):
            continue
        if interest_words and not interest_words.intersection(all_words):
            continue
        relevance = (6 * len(role_words & title_words) + 2 * len(role_words & all_words)
                     + 3 * len(interest_words & title_words) + len(interest_words & all_words))
        public_job = {k: v for k, v in job.items() if not k.startswith("_")}
        candidates.append((relevance, public_job))
    candidates.sort(key=lambda pair: (pair[0], pair[1]["published"]), reverse=True)
    if resume:
        ranked = rank_jobs(resume, [job for _, job in candidates], find_skills)
        ranked.sort(key=lambda result: (result["score"] is not None, result["score"] or 0), reverse=True)
    else:
        ranked = [{"job": job, "score": None, "matches": [], "missing": []} for _, job in candidates]
    return {"source": "Jobicy", "results": ranked[:20], "stale": stale}