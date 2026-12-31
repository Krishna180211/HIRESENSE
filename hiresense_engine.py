
import json
from pathlib import Path
from project_paths import VECTOR_DB_PATH

from datasetrag import query_rag_system_dynamic


# Explicit production database configuration
# Explicit test database configuration
VECTOR_DATABASE = str(VECTOR_DB_PATH)


def search_jobs(
    query: str,
    top_k: int = 10,
    location: str = None,
    job_type: str = None,
    experience_level: str = None,
    source: str = None,
    candidate_profile: dict = None,
    require_application_url: bool = False,
    exclude_kaggle: bool = False
):
    """
    Read-only bridge to the existing HireSense retrieval engine.
    Uses PostgreSQL for job data and ChromaDB for semantic search.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if not Path(VECTOR_DATABASE).is_dir():
        raise FileNotFoundError(
            f"Production vector database not found: {VECTOR_DATABASE}"
        )

    if not isinstance(top_k, int) or not 1 <= top_k <= 100:
        raise ValueError("top_k must be an integer between 1 and 100.")

    results = query_rag_system_dynamic(
        user_prompt=query,
        top_k=top_k,
        vector_database_path=VECTOR_DATABASE,
        location=location,
        job_type=job_type,
        experience_level=experience_level,
        source=source,
        candidate_profile=candidate_profile,
        require_application_url=require_application_url,
        exclude_kaggle=exclude_kaggle
    )

    return json.loads(json.dumps(results, default=str))
