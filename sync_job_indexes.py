
import sqlite3
import chromadb

from sentence_transformers import SentenceTransformer


EMBEDDING_MODEL = "all-MiniLM-L6-v2"
COLLECTION_NAME = "job_embeddings"


def create_document(job):
    return (
        f"Title: {job[1] or ''}. "
        f"Skills: {job[2] or ''}. "
        f"Keywords: {job[3] or ''}. "
        f"Responsibilities: {job[4] or ''}"
    )


def sync_job_indexes(database_path, vector_db_path):

    conn = sqlite3.connect(database_path)

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                JobID,
                Title,
                Skills,
                Keywords,
                Responsibilities
            FROM job_descriptions
            WHERE IsActive = 1
        """)

        jobs = cursor.fetchall()

        job_ids = {
            str(job[0]) for job in jobs
        }

        # ---------------------------------
        # 1. Connect to ChromaDB
        # ---------------------------------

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

        # Remove stale vectors.
        if stale_vector_ids:
            collection.delete(
                ids=stale_vector_ids
            )

        # ---------------------------------
        # 2. Find new or modified jobs
        # ---------------------------------

        changed_jobs = []

        for job in jobs:

            job_id = str(job[0])
            title = str(job[1] or "")
            document = create_document(job)

            previous = existing_by_id.get(job_id)

            if previous:

                if (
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

        # ---------------------------------
        # 3. Update ChromaDB
        # ---------------------------------

        if changed_jobs:

            model = SentenceTransformer(
                EMBEDDING_MODEL
            )

            documents = [
                item[2] for item in changed_jobs
            ]

            embeddings = model.encode(
                documents,
                show_progress_bar=True
            ).tolist()

            collection.upsert(
                ids=[
                    f"job_{item[0]}"
                    for item in changed_jobs
                ],
                embeddings=embeddings,
                documents=documents,
                metadatas=[
                    {
                        "db_job_id": item[0],
                        "title": item[1]
                    }
                    for item in changed_jobs
                ]
            )

        # ---------------------------------
        # 4. Synchronize FTS5
        # ---------------------------------

        cursor.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS
            job_descriptions_fts
            USING fts5(
                JobID UNINDEXED,
                Title,
                Skills,
                Keywords,
                Responsibilities
            )
        """)

        # Rebuild the FTS5 index from SQLite.
        cursor.execute("""
            DELETE FROM job_descriptions_fts
        """)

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
        """, jobs)

        conn.commit()

        # ---------------------------------
        # 5. Verify synchronization
        # ---------------------------------

        cursor.execute("""
            SELECT COUNT(*)
            FROM job_descriptions
            WHERE IsActive = 1
        """)

        sqlite_count = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM job_descriptions_fts
        """)

        fts_count = cursor.fetchone()[0]

        chroma_count = collection.count()

        print("\nINDEX SYNCHRONIZATION REPORT")
        print("=" * 45)

        print("SQLite jobs:", sqlite_count)
        print("Changed ChromaDB documents:", len(changed_jobs))
        print("Removed stale vectors:", len(stale_vector_ids))
        print("Total ChromaDB vectors:", chroma_count)
        print("FTS5 records:", fts_count)

        if not (
            sqlite_count == fts_count == chroma_count
        ):
            raise RuntimeError(
                "Index synchronization failed. "
                "Check the database and vector indexes."
            )

        print("\nAll indexes synchronized successfully!")

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
