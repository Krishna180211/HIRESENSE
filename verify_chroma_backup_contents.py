
from pathlib import Path
import chromadb

base = Path.cwd()

source_path = base / "vector_db_step6_test"
backup_path = base / "vector_db_step6_test_backup_20261213_142051"

# Open both databases
source_client = chromadb.PersistentClient(path=str(source_path))
backup_client = chromadb.PersistentClient(path=str(backup_path))

source = source_client.get_collection("job_embeddings")
backup = backup_client.get_collection("job_embeddings")

# Retrieve all records
source_data = source.get(
    include=["documents", "metadatas", "embeddings"]
)

backup_data = backup.get(
    include=["documents", "metadatas", "embeddings"]
)

print("SOURCE VECTORS:", len(source_data["ids"]))
print("BACKUP VECTORS:", len(backup_data["ids"]))

# Create ID-based mappings
source_map = {
    vector_id: i
    for i, vector_id in enumerate(source_data["ids"])
}

backup_map = {
    vector_id: i
    for i, vector_id in enumerate(backup_data["ids"])
}

source_ids = set(source_map)
backup_ids = set(backup_map)

missing_ids = source_ids - backup_ids
extra_ids = backup_ids - source_ids

document_mismatches = []
metadata_mismatches = []
embedding_mismatches = []

# Compare records using their IDs
for vector_id in source_ids & backup_ids:

    i = source_map[vector_id]
    j = backup_map[vector_id]

    if source_data["documents"][i] != backup_data["documents"][j]:
        document_mismatches.append(vector_id)

    if source_data["metadatas"][i] != backup_data["metadatas"][j]:
        metadata_mismatches.append(vector_id)

    source_embedding = list(source_data["embeddings"][i])
    backup_embedding = list(backup_data["embeddings"][j])

    if source_embedding != backup_embedding:
        embedding_mismatches.append(vector_id)

print("\n========== FINAL BACKUP COMPARISON ==========")
print("Missing IDs:", len(missing_ids))
print("Extra IDs:", len(extra_ids))
print("Document mismatches:", len(document_mismatches))
print("Metadata mismatches:", len(metadata_mismatches))
print("Embedding mismatches:", len(embedding_mismatches))

print("\nMissing ID examples:", list(missing_ids)[:5])
print("Embedding mismatch examples:", embedding_mismatches[:5])

if not any([
    missing_ids,
    extra_ids,
    document_mismatches,
    metadata_mismatches,
    embedding_mismatches
]) and len(source_ids) == len(backup_ids) == 1169:
    print("\nSUCCESS: ALL 1169 RECORDS MATCH EXACTLY.")
else:
    print("\nWARNING: BACKUP COMPARISON NEEDS INVESTIGATION.")
