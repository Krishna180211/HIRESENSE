import chromadb
import os

from pathlib import Path
from onnx_embedding import ONNXEmbeddingModel

from project_paths import (
    VECTOR_DB_PATH,
    get_postgres_connection
)


COLLECTION_NAME = "job_embeddings"


def create_document(job):
    return (
        f"Title: {job[1] or ''}. "
        f"Skills: {job[2] or ''}. "
        f"Keywords: {job[3] or ''}. "
        f"Responsibilities: {job[4] or ''}"
    )


def sync_job_indexes(database_path=None, vector_db_path=None):
    if database_path is not None:
        print(
            "Note: database_path is deprecated. "
            "PostgreSQL is now the job database."
        )

    vector_db_path = str(
        vector_db_path or VECTOR_DB_PATH
    )

    connection = get_postgres_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                "JobID",
                "Title",
                "Skills",
                "Keywords",
                "Responsibilities"
            FROM job_descriptions
            WHERE "IsActive" = 1
            ORDER BY "JobID"
        """)

        jobs = cursor.fetchall()

        job_ids = {
            str(job[0]) for job in jobs
        }

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_job_descriptions_search
            ON job_descriptions
            USING GIN (
                to_tsvector(
                    'english',
                    COALESCE("Title", '') || ' ' ||
                    COALESCE("Skills", '') || ' ' ||
                    COALESCE("Keywords", '') || ' ' ||
                    COALESCE("Responsibilities", '')
                )
            )
        """)

        connection.commit()

        client = chromadb.PersistentClient(
            path=vector_db_path
        )

        collection = client.get_or_create_collection(
            name=COLLECTION_NAME
        )

        existing = collection.get(
            include=["metadatas", "documents"]
        )

        existing_by_id = {}
        stale_vector_ids = []

        for chroma_id, metadata, document in zip(
            existing["ids"],
            existing["metadatas"],
            existing["documents"]
        ):
            db_job_id = str(
                metadata.get("db_job_id", "")
            ) if metadata else ""

            if db_job_id not in job_ids:
                stale_vector_ids.append(chroma_id)
                continue

            existing_by_id[db_job_id] = {
                "id": chroma_id,
                "document": document,
                "title": metadata.get("title", "")
            }

        if stale_vector_ids:
            collection.delete(
                ids=stale_vector_ids
            )

        changed_jobs = []

        for job in jobs:
            job_id = str(job[0])
            title = str(job[1] or "")
            document = create_document(job)

            previous = existing_by_id.get(job_id)

            if previous and (
                previous["document"] == document
                and previous["title"] == title
                and previous["id"] == f"job_{job_id}"
            ):
                continue

            changed_jobs.append((
                job_id,
                title,
                document
            ))

        if changed_jobs:
            model = ONNXEmbeddingModel()

            embedding_batch_size = max(
                1,
                int(os.getenv("HIRESENSE_EMBEDDING_BATCH_SIZE", "1"))
            )

            upsert_batch_size = max(
                1,
                int(os.getenv("HIRESENSE_CHROMA_UPSERT_BATCH_SIZE", "32"))
            )

            total_batches = (
                len(changed_jobs) + upsert_batch_size - 1
            ) // upsert_batch_size

            for start in range(0, len(changed_jobs), upsert_batch_size):
                batch = changed_jobs[start:start + upsert_batch_size]

                documents = [item[2] for item in batch]

                embeddings = model.encode(
                    documents,
                    batch_size=embedding_batch_size,
                    show_progress_bar=False
                ).tolist()

                collection.upsert(
                    ids=[f"job_{item[0]}" for item in batch],
                    embeddings=embeddings,
                    documents=documents,
                    metadatas=[
                        {
                            "db_job_id": item[0],
                            "title": item[1]
                        }
                        for item in batch
                    ]
                )

                print(
                    f"ChromaDB upsert batch "
                    f"{start // upsert_batch_size + 1}/{total_batches}"
                )

                del embeddings, documents, batch

        cursor.execute("""
            SELECT COUNT(*)
            FROM job_descriptions
            WHERE "IsActive" = 1
        """)

        postgres_count = cursor.fetchone()[0]
        chroma_count = collection.count()

        print("\nINDEX SYNCHRONIZATION REPORT")
        print("=" * 45)
        print("PostgreSQL jobs:", postgres_count)
        print("Changed ChromaDB documents:", len(changed_jobs))
        print("Removed stale vectors:", len(stale_vector_ids))
        print("Total ChromaDB vectors:", chroma_count)
        print("PostgreSQL GIN index: ready")

        if postgres_count != chroma_count:
            raise RuntimeError(
                "Index synchronization failed. "
                "PostgreSQL and ChromaDB counts do not match."
            )

        print("\nAll indexes synchronized successfully!")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    sync_job_indexes()
