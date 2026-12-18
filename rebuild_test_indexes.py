
import chromadb

from project_paths import (
    TEST_DB_PATH,
    TEST_VECTOR_DB_PATH
)

from sync_job_indexes import sync_job_indexes


def rebuild():

    client = chromadb.PersistentClient(
        path=str(TEST_VECTOR_DB_PATH)
    )

    try:
        client.delete_collection(
            name="job_embeddings"
        )
        print("Old test ChromaDB collection deleted.")

    except Exception:
        print("No previous collection to delete.")

    sync_job_indexes(
        database_path=str(TEST_DB_PATH),
        vector_db_path=str(TEST_VECTOR_DB_PATH)
    )


if __name__ == "__main__":
    rebuild()
