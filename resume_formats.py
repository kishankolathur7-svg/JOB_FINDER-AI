"""Local text extraction for CSV and legacy binary Word documents."""

import csv
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

LEGACY_WORD_HEADER = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
MAX_CHARACTERS = 100_000


def csv_resume(content):
    data = content.decode("utf-8-sig")
    try:
        dialect = csv.Sniffer().sniff(data[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    lines = []
    size = 0
    try:
        for row_num, row in enumerate(csv.reader(StringIO(data, newline=""), dialect, strict=True), 1):
            if row_num > 2500 or len(row) > 50:
                raise ValueError("Use a résumé CSV with at most 2,500 rows and 50 columns.")
            cells = [" ".join(cell.split()) for cell in row if cell.strip()]
            if cells:
                line = " | ".join(cells)
                size += len(line) + 1
                if size > MAX_CHARACTERS:
                    raise ValueError("The extracted résumé is too long.")
                lines.append(line)
    except csv.Error as exc:
        raise ValueError("Could not read this CSV. Save it again as CSV UTF-8.") from exc
    return "\n".join(lines)


def libreoffice_binary():
    custom = os.environ.get("JOB_FINDER_SOFFICE")
    if custom:
        return str(Path(custom).expanduser().resolve()) if Path(custom).expanduser().is_file() else None
    if os.name == "nt":
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        executable = Path(program_files) / "LibreOffice" / "program" / "soffice.com"
        return str(executable) if executable.is_file() else shutil.which("soffice.com")
    return shutil.which("libreoffice") or shutil.which("soffice")


def write_restricted_profile(profile):
    user = profile / "user"
    user.mkdir(parents=True)
    namespace = "http://openoffice.org/2001/registry"
    ET.register_namespace("oor", namespace)
    root = ET.Element(f"{{{namespace}}}items")
    settings = (
        ("/org.openoffice.Office.Common/Security/Scripting", "MacroSecurityLevel", "3"),
        ("/org.openoffice.Office.Writer/Content/Update", "Link", "2"),
    )
    for path, name, value in settings:
        item = ET.SubElement(root, "item", {f"{{{namespace}}}path": path})
        prop = ET.SubElement(item, "prop", {
            f"{{{namespace}}}name": name, f"{{{namespace}}}op": "fuse",
        })
        ET.SubElement(prop, "value").text = value
    ET.ElementTree(root).write(user / "registrymodifications.xcu", encoding="utf-8", xml_declaration=True)


def legacy_word_resume(content):
    if not content.startswith(LEGACY_WORD_HEADER):
        raise ValueError("This isn’t a supported binary .doc file. Open it in Word and save as DOCX.")
    executable = libreoffice_binary()
    if not executable:
        raise ValueError("Legacy .doc needs LibreOffice. Install it locally or save the résumé as .docx or PDF.")
    with TemporaryDirectory(prefix="jobfinder-doc-") as temp:
        base = Path(temp).resolve()
        source = base / "resume.doc"
        source.write_bytes(content)
        profile = base / "profile"
        write_restricted_profile(profile)
        try:
            subprocess.run(
                [executable, f"-env:UserInstallation={profile.as_uri()}", "--headless",
                 "--convert-to", "txt:Text (encoded):UTF8", "--outdir", str(base), str(source)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=25, check=True,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Could not convert this .doc file. Save it as DOCX or PDF and try again.") from exc
        output = base / "resume.txt"
        if not output.is_file() or output.stat().st_size > MAX_CHARACTERS * 4:
            raise ValueError("Could not extract text from this .doc file. Try resaving it as DOCX.")
        text = output.read_text(encoding="utf-8-sig")
        if len(text) > MAX_CHARACTERS:
            raise ValueError("The extracted résumé is too long.")
        return text