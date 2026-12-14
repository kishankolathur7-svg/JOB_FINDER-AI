# JOB_FINDER AI

A local Flask app that helps users compare a résumé with job requirements, improve individual bullets, and rank pasted job listings.

## Features

- **Résumé Checker:** Upload a PDF, DOCX, or TXT résumé. Compare it with a job description to see recognized skills that match or are missing.
- **Résumé Editor:** Edit text, preview a one-bullet AI rewrite, and apply it only after reviewing it. Export the draft as a Word document.
- **Job Finder:** Paste job listings and rank them by overlap with the résumé’s recognized skills.

## Run locally

From the outer `JOB_FINDER AI` folder, using the existing project environment:

```powershell
.\.venv\Scripts\python.exe .\JOB_FINDER-AI\app.py
```

Open <http://127.0.0.1:5052/>.

The rewrite feature uses Qwen3.5-4B INT4 through OpenVINO on an Intel GPU. The model must be available locally at the path configured in `resume_ai.py`.

## Demo

1. Compare a résumé containing **Python and SQL** with a job requiring **Python, SQL, and Flask**. The expected result is **67%**, with Flask missing.
2. Highlight one résumé bullet, preview a rewrite, apply it, and download the updated Word document.
3. Rank two pasted listings: Data Intern (**Python, SQL**) should score **100%**; Backend Intern (**Python, SQL, Flask**) should score **67%**.

## Limitations

The score measures overlap against a fixed skill list. It is not an employer’s ATS score or a hiring prediction. Job listings are entered manually; there is no live job search.