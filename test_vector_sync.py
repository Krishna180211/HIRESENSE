
from datasetrag import build_vector_database
import chromadb

TEST_DB = "archive/jobs_database_full_sync_test.db"
TEST_VECTOR_DB = "./vector_db_full_sync_test"
# Synchronize only the isolated test databases.
build_vector_database(TEST_DB, TEST_VECTOR_DB)

client = chromadb.PersistentClient(path=TEST_VECTOR_DB)
collection = client.get_collection("job_embeddings")

print("Final ChromaDB count:", collection.count())

sample = collection.get(
    limit=5,
    include=["metadatas"]
)

print("Sample metadata:")
for metadata in sample["metadatas"]:
    print(metadata)
