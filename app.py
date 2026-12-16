from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from flask import Flask, jsonify, redirect, request, send_file, url_for
from pypdf import PdfReader

from job_feed import FeedUnavailable, TYPES, search
from job_matcher import rank_jobs
from resume_insights import evidence_for, find_skills, improvement_tips
from resume_export import build_resume_docx
from resume_formats import MAX_CHARACTERS, csv_resume, legacy_word_resume
from rewrite_api import rewrite_api

app = Flask(__name__, static_folder="frontend", static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
app.register_blueprint(rewrite_api)



def extract_resume_text(extension, content):
    if extension == ".csv":
        return csv_resume(content)
    if extension == ".doc":
        return legacy_word_resume(content)
    if extension == ".txt":
        return content.decode("utf-8-sig")

    if extension == ".pdf":
        reader = PdfReader(BytesIO(content))

        if reader.is_encrypted or len(reader.pages) > 10:
            raise ValueError("Use an unlocked PDF with at most 10 pages.")

        return "\n".join(page.extract_text() or "" for page in reader.pages)

    with ZipFile(BytesIO(content)) as archive:
        total_size = sum(item.file_size for item in archive.infolist())

    if total_size > 20 * 1024 * 1024:
        raise ValueError("This Word document is too large to read safely.")

    document = Document(BytesIO(content))
    lines = [paragraph.text for paragraph in document.paragraphs]

    for table in document.tables:
        for row in table.rows:
            lines.append(" | ".join(cell.text for cell in row.cells))

    return "\n".join(lines)


@app.after_request
def privacy_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def home():
    return redirect(url_for("static", filename="html/index.html"))


@app.errorhandler(413)
def request_too_large(_error):
    return jsonify(error="The request is too large. Keep it under 5 MB."), 413


@app.post("/api/upload-resume")
def upload_resume():
    uploaded = request.files.get("resume_file")

    if uploaded is None or not uploaded.filename:
        return jsonify(error="Choose a resume file first."), 400

    extension = Path(uploaded.filename).suffix.lower()

    if extension not in {".csv", ".doc", ".docx", ".pdf", ".txt"}:
        return jsonify(error="Choose a CSV, DOC, DOCX, PDF, or TXT file."), 400

    try:
        text = extract_resume_text(extension, uploaded.read()).strip()
    except UnicodeDecodeError:
        return jsonify(error="Save the text or CSV file with UTF-8 encoding and try again."), 400
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except Exception:
        return jsonify(error="Could not read that file. Try exporting it again or paste the text."), 400

    if not text:
        return jsonify(error="No text found. If this is a scanned PDF, paste the text instead."), 400

    if len(text) > MAX_CHARACTERS:
        return jsonify(error="The extracted résumé is too long."), 400

    return jsonify(text=text)


@app.post("/api/check-match")
def check_match():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify(error="Send the resume and job description as JSON."), 400

    resume = data.get("resume")
    job = data.get("job")

    if not isinstance(resume, str) or not isinstance(job, str):
        return jsonify(error="The resume and job description must be text."), 400

    if not resume.strip() or not job.strip():
        return jsonify(error="Paste both your resume and the job description."), 400

    resume_skills = set(find_skills(resume))
    job_skills = find_skills(job)

    if not job_skills:
        return jsonify(error="No skills from our current list were found in this job description."), 400

    matched = [skill for skill in job_skills if skill in resume_skills]
    missing = [skill for skill in job_skills if skill not in resume_skills]
    score = round(len(matched) / len(job_skills) * 100)

    return jsonify(
        score=score, matched=matched, missing=missing,
        tips=improvement_tips(matched, missing), evidence=evidence_for(resume, matched),
    )


@app.post("/api/export-resume")
def export_resume():
    data = request.get_json(silent=True)
    resume = data.get("resume") if isinstance(data, dict) else None

    if not isinstance(resume, str) or not resume.strip():
        return jsonify(error="Enter some resume text before exporting."), 400

    word_file = build_resume_docx(resume)

    return send_file(
        word_file,
        as_attachment=True,
        download_name="edited-resume.docx",
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )



@app.post("/api/rank-jobs")
def rank_jobs_route():

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send the resume and job listings as JSON."), 400

    resume = data.get("resume")
    jobs = data.get("jobs")
    if not isinstance(resume, str) or not resume.strip():
        return jsonify(error="Paste your resume first."), 400
    if not isinstance(jobs, list) or not 1 <= len(jobs) <= 20:
        return jsonify(error="Add between 1 and 20 job listings."), 400

    clean_jobs = []
    for number, job in enumerate(jobs, start=1):
        if not isinstance(job, dict):
            return jsonify(error=f"Job {number} must have a title and description."), 400
        title = job.get("title")
        description = job.get("description")
        if not isinstance(title, str) or not title.strip():
            return jsonify(error=f"Enter a title for job {number}."), 400
        if not isinstance(description, str) or not description.strip():
            return jsonify(error=f"Enter a description for job {number}."), 400
        clean_jobs.append({"title": title.strip(), "description": description.strip()})

    return jsonify(results=rank_jobs(resume.strip(), clean_jobs, find_skills))


@app.post("/api/search-jobs")
def search_jobs_route():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send your search preferences as JSON."), 400
    fields = {"resume": 100_000, "role": 120, "location": 120, "interests": 240, "employment_type": 30}
    terms = {}
    for field, limit in fields.items():
        value = data.get(field, "")
        if not isinstance(value, str) or len(value) > limit:
            return jsonify(error=f"{field.replace('_', ' ').capitalize()} must be text of at most {limit} characters."), 400
        terms[field] = value.strip()
    if not any(terms.values()):
        return jsonify(error="Enter a role, location, interest, employment type, or résumé first."), 400
    if terms["employment_type"] and terms["employment_type"] not in TYPES:
        return jsonify(error="Choose a supported employment type."), 400
    try:
        return jsonify(search(**terms, find_skills=find_skills, rank_jobs=rank_jobs))
    except FeedUnavailable as exc:
        return jsonify(error=str(exc)), 503


if __name__ == "__main__":
    app.run(port=5052)