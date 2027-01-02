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
    Score experience compatibility while strongly preferring
    entry-level opportunities for candidates with limited experience.
    Senior jobs remain eligible when experience requirements are unknown.
    """

    candidate_experience = candidate_profile.get("experience_years")
    job_experience = parse_experience(job.get("YearsOfExperience"))

    title = str(job.get("Title") or "").lower()

    senior_keywords = [
        "senior", "sr.", "staff", "principal",
        "lead", "director", "head of"
    ]

    entry_keywords = [
        "intern", "internship", "trainee",
        "graduate", "junior", "entry-level",
        "entry level", "fresher"
    ]

    is_senior = any(word in title for word in senior_keywords)
    is_entry_level = any(word in title for word in entry_keywords)

    if is_senior:
        if candidate_experience is None:
            return 5
        if candidate_experience < 3:
            return 15
        if candidate_experience < 5:
            return 35
        return 65

    if candidate_experience is not None and job_experience is not None:
        minimum_required = job_experience[0]

        if candidate_experience < minimum_required:
            return 0

        return 100

    if is_entry_level:
        return 100

    return 50


def get_job_location_priority(location):
    """
    India-first location grouping:
    0 = India
    1 = identifiable non-India location
    2 = unknown or unspecified location
    """

    if not location or not str(location).strip():
        return 2

    normalized = re.sub(
        r"[^a-z0-9]+",
        " ",
        str(location).lower()
    ).strip()

    if not normalized:
        return 2

    if normalized in {
        "remote", "remote job", "homeoffice",
        "worldwide", "anywhere"
    }:
        return 2

    india_markers = {
        "india",
        "andhra pradesh", "arunachal pradesh",
        "assam", "bihar", "chhattisgarh",
        "goa", "gujarat", "haryana",
        "himachal pradesh", "jharkhand",
        "karnataka", "kerala", "madhya pradesh",
        "maharashtra", "manipur", "meghalaya",
        "mizoram", "nagaland", "odisha",
        "punjab", "rajasthan", "sikkim",
        "tamil nadu", "telangana", "tripura",
        "uttar pradesh", "uttarakhand",
        "west bengal", "delhi", "jammu and kashmir",
        "ladakh", "puducherry",
        "chennai", "nellore", "bengaluru", "bangalore",
        "hyderabad", "mumbai", "pune", "visakhapatnam",
        "vijayawada", "tirupati", "guntur", "kurnool",
        "kadapa", "ongole", "rajahmundry", "kakinada",
        "coimbatore", "madurai", "tiruchirappalli",
        "trichy", "salem", "kochi", "thiruvananthapuram",
        "thiruvananthapuram", "kolkata", "jaipur",
        "lucknow", "noida", "gurugram", "gurgaon",
        "faridabad", "ghaziabad", "ahmedabad", "surat",
        "vadodara", "nagpur", "nashik", "indore",
        "bhopal", "bhubaneswar", "patna", "ranchi",
        "chandigarh", "dehradun"
    }

    padded_location = f" {normalized} "

    if any(
        f" {marker} " in padded_location
        for marker in india_markers
    ):
        return 0

    return 1



def detect_role_families(text):
    """Identify candidate technical role families from profile content."""
    text = str(text or "").lower()

    families = {
        "software": [
            "software engineer", "software developer",
            "backend", "back-end", "python",
            "java", "c++", "c#", "flask", "django",
            "programming", "api development"
        ],
        "ai_ml": [
            "artificial intelligence", "ai engineer", "ai developer",
            "ml engineer", "machine learning engineer",
            "machine learning",
            "deep learning", "agentic ai", "llm",
            "large language model", "rag",
            "retrieval-augmented generation",
            "natural language processing", "nlp",
            "computer vision", "generative ai"
        ],
        "web": [
            "web developer", "web development",
            "frontend", "front-end", "full stack",
            "full-stack", "react", "javascript",
            "html", "css", "node.js", "nodejs"
        ],
        "data": [
            "data engineer", "data analyst",
            "data science", "data scientist",
            "data analytics", "business intelligence",
            "etl", "power bi", "tableau", "sql",
            "databricks"
        ],
        "sales": [
            "sales", "account executive",
            "business development", "sales development",
            "sales representative", "account manager",
            "sales consultant", "revenue generation",
            "quota", "lead generation", "prospecting"
        ]
    }

    return {
        family
        for family, keywords in families.items()
        if any(keyword in text for keyword in keywords)
    }


def detect_job_role_families(title):
    """Classify a job primarily by its title, not generic skill mentions."""
    title = str(title or "").lower()

    unrelated_roles = {
        "sales": [
            "sales", "account executive", "business development",
            "sales representative", "sales consultant"
        ],
        "business_ops": [
            "business operations", "strategic projects",
            "program manager", "business operations associate"
        ],
        "consulting": [
            "solutions consultant", "management consultant",
            "business consultant", "deployment strategist"
        ],
        "economics": [
            "antitrust", "competition economics",
            "economics associate", "economist"
        ],
        "marketing": [
            "marketing", "brand manager", "market research"
        ],
        "human_resources": [
            "human resources", "recruiter", "talent acquisition"
        ]
    }

    for family, keywords in unrelated_roles.items():
        if any(keyword in title for keyword in keywords):
            return {family}

    # Technical family detection is based on the title only.
    return detect_role_families(title)


def rank_jobs_for_query(query, jobs):
    """
    Rank manual search results by job-title relevance, then location,
    then the existing hybrid retrieval score.

    International results remain eligible and are not removed.
    """

    query_text = str(query or "").lower()
    query_families = detect_role_families(query_text)

    ignored_terms = {
        "job", "jobs", "role", "roles", "opportunity", "opportunities",
        "in", "at", "near", "for", "with", "the", "and", "or",
        "remote", "india", "developer", "engineer"
    }

    query_tokens = set(re.findall(r"[a-z0-9+#.]+", query_text))
    query_tokens -= ignored_terms

    def relevance_score(job):
        title = str(job.get("Title") or "").lower()
        title_tokens = set(re.findall(r"[a-z0-9+#.]+", title))

        overlap = 0.0
        if query_tokens:
            overlap = (
                len(query_tokens.intersection(title_tokens))
                / len(query_tokens)
            ) * 100

        job_families = detect_job_role_families(title)
        family_match = bool(query_families.intersection(job_families))

        # A matching technical role family provides meaningful relevance
        # even when the title uses different wording.
        if family_match:
            overlap = max(overlap, 75.0)

        return round(overlap, 2)

    for job in jobs:
        job["query_relevance_score"] = relevance_score(job)

    return sorted(
        jobs,
        key=lambda job: (
            -job["query_relevance_score"],
            get_job_location_priority(job.get("Location")),
            -float(job.get("hybrid_score") or 0)
        )
    )


def calculate_role_relevance_score(candidate_profile, job):
    """
    Compare candidate technical families against the job title.
    Generic skills in a job description cannot turn an unrelated
    business role into a technical role.
    """
    candidate_text = " ".join([
        str(candidate_profile.get("resume_text") or ""),
        str(candidate_profile.get("project_text") or ""),
        " ".join(
            str(skill)
            for skill in candidate_profile.get("skills", [])
        ),
        " ".join(
            str(skill)
            for skill in candidate_profile.get("resume_skills", [])
        ),
        " ".join(
            str(skill)
            for skill in candidate_profile.get("github_skills", [])
        )
    ])

    candidate_families = detect_role_families(candidate_text)
    job_families = detect_job_role_families(job.get("Title"))

    if not candidate_families or not job_families:
        return 50

    if job_families.intersection({
        "sales", "business_ops", "consulting",
        "economics", "marketing", "human_resources"
    }):
        return 5

    if candidate_families.intersection(job_families):
        return 100

    return 20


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

        role_relevance_score = calculate_role_relevance_score(
            candidate_profile, job
        )

        final_score = (
            hybrid_score * 0.35
            + ats_score * 0.35
            + experience_score * 0.15
            + job_type_score * 0.05
            + role_relevance_score * 0.10
        )

        # Additional role-seniority adjustment.
        title = str(job.get("Title") or "").lower()

        senior_keywords = [
            "senior", "sr.", "staff", "principal",
            "lead", "director", "head of"
        ]

        entry_keywords = [
            "intern", "internship", "trainee",
            "graduate", "junior", "entry-level",
            "entry level", "fresher"
        ]

        if any(word in title for word in entry_keywords):
            final_score += 8
        elif any(word in title for word in senior_keywords):
            final_score -= 8

        # Prevent unrelated business roles from ranking highly
        # solely because of generic technical skill overlap.
        if role_relevance_score <= 5:
            final_score = min(final_score, 45)

        final_score = max(0, min(100, final_score))

        ranked_job = job.copy()
        ranked_job["experience_score"] = experience_score
        ranked_job["job_type_score"] = job_type_score
        ranked_job["role_relevance_score"] = role_relevance_score
        ranked_job["final_score"] = round(final_score, 2)
        ranked_job["eligibility"] = eligibility

        # Explain recommendations using existing ranking evidence.
        recommendation_reasons = []
        ats_details = job.get("ats_details") or {}
        matched_skills = ats_details.get("matched_skills") or []

        if matched_skills:
            skill_preview = ", ".join(str(skill) for skill in matched_skills[:4])
            recommendation_reasons.append(
                f"Your resume matches {len(matched_skills)} required skill(s): {skill_preview}."
            )

        if role_relevance_score >= 75:
            recommendation_reasons.append(
                "Strong alignment with your technical role interests."
            )
        elif role_relevance_score <= 25:
            recommendation_reasons.append(
                "This role has limited alignment with your detected role interests."
            )

        if eligibility["experience_status"] == "match":
            recommendation_reasons.append(
                "Your experience meets the stated requirement."
            )
        elif eligibility["experience_status"] == "unknown":
            recommendation_reasons.append(
                "The experience requirement or your experience level is not specified."
            )

        if eligibility["job_type_status"] == "match":
            recommendation_reasons.append(
                "Matches your preferred job type."
            )
        elif eligibility["job_type_status"] == "mismatch":
            recommendation_reasons.append(
                "The job type differs from your stated preference."
            )

        if not recommendation_reasons:
            recommendation_reasons.append(
                "Ranked using resume relevance, ATS match, experience and role fit."
            )

        ranked_job["recommendation_reasons"] = recommendation_reasons

        ranked_jobs.append(ranked_job)

    ranked_jobs.sort(
        key=lambda job: (
            get_job_location_priority(job.get("Location")),
            -job["final_score"]
        )
    )


    return ranked_jobs
