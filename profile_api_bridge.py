"""Small JSON bridge for HireSense resume and GitHub profile analysis."""
import base64
import json
import re
import sys
import tempfile
import traceback
from pathlib import Path
from contextlib import redirect_stdout

from pypdf import PdfReader
from profile_fetcher import extract_github_skills, get_github_projects
from skill_matching import SKILL_ALIASES, skill_matches
from candidate_ranking import build_candidate_profile


def extract_resume(payload):
    raw = base64.b64decode(payload, validate=True)
    if not raw.startswith(b"%PDF"):
        raise ValueError("The uploaded file is not a valid PDF.")
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as temp:
        temp.write(raw)
        path = Path(temp.name)
    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted and reader.decrypt("") == 0:
            raise ValueError("The PDF is password-protected.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
        if not text:
            raise ValueError("No selectable text was found in this PDF. Please upload a text-based resume.")
        skills = sorted(skill for skill in SKILL_ALIASES if skill_matches(text, skill))
        sections = []
        for name, pattern in {
            "education": r"(?im)^\s*(education|academic background)\s*:?[ \t]*$",
            "experience": r"(?im)^\s*(experience|work experience|internship experience)\s*:?[ \t]*$",
            "skills": r"(?im)^\s*(skills|technical skills|core competencies)\s*:?[ \t]*$",
            "projects": r"(?im)^\s*(projects|academic projects|personal projects)\s*:?[ \t]*$",
        }.items():
            if re.search(pattern, text):
                sections.append(name)
        return {"resume_text": text, "skills": skills, "sections": sections,
                "character_count": len(text), "page_count": len(reader.pages)}
    finally:
        path.unlink(missing_ok=True)


def main():
    request = json.load(sys.stdin)
    action = request.get("action")
    with redirect_stdout(sys.stderr):
        if action == "resume":
            result = extract_resume(request.get("resume_base64", ""))
        elif action == "github":
            url = request.get("github_url", "").strip()
            if not re.fullmatch(r"https://(www\.)?github\.com/[A-Za-z0-9-]+/?", url):
                raise ValueError("Enter a valid public GitHub profile URL.")
            data = extract_github_skills(url)
            projects = get_github_projects(url)
            result = {"github_url": url, "skills": data.get("skills", []),
                      "evidence": data.get("evidence", []), "project_text": projects}
        else:
            raise ValueError("Unsupported profile analysis action.")
    print(json.dumps({"success": True, "result": result}, default=str))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps({"success": False, "error": str(exc)}))
        sys.exit(1)
