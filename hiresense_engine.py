
import json
from pathlib import Path

from project_paths import TEST_DB_PATH, TEST_VECTOR_DB_PATH

from datasetrag import query_rag_system_dynamic


# Explicit production database configuration
# Explicit test database configuration
TEST_DATABASE = str(TEST_DB_PATH)
TEST_VECTOR_DATABASE = str(TEST_VECTOR_DB_PATH)


def search_jobs(
    query: str,
    top_k: int = 10,
    location: str = None,
    job_type: str = None,
    experience_level: str = None,
    source: str = None,
    candidate_profile: dict = None
):
    """
    Read-only bridge to the existing HireSense retrieval engine.
    Uses production SQLite and ChromaDB paths explicitly.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if not Path(TEST_DATABASE).is_file():
        raise FileNotFoundError(
            f"Production database not found: {TEST_DATABASE}"
        )

    if not Path(TEST_VECTOR_DATABASE).is_dir():
        raise FileNotFoundError(
            f"Production vector database not found: {TEST_VECTOR_DATABASE}"
        )

    if not isinstance(top_k, int) or not 1 <= top_k <= 100:
        raise ValueError("top_k must be an integer between 1 and 100.")

    results = query_rag_system_dynamic(
        user_prompt=query,
        top_k=top_k,
        database_path=TEST_DATABASE,
        vector_database_path=TEST_VECTOR_DATABASE,
        location=location,
        job_type=job_type,
        experience_level=experience_level,
        source=source,
        candidate_profile=candidate_profile
    )

    return json.loads(json.dumps(results, default=str))
