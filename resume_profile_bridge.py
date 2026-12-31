import sys
import json
import re
import traceback
from contextlib import redirect_stdout

from profile_fetcher import extract_linkedin_pdf_text
from candidate_ranking import build_candidate_profile
from skill_matching import SKILL_ALIASES, skill_matches


def extract_resume_skills(resume_text):
    return [
        skill
        for skill in SKILL_ALIASES
        if skill_matches(resume_text, skill)
    ]


def extract_experience_years(resume_text):
    patterns = [
        r'(\d+(?:\.\d+)?)\s*\+?\s*years?\s+of\s+experience',
        r'(\d+(?:\.\d+)?)\s*\+?\s*years?\s+experience',
        r'experience\s*[:\-]\s*(\d+(?:\.\d+)?)\s*\+?\s*years?'
    ]

    for pattern in patterns:
        match = re.search(pattern, resume_text, re.IGNORECASE)
        if match:
            return float(match.group(1))

    return None


def extract_resume_projects(resume_text):
    """Extract the Projects section from plain-text resume content."""
    if not resume_text or not resume_text.strip():
        return ""

    project_headings = {
        "projects", "academic projects", "personal projects",
        "technical projects", "selected projects", "key projects",
        "project experience",
    }

    following_headings = {
        "education", "academic background", "experience",
        "work experience", "professional experience",
        "employment history", "internships", "skills",
        "technical skills", "core skills", "certifications",
        "certificates", "achievements", "awards",
        "honors and awards", "publications",
        "positions of responsibility", "extracurricular activities",
        "volunteer experience", "languages", "coursework",
        "summary", "professional summary", "profile",
        "objective", "references",
    }

    def normalize_heading(line):
        cleaned = re.sub(
            r"^\s*(?:\d+(?:\.\d+)*[.)]?\s*)?", "", line
        )
        cleaned = re.sub(r"^\s*[-•▪◦]\s*", "", cleaned)
        return cleaned.strip().strip(":|—–- ").casefold()

    lines = resume_text.replace("\r\n", "\n").replace(
        "\r", "\n"
    ).split("\n")

    start_index = None
    for index, line in enumerate(lines):
        if normalize_heading(line) in project_headings:
            start_index = index + 1
            break

    if start_index is None:
        return ""

    project_lines = []
    for line in lines[start_index:]:
        if normalize_heading(line) in following_headings:
            break
        project_lines.append(line.rstrip())

    return "\n".join(project_lines).strip()



if __name__ == "__main__":
    try:
        pdf_path = sys.argv[1]

        with redirect_stdout(sys.stderr):
            resume_text = extract_linkedin_pdf_text(pdf_path)

        if not resume_text.strip():
            raise ValueError("No readable resume text found.")

        resume_skills = extract_resume_skills(resume_text)
        experience_years = extract_experience_years(resume_text)

        profile = build_candidate_profile(
            resume_text=resume_text,
            project_text=extract_resume_projects(resume_text),
            skills=resume_skills,
            experience_years=experience_years
        )

        profile["resume_skills"] = resume_skills
        profile["github_skills"] = []
        profile["github_skill_evidence"] = []

        print(json.dumps(profile, default=str))

    except Exception:
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
