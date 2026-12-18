
from typing import TypedDict, Optional

from langgraph.graph import StateGraph, END

from profile_fetcher import (
    extract_linkedin_pdf_text,
    get_github_projects,
    extract_github_skills
)

from candidate_ranking import build_candidate_profile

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
    github_skills = []
    github_skill_evidence = []

    linkedin_pdf_path = state.get("linkedin_pdf_path")
    github_url = state.get("github_url")

    if linkedin_pdf_path:
        resume_text = extract_linkedin_pdf_text(
            linkedin_pdf_path
        )

    if github_url:
        projects = get_github_projects(github_url)

        if isinstance(projects, str):
            project_text = projects
        else:
            project_text = str(projects)

        github_skill_data = extract_github_skills(github_url)

        github_skills = github_skill_data.get("skills", [])
        github_skill_evidence = github_skill_data.get("evidence", [])

    candidate_profile = build_candidate_profile(
        resume_text=resume_text,
        project_text=project_text,
        skills=github_skills,
        experience_years=state.get("experience_years"),
        preferred_job_type=state.get("preferred_job_type")
    )

    candidate_profile["github_skill_evidence"] = github_skill_evidence

    return {
        "resume_text": resume_text,
        "project_text": project_text,
        "github_skills": github_skills,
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
# 4. ANALYZE JOBS NODE
# ==========================================

def analyze_jobs_node(state: HireSenseState) -> dict:

    analyzed_jobs = []
    job_analysis = []

    resume_text = state.get("resume_text", "")

    for job in state.get("jobs", []):

        ats_details = job.get("ats_details", {})

        analysis = generate_llm_analysis(
            resume_text,
            job,
            ats_details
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
