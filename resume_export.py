from io import BytesIO

from docx import Document


def build_resume_docx(resume_text):
    if not resume_text.strip():
        raise ValueError("Enter some resume text before exporting.")

    document = Document()
    headings = {"summary", "skills", "projects", "experience", "education"}

    for raw_line in resume_text.splitlines():
        line = raw_line.strip()

        if not line:
            continue

        if line.rstrip(":").lower() in headings:
            document.add_heading(line.rstrip(":"), level=1)
        elif line.startswith(("- ", "• ")):
            document.add_paragraph(line[2:], style="List Bullet")
        else:
            document.add_paragraph(line)

    output = BytesIO()
    document.save(output)
    output.seek(0)
    return output


if __name__ == "__main__":
    sample = """Sample Candidate

Skills
Python, SQL

Projects
- Built a resume checker with Flask.
"""
    word_file = build_resume_docx(sample)

    with open("sample-edited-resume.docx", "wb") as file:
        file.write(word_file.read())

    print("Created sample-edited-resume.docx")