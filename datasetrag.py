import os
import re
import json
import time
from psycopg.rows import dict_row
import pandas as pd
import chromadb
import numpy as np
from dotenv import load_dotenv

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from profile_fetcher import (
    extract_linkedin_pdf_text,
    get_github_projects,
    extract_github_skills
)
from collections import Counter
from skill_matching import skill_matches
from candidate_ranking import (
    build_candidate_profile,
    rank_jobs_for_candidate,
    rank_jobs_for_query
)

# Load environment variables. Gemini is initialized only when LLM analysis is requested.
load_dotenv()

# Global Model & Path Configs
from project_paths import (
    MAIN_DB_PATH,
    MAIN_VECTOR_DB_PATH,
    TEST_DB_PATH,
    VECTOR_DB_PATH,
    get_postgres_connection
)

csv_path = "archive/job_dataset.csv"
db_path = str(TEST_DB_PATH)
table_name = "job_descriptions"
vector_db_dir = str(VECTOR_DB_PATH)

_embedding_model = None

def get_embedding_model():
    global _embedding_model

    if _embedding_model is None:
        from onnx_embedding import ONNXEmbeddingModel
        print("Loading HireSense ONNX embedding model...")
        _embedding_model = ONNXEmbeddingModel()

    return _embedding_model


def convert_csv_to_sqlite():
    if os.path.exists(db_path):
        return
    conn = sqlite3.connect(db_path)
    chunksize = 50000
    for i, chunk in enumerate(pd.read_csv(csv_path, chunksize=chunksize)):
        chunk.to_sql(table_name, conn, if_exists="append" if i > 0 else "replace", index=False)
    cursor = conn.cursor()
    cursor.execute(f"CREATE INDEX IF NOT EXISTS idx_title ON {table_name} (Title);")
    conn.close()

def build_vector_database(database_path=None, vector_path=None):
    """
    Incrementally sync all SQLite jobs into ChromaDB.
    Existing vectors are preserved; only missing jobs are added.
    """
    database_path = database_path or db_path
    vector_path = vector_path or vector_db_dir
    conn = sqlite3.connect(database_path)
    cursor = conn.cursor()
    cursor.execute(f"""
        SELECT JobID, Title, Skills, Keywords, Responsibilities
        FROM {table_name}
    """)
    rows = cursor.fetchall()
    conn.close()
    chroma_client = chromadb.PersistentClient(path=vector_path)
    collection = chroma_client.get_or_create_collection(
        name="job_embeddings"
    )
    # Get database IDs already represented in ChromaDB.
    existing = collection.get(
        include=["metadatas"]
    )
    existing_job_ids = {
        str(metadata["db_job_id"])
        for metadata in existing["metadatas"]
        if metadata and metadata.get("db_job_id") is not None
    }
    ids = []
    documents = []
    metadatas = []
    for row in rows:
        job_id, title, skills, keywords, responsibilities = row
        job_id = str(job_id)
        # Skip jobs that are already indexed.
        if job_id in existing_job_ids:
            continue
        title = str(title or "")
        skills = str(skills or "")
        keywords = str(keywords or "")
        responsibilities = str(responsibilities or "")
        document = (
            f"Title: {title}. "
            f"Skills: {skills}. "
            f"Keywords: {keywords}. "
            f"Responsibilities: {responsibilities}"
        )

        ids.append(f"job_{job_id}")
        documents.append(document)
        metadatas.append({
            "db_job_id": job_id,
            "title": title
        })
    if ids:
        embeddings = get_embedding_model().encode(
            documents,
            show_progress_bar=True
        ).tolist()

        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas
        )
    print("ChromaDB synchronization completed.")
    print("SQLite jobs:", len(rows))
    print("New vectors added:", len(ids))
    print("Total vectors:", collection.count())


def build_fts5_index(database_path=None):
    """
    Incrementally synchronize SQLite jobs with the FTS5 index.
    Existing indexed records are preserved.
    """

    database_path = database_path or db_path
    conn = sqlite3.connect(database_path)
    cursor = conn.cursor()
    cursor.execute(f"""
        CREATE VIRTUAL TABLE IF NOT EXISTS job_descriptions_fts
        USING fts5(
            JobID UNINDEXED,
            Title,
            Skills,
            Keywords,
            Responsibilities
        );
    """)
    # Get all JobIDs currently indexed in FTS5.
    cursor.execute("""
        SELECT JobID
        FROM job_descriptions_fts
    """)
    indexed_ids = {
        str(row[0]) for row in cursor.fetchall()
    }
    # Get all jobs from the main database.
    cursor.execute(f"""
        SELECT
            JobID,
            Title,
            Skills,
            Keywords,
            Responsibilities
        FROM {table_name}
    """)
    jobs = cursor.fetchall()
    new_jobs = []
    for job in jobs:
        job_id = str(job[0])
        if job_id not in indexed_ids:
            new_jobs.append(job)
    # Insert only jobs missing from FTS5.
    if new_jobs:
        cursor.executemany("""
            INSERT INTO job_descriptions_fts
            (
                JobID,
                Title,
                Skills,
                Keywords,
                Responsibilities
            )
            VALUES (?, ?, ?, ?, ?)
        """, new_jobs)
    conn.commit()
    cursor.execute("""
        SELECT COUNT(*)
        FROM job_descriptions_fts
    """)
    total_fts = cursor.fetchone()[0]
    print("FTS5 synchronization completed.")
    print("SQLite jobs:", len(jobs))
    print("New FTS records added:", len(new_jobs))
    print("Total FTS records:", total_fts)
    conn.close()


def parse_user_query(user_prompt: str):
    prompt_lower = user_prompt.lower()
    if any(term in prompt_lower for term in ["fresher", "entry level", "entry-level", "0-1", "0-2"]):
        return ["Fresher", "Junior"]
    elif any(term in prompt_lower for term in ["senior", "lead", "principal", "5+", "7+"]):
        return ["Senior", "Lead"]
    elif any(term in prompt_lower for term in ["mid", "intermediate", "experienced", "3-5", "2-4"]):
        return ["Experienced", "Mid"]
    return None


def search_jobs_fts5(
    user_query: str,
    limit: int = 20,
    database_path: str = None,
    require_application_url: bool = False,
    location: str = None
):
    """
    Search jobs using PostgreSQL full-text search and the GIN index.
    """

    words = re.findall(
        r'\b[a-zA-Z0-9]+\b',
        user_query.lower()
    )

    stop_words = {
        "i", "am", "looking", "for", "a", "an", "the",
        "with", "and", "or", "in", "on", "to", "want",
        "job", "jobs", "role", "roles", "that", "have"
    }

    keywords = [
        word for word in words
        if word not in stop_words
    ]

    if not keywords:
        return []

    fts_query = " | ".join(keywords)

    conditions = [
        '"IsActive" = 1',
        """
        to_tsvector(
            'english',
            COALESCE("Title", '') || ' ' ||
            COALESCE("Skills", '') || ' ' ||
            COALESCE("Keywords", '') || ' ' ||
            COALESCE("Responsibilities", '')
        ) @@ to_tsquery('english', %s)
        """
    ]

    params = [fts_query]

    if require_application_url:
        conditions.append(
            '"ApplicationURL" IS NOT NULL '
            'AND TRIM("ApplicationURL") != %s'
        )
        params.append("")

    if location and location.strip():
        normalized_location = location.strip().lower()

        if normalized_location in ("india", "in"):
            conditions.append(
                '(LOWER("Location") LIKE %s '
                'OR "Source" IN (\'Adzuna\', \'Jooble\'))'
            )
        elif normalized_location in ("bengaluru", "bangalore"):
            conditions.append(
                '(LOWER("Location") LIKE %s '
                'OR LOWER("Location") LIKE %s)'
            )
            params.extend(["%bengaluru%", "%bangalore%"])

        else:
            conditions.append('LOWER("Location") LIKE %s')
            params.append("%" + normalized_location + "%")

    params.append(limit)

    connection = get_postgres_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT "JobID"
                FROM job_descriptions
                WHERE {}
                ORDER BY ts_rank(
                    to_tsvector(
                        'english',
                        COALESCE("Title", '') || ' ' ||
                        COALESCE("Skills", '') || ' ' ||
                        COALESCE("Keywords", '') || ' ' ||
                        COALESCE("Responsibilities", '')
                    ),
                    to_tsquery('english', %s)
                ) DESC
                LIMIT %s
                """.format(" AND ".join(conditions)),
                params[:-1] + [fts_query, params[-1]]
            )

            return [str(row[0]) for row in cursor.fetchall()]

    except Exception as error:
        print("PostgreSQL keyword search error:", error)
        return []

    finally:
        connection.close()



def query_rag_system_dynamic(
    user_prompt: str,
    top_k: int = 5,
    database_path: str = None,
    vector_database_path: str = None,
    location: str = None,
    job_type: str = None,
    experience_level: str = None,
    source: str = None,
    candidate_profile: dict = None,
    require_application_url: bool = False,
    exclude_kaggle: bool = False
):
    """
    Hybrid job retrieval using:
    1. ChromaDB semantic search
    2. SQLite FTS5 keyword search
    3. Reciprocal Rank Fusion
    4. Strict SQLite filters
    5. SQLite job details retrieval
    """

    database_path = database_path or db_path
    vector_database_path = vector_database_path or vector_db_dir

    # ---------------------------------
    # 1. Semantic search (optional)
    # ---------------------------------

    semantic_job_ids = []
    results = None
    SEMANTIC_DISTANCE_THRESHOLD = 1.25

    if os.getenv("NODE_ENV", "").lower() != "production":
        try:
            chroma_client = chromadb.PersistentClient(
                path=vector_database_path
            )

            collection = chroma_client.get_collection(
                name="job_embeddings"
            )

            total_vectors = collection.count()

            if total_vectors > 0:
                query_embedding = get_embedding_model().encode(
                    [user_prompt]
                ).tolist()

                results = collection.query(
                    query_embeddings=query_embedding,
                    n_results=total_vectors
                )

        except Exception as error:
            print(
                "ChromaDB semantic search unavailable. "
                "Using PostgreSQL keyword fallback:",
                error
            )

    eligible_job_ids = set()

    if require_application_url:
        connection = get_postgres_connection()

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT "JobID"
                    FROM job_descriptions
                    WHERE "IsActive" = 1
                    AND "ApplicationURL" IS NOT NULL
                    AND TRIM("ApplicationURL") != ''
                """)

                eligible_job_ids = {
                    str(row[0]) for row in cursor.fetchall()
                }
        finally:
            connection.close()

    if results is not None:
        semantic_job_ids = [
            str(metadata["db_job_id"])
            for metadata, distance in zip(
                results["metadatas"][0],
                results["distances"][0]
            )
            if (
                metadata
                and metadata.get("db_job_id") is not None
                and distance <= SEMANTIC_DISTANCE_THRESHOLD
                and (
                    not require_application_url
                    or str(metadata["db_job_id"]) in eligible_job_ids
                )
            )
        ]

    # ---------------------------------
    # 2. FTS5 keyword search
    # ---------------------------------

    keyword_job_ids = search_jobs_fts5(
        user_prompt,
        limit=100,
        database_path=database_path,
        require_application_url=require_application_url,
        location=location
    )

    # ---------------------------------
    # 3. Reciprocal Rank Fusion
    # ---------------------------------

    combined_job_ids, rrf_scores = reciprocal_rank_fusion([
        semantic_job_ids,
        keyword_job_ids
    ])

    if not combined_job_ids:
        print("No matching jobs found.")
        return []

    # ---------------------------------
    # ---------------------------------
    # 4. Build PostgreSQL filters
    # ---------------------------------

    conditions = [
        '"JobID" IN ({})'.format(
            ",".join(["%s"] * len(combined_job_ids))
        ),
        '"IsActive" = 1'
    ]

    params = list(combined_job_ids)

    if require_application_url:
        conditions.append(
            '"ApplicationURL" IS NOT NULL '
            'AND TRIM("ApplicationURL") != %s'
        )
        params.append("")

    if location:
        normalized_location = location.strip().lower()

        if normalized_location in ("india", "in"):
            conditions.append(
                '(LOWER("Location") LIKE %s '
                'OR "Source" IN (\'Adzuna\', \'Jooble\'))'
            )
        else:
            conditions.append('LOWER("Location") LIKE %s')

        params.append("%" + normalized_location + "%")

    if job_type:
        if job_type.lower() == "internship":
            conditions.append(
                "LOWER(TRIM(\"JobType\")) = 'internship'"
            )

        elif job_type.lower() in ["full-time", "full time"]:
            conditions.append(
                """
                LOWER("JobType") LIKE '%full-time%'
                OR LOWER("JobType") LIKE '%full time%'
                """
            )

        elif job_type.lower() in ["part-time", "part time"]:
            conditions.append(
                """
                LOWER("JobType") LIKE '%part-time%'
                OR LOWER("JobType") LIKE '%part time%'
                """
            )

        else:
            conditions.append('LOWER("JobType") = %s')
            params.append(job_type.strip().lower())

    if experience_level:
        conditions.append('LOWER("ExperienceLevel") LIKE %s')
        params.append("%" + experience_level.strip().lower() + "%")

    if source:
        conditions.append('LOWER("Source") = %s')
        params.append(source.strip().lower())

    if exclude_kaggle:
        conditions.append(
            'LOWER(COALESCE("Source", %s)) <> %s'
        )
        params.extend(["", "kaggle"])

    # ---------------------------------
    # 5. Retrieve filtered jobs from PostgreSQL
    # ---------------------------------

    connection = get_postgres_connection()

    try:
        with connection.cursor(row_factory=dict_row) as cursor:
            sql_query = """
                SELECT *
                FROM job_descriptions
                WHERE {}
            """.format(
                " AND ".join(
                    "(" + condition + ")"
                    for condition in conditions
                )
            )

            cursor.execute(sql_query, params)
            rows = cursor.fetchall()

    finally:
        connection.close()

    # 6. Preserve RRF ranking
    # ---------------------------------

    jobs_by_id = {
        str(row["JobID"]): dict(row)
        for row in rows
    }

    
    ranked_jobs = [
        jobs_by_id[job_id]
        for job_id in combined_job_ids
        if job_id in jobs_by_id
    ]

    # Normalize RRF scores to a 0-100 scale
    max_rrf_score = max(rrf_scores.values(), default=0)

    for job in ranked_jobs:
        job_id = str(job["JobID"])
        raw_score = rrf_scores.get(job_id, 0)

        if max_rrf_score > 0:
            job["hybrid_score"] = round(
                (raw_score / max_rrf_score) * 100, 2
            )
        else:
            job["hybrid_score"] = 0.0

    # ---------------------------------
    # 7. Candidate-Aware Ranking
    # ---------------------------------

    
    if candidate_profile is not None:

        # Calculate actual ATS scores for retrieved jobs
        ats_scores = {}

        candidate_resume = candidate_profile.get("resume_text") or ""
        candidate_projects = candidate_profile.get("project_text") or ""

        for job in ranked_jobs:
            raw_skills = job.get("Skills") or ""
            raw_keywords = job.get("Keywords") or ""

            job_skills = [
                s.strip()
                for s in re.split(r"[;,]", raw_skills)
                if s.strip()
            ]

            job_keywords = [
                k.strip()
                for k in re.split(r"[;,]", raw_keywords)
                if k.strip()
            ]

            job_description = (
                f"{job.get('Title', '')} "
                f"{raw_skills} "
                f"{job.get('Responsibilities', '')} "
                f"{raw_keywords}"
            )

            skills_dict = {
                "skills": job_skills,
                "domains": job_keywords
            }

            ats_evaluation = calculate_ats_score(
                resume_text=candidate_resume,
                target_skills=job_skills,
                job_description=job_description,
                projects_text=candidate_projects,
                skills_dict=skills_dict,
                github_skills=candidate_profile.get("github_skills", []),
                github_evidence=candidate_profile.get("github_evidence", [])
            )
            job["ats_details"] = ats_evaluation

            job_id = job["JobID"]
            ats_scores[job_id] = ats_evaluation["ats_score"]
            job["ats_score"] = ats_evaluation["ats_score"]

        # Apply candidate-aware ranking using actual ATS scores
        ranked_jobs = rank_jobs_for_candidate(
            candidate_profile,
            ranked_jobs,
            ats_scores=ats_scores
        )

        print("\nCANDIDATE RANKING APPLIED")
        print("ATS scores calculated:", len(ats_scores))
        print("Eligible jobs:", len(ranked_jobs))

    else:
        # Manual searches use the search query, not a fabricated profile.
        ranked_jobs = rank_jobs_for_query(user_prompt, ranked_jobs)
        print("\nMANUAL QUERY RANKING APPLIED")
        print("Query:", user_prompt)
        print("Ranked results:", len(ranked_jobs))


    # ---------------------------------
    # 8. Remove confirmed exact duplicates
    # ---------------------------------

    duplicate_connection = get_postgres_connection()

    try:
        with duplicate_connection.cursor() as cursor:
            cursor.execute("""
                SELECT "JobID1", "JobID2"
                FROM duplicate_pairs
                WHERE "DuplicateType" IN ('Exact', 'Semantic')
                  AND "Classification" = 'High-confidence candidate'
                  AND "LastSeenAt" = (
                      SELECT "LastRunAt"
                      FROM detection_runs
                      WHERE "RunID" = 1
                  )
            """)
            duplicate_rows = cursor.fetchall()
    finally:
        duplicate_connection.close()

    duplicate_adjacency = {}

    for job_id1, job_id2 in duplicate_rows:
        duplicate_adjacency.setdefault(job_id1, set()).add(job_id2)
        duplicate_adjacency.setdefault(job_id2, set()).add(job_id1)

    deduplicated_jobs = []
    processed_duplicate_ids = set()

    for job in ranked_jobs:
        job_id = str(job["JobID"])

        if job_id in duplicate_adjacency:
            stack = [job_id]
            duplicate_group = set()

            while stack:
                current_id = stack.pop()

                if current_id in duplicate_group:
                    continue

                duplicate_group.add(current_id)

                stack.extend(
                    duplicate_adjacency.get(current_id, set())
                    - duplicate_group
                )

            if duplicate_group & processed_duplicate_ids:
                continue

            processed_duplicate_ids.update(duplicate_group)

        deduplicated_jobs.append(job)

    removed_duplicates = len(ranked_jobs) - len(deduplicated_jobs)
    ranked_jobs = deduplicated_jobs

    print("\nDUPLICATE FILTERING")
    print("High-confidence duplicate pairs detected:", len(duplicate_rows))
    print("Duplicate search results removed:", removed_duplicates)
    print("Results remaining:", len(ranked_jobs))

    # Apply top_k after candidate ranking
    ranked_jobs = ranked_jobs[:top_k]


    print("\nHYBRID SEARCH COMPLETED")
    print("-----------------------")
    print("Semantic matches:", len(semantic_job_ids))
    print("Keyword matches:", len(keyword_job_ids))
    print("Combined matches:", len(combined_job_ids))
    print("Filtered matches:", len(ranked_jobs))
    print("Final jobs returned:", len(ranked_jobs))

    print("\nACTIVE FILTERS")
    print("Location:", location or "Any")
    print("Job Type:", job_type or "Any")
    print("Experience:", experience_level or "Any")
    print("Source:", source or "Any")

    return ranked_jobs



def get_job_skills_from_db(db_job_id: str, database_path: str = None) -> dict:
    connection = get_postgres_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT "Skills", "Keywords"
                FROM job_descriptions
                WHERE "JobID" = %s
            """, (db_job_id,))
            row = cursor.fetchone()
    finally:
        connection.close()

    if not row:
        return {"skills": [], "domains": []}

    skills = [
        s.strip()
        for s in re.split(r'[;,]', row[0] or "")
        if s.strip()
    ]

    keywords = [
        k.strip()
        for k in re.split(r'[;,]', row[1] or "")
        if k.strip()
    ]

    return {
        "skills": list(set(skills)),
        "domains": list(set(keywords))
    }



def build_skill_vector_anchor(skills_dict: dict) -> str:
    skills_list = ", ".join(skills_dict.get("skills", []))
    domain_list = ", ".join(skills_dict.get("domains", []))
    anchor_parts = []
    if skills_list:
        anchor_parts.append(f"Demonstrated technical proficiency in software tools, frameworks, and programming languages including: {skills_list}.")
    if domain_list:
        anchor_parts.append(f"Practical project experience applied to domain fields such as: {domain_list}.")
    return " ".join(anchor_parts)


def reciprocal_rank_fusion(result_lists, k=60):
    scores = {}

    for results in result_lists:
        for rank, job_id in enumerate(results, start=1):
            scores[job_id] = scores.get(job_id, 0) + 1 / (k + rank)

    ranked_jobs = sorted(
        scores.items(),
        key=lambda x: x[1],
        reverse=True
    )

    ranked_job_ids = [job_id for job_id, score in ranked_jobs]

    return ranked_job_ids, scores

def detect_resume_sections(resume_text: str) -> list:
    section_patterns = {
        "education": r"(?im)^\s*(?:education|academic background|educational qualifications)\s*:?\s*$",
        "experience": r"(?im)^\s*(?:experience|work experience|professional experience|employment\s+history|internship experience)\s*:?\s*$",
        "skills": r"(?im)^\s*(?:skills|technical skills|core competencies|technical competencies)\s*:?\s*$",
        "projects": r"(?im)^\s*(?:projects|academic projects|personal projects|key projects)\s*:?\s*$"
    }

    found_sections = []

    for section, pattern in section_patterns.items():
        if re.search(pattern, resume_text):
            found_sections.append(section)

    return found_sections

def calculate_project_semantic_skill_match(projects_text: str, skills_dict: dict) -> float:
    if not projects_text or not projects_text.strip():
        return 0.0
    skill_anchor = build_skill_vector_anchor(skills_dict)
    if not skill_anchor.strip():
        return 0.0

    project_embedding = get_embedding_model().encode([projects_text])
    skill_embedding = get_embedding_model().encode([skill_anchor])
    similarity = cosine_similarity(project_embedding, skill_embedding)[0][0]
    return round(float(np.clip(similarity, 0, 1)) * 100, 2)

def calculate_ats_score(
    resume_text: str,
    target_skills: list,
    job_description: str,
    projects_text: str = "",
    skills_dict: dict = None,
    github_skills: list = None,
    github_evidence: list = None
) -> dict:
    github_skill_text = " ".join(github_skills or [])

    full_text = (
        f"{resume_text}\n"
        f"{projects_text}\n"
        f"GitHub source-code skills: {github_skill_text}"
    ).lower()

    matched_skills = []

    for skill in target_skills:
        skill_clean = skill.strip()

        if not skill_clean:
            continue

        if skill_matches(full_text, skill_clean):
            matched_skills.append(skill_clean)

    matched_skills = list(set(matched_skills))

    github_skill_evidence = [
        item for item in (github_evidence or [])
        if item.get("skill", "").lower() in {
            skill.lower() for skill in matched_skills
        }
    ]

    keyword_score = (
        (len(matched_skills) / len(target_skills)) * 100
        if target_skills else 0
    )

    vectorizer = TfidfVectorizer(stop_words='english')
    tfidf_matrix = vectorizer.fit_transform([full_text, job_description])
    similarity_score = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0] * 100

    essential_sections = ['education', 'experience', 'skills', 'projects']
    found_sections = detect_resume_sections(resume_text)
    section_score = (len(found_sections) / len(essential_sections)) * 100

    is_production = os.getenv("NODE_ENV", "").lower() == "production"

    project_semantic_score = (
        calculate_project_semantic_skill_match(projects_text, skills_dict)
        if skills_dict and not is_production else 0.0
    )

    if projects_text.strip():
        if is_production:
            final_score = round(
                (0.40 * keyword_score)
                + (0.45 * similarity_score)
                + (0.15 * section_score), 2
            )
        else:
            final_score = round(
                (0.40 * keyword_score)
                + (0.30 * similarity_score)
                + (0.15 * section_score)
                + (0.15 * project_semantic_score), 2
            )
    else:
        final_score = round(
            (0.50 * keyword_score)
            + (0.35 * similarity_score)
            + (0.15 * section_score), 2
        )

    return {
        "ats_score": final_score,
        "keyword_score": round(keyword_score, 2),
        "similarity_score": round(similarity_score, 2),
        "project_semantic_score": project_semantic_score,
        "matched_skills": matched_skills,
        "github_evidence": github_evidence or [],
        "github_skill_evidence": github_skill_evidence,
        "github_evidence_note": (
            "GitHub evidence indicates source-code patterns found "
            "in public repositories. It does not independently "
            "verify professional proficiency."
        ),
        "missing_skills": list(set(target_skills) - set(matched_skills)),
        "missing_sections": list(set(essential_sections) - set(found_sections))
    }


def generate_llm_analysis(resume_text: str, job_details: dict, ats_data: dict) -> str:
    from google import genai
    from google.genai.errors import ServerError, APIError

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Configure it to use LLM analysis.")

    client = genai.Client(api_key=api_key)

    dynamic_prompt = f"""
You are an expert ATS and HR Consultant. Analyze the candidate's resume against the target job role.

--- TARGET JOB DETAILS ---
Job Title: {job_details.get('Title', 'N/A')}
Required Experience Level: {job_details.get('ExperienceLevel', 'N/A')} ({job_details.get('YearsOfExperience', 'N/A')} years)
Required Skills: {job_details.get('Skills', 'N/A')}
Key Responsibilities: {job_details.get('Responsibilities', 'N/A')}
Focus Keywords: {job_details.get('Keywords', 'N/A')}

--- CALCULATED ATS METRICS ---
Overall Match Score: {ats_data['ats_score']}%
Project Skill Semantic Score: {ats_data['project_semantic_score']}%
Matched Skills Found: {', '.join(ats_data['matched_skills']) if ats_data['matched_skills'] else 'None'}
Missing Critical Skills: {', '.join(ats_data['missing_skills']) if ats_data['missing_skills'] else 'None'}
Missing Sections: {', '.join(ats_data['missing_sections']) if ats_data['missing_sections'] else 'None'}
GitHub Source-Code Evidence:
{json.dumps(ats_data.get('github_skill_evidence', []), indent=2)}

GitHub Evidence Disclaimer:
{ats_data.get('github_evidence_note', '')}
--- CANDIDATE RESUME ---
{resume_text}

--- INSTRUCTIONS ---
Provide a clear, detailed analysis containing:

1. Pros:
   Identify strengths supported by the candidate's resume
   or explicit GitHub source-code evidence.

2. Cons:
   Identify missing skills, structural issues, and weak
   alignment with the target job.

3. Actionable Improvements:
   Give practical recommendations to improve the ATS score.

4. GitHub Evidence Analysis:
   - Identify skills supported by the supplied repository
     and file evidence.
   - Mention the exact repository and file where available.
   - Do not treat runtime dependencies as demonstrated skills.
   - Do not assume Git proficiency merely because public
     repositories exist.
   - Do not claim professional experience from source-code
     evidence alone.
   - Clearly distinguish demonstrated code evidence,
     inferred exposure, and unverified skills.

5. Candidate Information Accuracy:
   - Use only information explicitly supported by the resume
     and supplied candidate data.
   - Do not invent graduation dates, employment history,
     academic status, or achievements.
   - If education dates or status are ambiguous or conflicting,
     report them as unclear instead of making assumptions.
   - Never describe the candidate as currently studying or
     already graduated unless the supplied information confirms it.

Keep the analysis specific to the target job.
Do not fabricate skills, experience, or qualifications.
"""

    candidate_models = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]

    for model_name in candidate_models:
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=dynamic_prompt
                )

                print(f"\nGemini Analysis Generated Successfully | Model: {model_name}")
                return response.text
            except (ServerError, APIError) as e:
                print(f"\nGemini Error | Model: {model_name} | Attempt: {attempt + 1}")
                print(f"Error Details: {repr(e)}")
                time.sleep(2 ** attempt)

    raise RuntimeError("All configured Gemini models failed to respond. Please try again in a few moments.")


# Main Execution Block
if __name__ == "__main__":
    print("HireSense PostgreSQL search engine")
    print("Database: PostgreSQL")
    print("Vector index: ChromaDB")

    github_profile = "https://github.com/Krishna180211"
    linkedin_pdf_path = "/Users/krishnasai/Desktop/HIRESENSE/profile.pdf"

    # Extract actual LinkedIn PDF text
    candidate_resume = extract_linkedin_pdf_text(linkedin_pdf_path)

    # Fetch GitHub public project details separately
    fetched_projects_text = get_github_projects(github_profile)

    # Extract skills and source-code evidence from GitHub
    github_extraction = extract_github_skills(github_profile)
    github_skills = github_extraction.get("skills", [])
    github_evidence = github_extraction.get("evidence", [])

    print("\nGITHUB EXTRACTED SKILLS:")
    print(github_skills)
    print("GITHUB EVIDENCE RECORDS:", len(github_evidence))

    print("=" * 20, "LINKEDIN PROFILE DEBUG", "=" * 20)
    print(candidate_resume)

    print("=" * 20, "GITHUB PROJECTS DEBUG", "=" * 20)
    print(fetched_projects_text)

    # Combine both only for LLM analysis
    enriched_candidate_resume = (
        f"LINKEDIN PROFILE:\n{candidate_resume}\n\n"
        f"GITHUB PUBLIC PROJECTS:\n{fetched_projects_text}"
    )
    # Build candidate profile for ATS-based ranking
    candidate_profile = build_candidate_profile(
        resume_text=candidate_resume,
        project_text=fetched_projects_text,
        skills=github_skills,
        github_evidence=github_evidence,
        experience_years=None,
        preferred_job_type=None
    )

    user_query = "Looking for roles involving Python backend and SQL for a fresher."

    build_fts5_index()

    matched_jobs = query_rag_system_dynamic(
        user_query,
        top_k=3,
        candidate_profile=candidate_profile
    )
    
    if matched_jobs:
        print(f"\nFound {len(matched_jobs)} matching job(s).\n")
        print("\n--- HYBRID SEARCH SCORES ---")

        for job in matched_jobs:
            print(
                job.get("Title"),
                "| Hybrid Score:",
                job.get("hybrid_score")
            )
        all_ats_evaluations = []
        
        for idx, target_job in enumerate(matched_jobs, start=1):
            print(f"\n==================== JOB MATCH #{idx} ====================")
            
            raw_skills = target_job.get("Skills", "")
            parsed_skills_list = [s.strip() for s in re.split(r'[;,]', raw_skills) if s.strip()]
            job_full_text = f"{target_job.get('Title', '')} {target_job.get('Skills', '')} {target_job.get('Responsibilities', '')} {target_job.get('Keywords', '')}"
            
            db_skills_dict = get_job_skills_from_db(target_job.get("JobID"))
            
            ats_evaluation = calculate_ats_score(
                resume_text=candidate_resume,
                target_skills=parsed_skills_list,
                job_description=job_full_text,
                projects_text=fetched_projects_text,
                skills_dict=db_skills_dict,
                github_skills=candidate_profile.get("skills", []),
                github_evidence=candidate_profile.get("github_evidence", [])
            )

            target_job["ats_details"] = ats_evaluation
            all_ats_evaluations.append(ats_evaluation)
            
            print("\n--- JOB DETAILS ---")
            print(f"Job ID: {target_job.get('JobID', 'N/A')}")
            print(f"Title: {target_job.get('Title')} ({target_job.get('ExperienceLevel')})")
            print(f"Skills: {target_job.get('Skills')}")
            
            print("\n--- ATS SCORE METRICS ---")
            print(json.dumps(ats_evaluation, indent=4))
            
            llm_feedback = generate_llm_analysis(enriched_candidate_resume, target_job, ats_evaluation)
            
            print("\n--- INDIVIDUAL JOB ANALYSIS ---")
            print(llm_feedback)
            print("=" * 55)