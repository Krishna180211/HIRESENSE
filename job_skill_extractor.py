
from skill_matching import SKILL_ALIASES, skill_matches


def extract_job_skills(title="", description="", keywords=""):
    """
    Extract only recognized skills explicitly mentioned
    in the job title, description, or keywords.
    """

    job_text = " ".join([
        title or "",
        description or "",
        keywords or ""
    ]).strip()

    if not job_text:
        return ""

    extracted_skills = []

    for skill in SKILL_ALIASES:
        if skill_matches(job_text, skill):
            extracted_skills.append(skill)

    return "; ".join(extracted_skills)
