import re
def build_candidate_profile(
    resume_text,
    project_text="",
    skills=None,
    experience_years=None,
    preferred_job_type=None,
    github_evidence=None
):
    """
    Build a candidate profile independently of job retrieval.

    Unknown experience or job-type information remains unknown.
    """

    return {
        "resume_text": resume_text.strip() if resume_text else "",
        "project_text": project_text.strip() if project_text else "",
        "skills": skills or [],
        "github_evidence": github_evidence or [],
        "experience_years": experience_years,
        "preferred_job_type": preferred_job_type
    }


def parse_experience(experience):
    """
    Convert experience strings into (minimum, maximum).

    Examples:
        '0-1'       -> (0, 1)
        '3+'        -> (3, None)
        '2-3 years' -> (2, 3)
        'Unknown'   -> None
    """

    if experience is None:
        return None

    experience = str(experience).strip().lower()

    if not experience or experience in ("unknown", "none", "n/a"):
        return None

    # Normalize different dash characters.
    experience = experience.replace("–", "-").replace("—", "-")

    # Handle ranges such as 0-1 or 2-3 years.
    range_match = re.search(
        r"(\d+(?:\.\d+)?)\s*-\s*(\d+(?:\.\d+)?)",
        experience
    )

    if range_match:
        minimum = float(range_match.group(1))
        maximum = float(range_match.group(2))
        return minimum, maximum

    # Handle values such as 3+ or 5+ years.
    plus_match = re.search(r"(\d+(?:\.\d+)?)\s*\+", experience)

    if plus_match:
        minimum = float(plus_match.group(1))
        return minimum, None

    # Handle a single numeric value such as 0 or 3.
    number_match = re.fullmatch(
        r"(\d+(?:\.\d+)?)(?:\s*years?)?",
        experience
    )

    if number_match:
        value = float(number_match.group(1))
        return value, value

    return None


def check_job_eligibility(candidate_profile, job):
    """
    Check experience compatibility and preferred job type.

    Unknown information does not automatically reject a job.
    A job-type mismatch is a preference mismatch, not a rejection.
    """

    candidate_experience = candidate_profile.get("experience_years")
    job_experience = parse_experience(job.get("YearsOfExperience"))

    job_type = job.get("JobType")
    preferred_type = candidate_profile.get("preferred_job_type")

    # Check experience compatibility.
    if candidate_experience is None or job_experience is None:
        experience_status = "unknown"
    elif candidate_experience < job_experience[0]:
        experience_status = "insufficient"
    else:
        experience_status = "match"

    # Check preferred job type.
    if not job_type or not str(job_type).strip():
        job_type_status = "unknown"
    elif not preferred_type:
        job_type_status = "not_specified"
    elif str(job_type).strip().lower() == str(preferred_type).strip().lower():
        job_type_status = "match"
    else:
        job_type_status = "mismatch"

    # Only insufficient known experience makes the job ineligible.
    eligible = experience_status != "insufficient"

    return {
        "eligible": eligible,
        "experience_status": experience_status,
        "job_type_status": job_type_status
    }


def calculate_experience_score(candidate_profile, job):
    """
    Calculate experience compatibility score from 0 to 100.

    Unknown experience receives a neutral score of 50.
    """

    candidate_experience = candidate_profile.get("experience_years")
    job_experience = parse_experience(job.get("YearsOfExperience"))

    if candidate_experience is None or job_experience is None:
        return 50

    minimum_required = job_experience[0]

    if candidate_experience < minimum_required:
        return 0

    return 100


def rank_jobs_for_candidate(candidate_profile, jobs, ats_scores=None):
    """
    Rank eligible jobs using hybrid relevance, ATS,
    experience compatibility, and job-type preference.

    ats_scores: dictionary mapping JobID to ATS score.
    """

    ats_scores = ats_scores or {}
    ranked_jobs = []

    for job in jobs:
        eligibility = check_job_eligibility(candidate_profile, job)

        # Exclude jobs requiring more experience than the candidate has.
        if not eligibility["eligible"]:
            continue

        hybrid_score = float(job.get("hybrid_score", 50) or 0)

        job_id = job.get("JobID")
        ats_score = float(
            ats_scores.get(job_id, job.get("ats_score", 50))
        )

        experience_score = calculate_experience_score(
            candidate_profile, job
        )

        if eligibility["job_type_status"] == "match":
            job_type_score = 100
        elif eligibility["job_type_status"] == "mismatch":
            job_type_score = 25
        else:
            job_type_score = 50

        final_score = (
            hybrid_score * 0.40
            + ats_score * 0.40
            + experience_score * 0.15
            + job_type_score * 0.05
        )

        ranked_job = job.copy()
        ranked_job["experience_score"] = experience_score
        ranked_job["job_type_score"] = job_type_score
        ranked_job["final_score"] = round(final_score, 2)
        ranked_job["eligibility"] = eligibility

        ranked_jobs.append(ranked_job)

    ranked_jobs.sort(
        key=lambda job: job["final_score"],
        reverse=True
    )

    return ranked_jobs
