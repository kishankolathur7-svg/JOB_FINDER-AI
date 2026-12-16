"""Deterministic skill matching and evidence; no external model or network."""

import re

SKILL_ALIASES = {
    "Python": (), "SQL": ("T-SQL",), "Excel": ("Microsoft Excel",),
    "Power BI": ("PowerBI",), "Flask": (), "HTML": ("HTML5",),
    "CSS": ("CSS3",), "JavaScript": ("ECMAScript",), "Java": (),
    "Git": (), "Django": (), "FastAPI": (), "TypeScript": (),
    "React": ("React.js", "ReactJS"), "Node.js": ("NodeJS",),
    "PostgreSQL": ("Postgres",), "MySQL": (), "SQLite": (),
    "MongoDB": (), "Docker": (), "Kubernetes": ("K8s",),
    "AWS": ("Amazon Web Services",), "Azure": ("Microsoft Azure",),
    "Google Cloud": ("GCP",), "Pandas": (), "NumPy": (),
    "scikit-learn": ("sklearn",), "PyTorch": (), "TensorFlow": (),
    "Tableau": (), "REST APIs": ("REST API", "RESTful API", "RESTful APIs"),
    "C++": ("CPP",), "C#": ("C Sharp",), ".NET": (),
}

PATTERNS = {
    skill: re.compile(
        r"(?<![\w+#])(?:" + "|".join(re.escape(x) for x in (skill, *aliases)) +
        r")(?![\w+#])",
        re.IGNORECASE,
    )
    for skill, aliases in SKILL_ALIASES.items()
}

PRACTICE = {
    "Python": "Write a script that reads a CSV, validates bad rows, and outputs a clean summary.",
    "SQL": "Create two small related tables and write JOIN and GROUP BY queries that answer three questions.",
    "Flask": "Build a Flask JSON API with a GET endpoint, input validation, and one test using Flask’s test client.",
    "Excel": "Clean a small dataset, then build a pivot table and chart that answer one question.",
    "Power BI": "Build a small report with a date filter, a trend chart, and one documented measure.",
    "JavaScript": "Build a form that validates input and renders a fetched JSON result.",
    "React": "Build a searchable list component with loading, error, and empty states.",
    "Git": "Create a feature branch, make small commits, and practice merging changes in a test repository.",
    "Pandas": "Profile a CSV, explain missing values, and export a clean dataset.",
    "Docker": "Containerize a small app and document how to build and run it.",
    "PyTorch": "Train a small supervised model and log a validation metric on data it has not seen.",
}

ACTION_LINE = re.compile(
    r"\b(built|created|developed|designed|wrote|automated|analyzed|analysed|"
    r"trained|tested|implemented|deployed|maintained|used|managed|improved)\b",
    re.IGNORECASE,
)


def find_skills(text):
    return [skill for skill, regex in PATTERNS.items() if regex.search(text)]


def evidence_for(resume, matched):
    evidence = {}
    lines = [" ".join(line.split()) for line in resume.splitlines() if line.strip()]
    # Prefer an action line over an isolated skills list.
    lines.sort(key=lambda line: bool(ACTION_LINE.search(line[:160])), reverse=True)
    for skill in matched:
        regex = PATTERNS[skill]
        for clean in lines:
            match = regex.search(clean)
            if match:
                start = max(0, match.start() - 55)
                end = min(len(clean), start + 160)
                evidence[skill] = (
                    ("…" if start else "") + clean[start:end] +
                    ("…" if end < len(clean) else "")
                )
                break
    return evidence


def improvement_tips(matched, missing):
    tips = []
    for skill in missing[:6]:
        exercise = PRACTICE.get(
            skill, f"Complete a small project task that demonstrates {skill} and save the result."
        )
        tips.append({
            "title": f"Build evidence for {skill}",
            "detail": (
                f"If you’ve used {skill}, describe where and what you did. "
                f"If not, try this: {exercise} "
                "Only add it to your résumé after doing the work."
            ),
        })
    if matched:
        tips.append({
            "title": f"Show how you used {matched[0]}",
            "detail": (
                f"Find the line mentioning {matched[0]} and describe the action and outcome. "
                "Use the editor to preview a rewrite; keep only facts you can explain."
            ),
        })
    return tips