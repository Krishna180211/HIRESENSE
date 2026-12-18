
import sqlite3
import chromadb

from project_paths import TEST_DB_PATH, TEST_VECTOR_DB_PATH


def verify_indexes():

    # 1. Read JobIDs from SQLite
    conn = sqlite3.connect(TEST_DB_PATH)
    cursor = conn.cursor()

    cursor.execute("SELECT JobID FROM job_descriptions")
    sqlite_ids = [str(row[0]) for row in cursor.fetchall()]

    cursor.execute("SELECT JobID FROM job_descriptions_fts")
    fts_ids = [str(row[0]) for row in cursor.fetchall()]

    conn.close()

    # 2. Read JobIDs from ChromaDB
    client = chromadb.PersistentClient(
        path=str(TEST_VECTOR_DB_PATH)
    )

    collection = client.get_collection(
        name="job_embeddings"
    )

    chroma_data = collection.get(
        include=["metadatas"]
    )

    chroma_ids = [
        str(metadata.get("db_job_id", ""))
        for metadata in chroma_data["metadatas"]
    ]

    # 3. Compare indexes
    sqlite_set = set(sqlite_ids)
    fts_set = set(fts_ids)
    chroma_set = set(chroma_ids)

    print("\nINDEX CONSISTENCY REPORT")
    print("=" * 40)

    print("SQLite IDs:", len(sqlite_ids))
    print("FTS5 IDs:", len(fts_ids))
    print("ChromaDB IDs:", len(chroma_ids))

    print("\nMissing from FTS5:", len(sqlite_set - fts_set))
    print("Extra in FTS5:", len(fts_set - sqlite_set))

    print("Missing from ChromaDB:", len(sqlite_set - chroma_set))
    print("Extra in ChromaDB:", len(chroma_set - sqlite_set))

    print("\nDuplicate SQLite IDs:",
          len(sqlite_ids) - len(sqlite_set))

    print("Duplicate FTS5 IDs:",
          len(fts_ids) - len(fts_set))

    print("Duplicate ChromaDB IDs:",
          len(chroma_ids) - len(chroma_set))

    if (
        sqlite_set == fts_set == chroma_set
        and len(sqlite_ids) == len(sqlite_set)
        and len(fts_ids) == len(fts_set)
        and len(chroma_ids) == len(chroma_set)
    ):
        print("\nSUCCESS: All three indexes are consistent!")
    else:
        print("\nERROR: Index inconsistency detected!")


if __name__ == "__main__":
    verify_indexes()
