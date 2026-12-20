# Job Finder AI

A Flask app for comparing a résumé with a job description, finding skill gaps, and organizing job applications. It also supports local AI-assisted résumé rewrites that you can review before applying.

**[Open the live demo](https://job-finder-ai-2.onrender.com)**

> The Render demo launches the core web app. For the sign-in dashboard, application history, and on-device AI, use the local setup below. Try the public demo with sample data, not a private résumé.

## Features

- **Résumé Checker:** Compare a résumé with a job description to see matched and missing skills, supporting excerpts, and practical tips. The score measures recognized skill overlap; it is not an employer’s ATS score or a prediction of hiring success.
- **Résumé Editor:** Edit a draft and export it to Word. With the optional local model, highlight one bullet, generate a rewrite, review it, and apply or undo it.
- **Job Finder:** Browse remote listings from [Jobicy](https://github.com/Jobicy/remote-jobs-api) or paste job descriptions to rank them without relying on the live feed.
- **Application Dashboard (local):** Sign in, save jobs, add notes, and track stages such as Saved, Applied, Interview, and Offer. The app does not submit applications for you.

## Run locally on Windows

Tested locally with Python 3.13 and PowerShell. For a **new clone**:

```powershell
git clone https://github.com/kishankolathur7-svg/JOB_FINDER-AI.git
cd JOB_FINDER-AI
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe portal.py
```

Open [http://127.0.0.1:5052/](http://127.0.0.1:5052/). The dashboard is at [http://127.0.0.1:5052/dashboard](http://127.0.0.1:5052/dashboard). Flask creates the local SQLite database automatically. If you use a virtual environment in the **parent** folder, use `..\.venv\Scripts\python.exe` instead.

### Optional: enable local AI

Download the [OpenVINO Qwen3.5-2B INT4 model](https://huggingface.co/OpenVINO/Qwen3.5-2B-int4-ov) into a folder outside the repository. Point `JOB_FINDER_MODEL_DIR` to the folder containing `openvino_language_model.xml`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ai.txt
$env:JOB_FINDER_MODEL_DIR = 'C:\path\to\Qwen3.5-2B-int4-ov'
$env:JOB_FINDER_DEVICE = 'GPU'
.\.venv\Scripts\python.exe portal.py
```

Use `CPU` instead of `GPU` if needed. The first request may take longer because the model has to load. The app can still calculate match scores without the model.

## Quick demo

1. In **Check fit**, paste `Skills: Python, SQL` as the résumé and `Required: Python, SQL, Flask` as the job description. Expect **67%**, with Flask listed as missing.
2. In **Edit résumé**, paste a sample bullet and download the draft as a Word document. With local AI enabled, highlight the bullet before generating a suggestion.
3. In the local **Dashboard**, save a sample job, mark it **Applied**, and open its history to see both statuses.

## Tech stack and notes

- Python, Flask, SQLite, HTML, CSS, and JavaScript
- OpenVINO GenAI and Qwen for optional on-device inference
- Jobicy for remote listings; Gunicorn and Render for the web demo
- Supported résumé inputs: TXT, CSV, DOCX, text-based PDF, and legacy DOC when LibreOffice is installed. Scanned PDFs need selectable text or pasted text.
- Keep `instance/`, credentials, model weights, and private résumés out of Git. The local account store keeps password hashes, not plain-text passwords.

Built by [K. Venkey Kishan](https://github.com/kishankolathur7-svg).