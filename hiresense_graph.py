
from collections import Counter
from typing import TypedDict, Optional
from skill_matching import ALIAS_TO_CANONICAL


from langgraph.graph import StateGraph, END

from profile_fetcher import (
    extract_linkedin_pdf_text,
    get_github_projects,
    extract_github_skills
)

from candidate_ranking import build_candidate_profile
from resume_profile_bridge import (
    extract_resume_skills,
    extract_experience_years
)

from datasetrag import (
    query_rag_system_dynamic,
    generate_llm_analysis
)


# ==========================================
# 1. HIRE SENSE SHARED STATE
# ==========================================

class HireSenseState(TypedDict, total=False):

    # User inputs
    user_prompt: str
    linkedin_pdf_path: Optional[str]
    github_url: Optional[str]
    experience_years: Optional[float]
    preferred_job_type: Optional[str]

    # Job filters
    location: Optional[str]
    job_type: Optional[str]
    experience_level: Optional[str]
    source: Optional[str]
    top_k: int

    # Candidate profile
    resume_text: str
    project_text: str
    candidate_profile: dict
    github_skills: list
    github_skill_evidence: list

    # Retrieval and ranking
    jobs: list
    ats_scores: dict
    ranking_results: list

    # Job analysis
    job_analysis: list
    skill_gap_analysis: dict

    # Final output
    final_results: list

    # Error tracking
    error: Optional[str]


# ==========================================
# 2. BUILD PROFILE NODE
# ==========================================


def build_profile_node(state: HireSenseState) -> dict:

    resume_text = ""
    project_text = ""
    resume_skills = []
    github_skills = []
    github_skill_evidence = []

    linkedin_pdf_path = state.get("linkedin_pdf_path")
    github_url = state.get("github_url")

    # Extract resume information
    if linkedin_pdf_path:
        resume_text = extract_linkedin_pdf_text(linkedin_pdf_path)

    resume_skills = extract_resume_skills(resume_text) if resume_text else []

    resume_experience = (
        extract_experience_years(resume_text) if resume_text else None
    )

    # Extract GitHub information
    if github_url:
        projects = get_github_projects(github_url)

        if isinstance(projects, str):
            project_text = projects
        else:
            project_text = str(projects)

        github_skill_data = extract_github_skills(github_url)

        github_skills = github_skill_data.get("skills", [])
        github_skill_evidence = github_skill_data.get("evidence", [])

    # Combine resume and GitHub skills without duplicates
    combined_skills = list(dict.fromkeys(
        ALIAS_TO_CANONICAL.get(
            skill.strip().lower(),
            skill.strip().lower()
        )
        for skill in resume_skills + github_skills
        if isinstance(skill, str) and skill.strip()

    ))

    # Prefer experience extracted from resume
    experience_years = (
        resume_experience
        if resume_experience is not None
        else state.get("experience_years")
    )
    candidate_profile = build_candidate_profile(resume_text=resume_text,project_text=project_text,skills=combined_skills,experience_years=experience_years,preferred_job_type=state.get("preferred_job_type"),github_evidence=github_skill_evidence)

    candidate_profile["resume_skills"] = resume_skills
    candidate_profile["github_skills"] = github_skills
    candidate_profile["skills"] = combined_skills
    candidate_profile["experience_years"] = experience_years
    candidate_profile["github_skill_evidence"] = github_skill_evidence
    candidate_profile["project_text"] = project_text

    return {
        "resume_text": resume_text,
        "project_text": project_text,
        "resume_skills": resume_skills,
        "github_skills": github_skills,
        "skills": combined_skills,
        "experience_years": experience_years,
        "github_skill_evidence": github_skill_evidence,
        "candidate_profile": candidate_profile
    }

# ==========================================
# 3. RETRIEVE AND RANK NODE
# ==========================================

def retrieve_and_rank_node(state: HireSenseState) -> dict:

    jobs = query_rag_system_dynamic(
        user_prompt=state["user_prompt"],
        top_k=state.get("top_k", 5),
        location=state.get("location"),
        job_type=state.get("job_type"),
        experience_level=state.get("experience_level"),
        source=state.get("source"),
        candidate_profile=state["candidate_profile"]
    )

    # Extract ATS scores from existing evaluations.
    ats_scores = {
        job["JobID"]: job.get("ats_score", 0)
        for job in jobs
    }

    # Preserve candidate-aware ranking information.
    ranking_results = [
        {
            "JobID": job.get("JobID"),
            "Title": job.get("Title"),
            "hybrid_score": job.get("hybrid_score"),
            "ats_score": job.get("ats_score"),
            "experience_score": job.get("experience_score"),
            "job_type_score": job.get("job_type_score"),
            "final_score": job.get("final_score"),
            "eligibility": job.get("eligibility")
        }
        for job in jobs
    ]

    return {
        "jobs": jobs,
        "ats_scores": ats_scores,
        "ranking_results": ranking_results
    }

# ==========================================
# 4. SKILL-GAP ANALYSIS NODE
# ==========================================

def skill_gap_analysis_node(state: HireSenseState) -> dict:

    jobs = state.get("jobs", [])

    missing_skill_counts = Counter()
    job_wise_gaps = []

    for job in jobs:
        ats_details = job.get("ats_details", {})

        missing_skills = ats_details.get("missing_skills", [])
        matched_skills = ats_details.get("matched_skills", [])

        for skill in missing_skills:
            if skill and skill.strip():
                missing_skill_counts[skill.strip().lower()] += 1

        job_wise_gaps.append({
            "JobID": job.get("JobID"),
            "Title": job.get("Title"),
            "ats_score": ats_details.get("ats_score", 0),
            "matched_skills": matched_skills,
            "missing_skills": missing_skills
        })

    priority_skills = [
        {
            "skill": skill,
            "job_count": count
        }
        for skill, count in missing_skill_counts.most_common()
    ]

    return {
        "skill_gap_analysis": {
            "total_jobs_analyzed": len(jobs),
            "priority_skills": priority_skills,
            "job_wise_gaps": job_wise_gaps
        }
    }
# ==========================================
# 4. ANALYZE JOBS NODE
# ==========================================
def analyze_jobs_node(state: HireSenseState) -> dict:

    analyzed_jobs = []
    job_analysis = []

    resume_text = state.get("resume_text", "")

    for job in state.get("jobs", []):

        ats_details = job.get("ats_details", {})

        try:
            analysis = generate_llm_analysis(
                resume_text,
                job,
                ats_details
            )

        except Exception as e:
            print(
                f"Gemini analysis skipped for "
                f"{job.get('Title')}: {e}"
            )

            analysis = (
                f"AI analysis temporarily unavailable for this job.\n"
                f"ATS Match Score: {ats_details.get('ats_score', 0)}%\n"
                f"Matched Skills: {', '.join(ats_details.get('matched_skills', []))}\n"
                f"Missing Skills: {', '.join(ats_details.get('missing_skills', []))}\n"
                "Please retry the AI analysis later."
            )

        updated_job = job.copy()
        updated_job["analysis"] = analysis

        analyzed_jobs.append(updated_job)

        job_analysis.append({
            "JobID": job.get("JobID"),
            "Title": job.get("Title"),
            "analysis": analysis
        })

    return {
        "jobs": analyzed_jobs,
        "job_analysis": job_analysis
    }

# ==========================================
# 5. FINAL OUTPUT NODE
# ==========================================

def output_node(state: HireSenseState) -> dict:

    return {
        "final_results": state.get("jobs", [])
    }


# ==========================================
# 6. BUILD LANGGRAPH WORKFLOW
# ==========================================

def build_hiresense_graph():

    workflow = StateGraph(HireSenseState)

    workflow.add_node(
        "build_profile",
        build_profile_node
    )

    workflow.add_node(
        "retrieve_and_rank",
        retrieve_and_rank_node
    )
    workflow.add_node(
        "skill_gap_analysis",
        skill_gap_analysis_node
    )

    workflow.add_node(
        "analyze_jobs",
        analyze_jobs_node
    )

    workflow.add_node(
        "output",
        output_node
    )

    workflow.set_entry_point("build_profile")

    workflow.add_edge(
        "build_profile",
        "retrieve_and_rank"
    )

    workflow.add_edge(
        "retrieve_and_rank",
        "skill_gap_analysis"
    )

    workflow.add_edge(
        "skill_gap_analysis",
        "analyze_jobs"
    )
    workflow.add_edge(
        "analyze_jobs",
        "output"
    )

    workflow.add_edge(
        "output",
        END
    )

    return workflow.compile()


# ==========================================
# 7. COMPILE GRAPH
# ==========================================

hire_sense_graph = build_hiresense_graph()


# ==========================================
# 8. RUN HIRE SENSE
# ==========================================

def run_hiresense(
    user_prompt,
    linkedin_pdf_path=None,
    github_url=None,
    experience_years=None,
    preferred_job_type=None,
    location=None,
    job_type=None,
    experience_level=None,
    source=None,
    top_k=5
):

    initial_state = {
        "user_prompt": user_prompt,
        "linkedin_pdf_path": linkedin_pdf_path,
        "github_url": github_url,
        "experience_years": experience_years,
        "preferred_job_type": preferred_job_type,
        "location": location,
        "job_type": job_type,
        "experience_level": experience_level,
        "source": source,
        "top_k": top_k
    }

    return hire_sense_graph.invoke(initial_state)
