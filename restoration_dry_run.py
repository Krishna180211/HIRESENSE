
import csv
import chromadb
from pathlib import Path

BASE = Path.cwd()

ORIGINAL_PATH = BASE / "vector_db"
TEST_PATH = BASE / "vector_db_step6_test"
BACKUP_PATH = BASE / "vector_db_step6_test_backup_20261213_142051"

CSV_PATH = BASE / "job_id_mapping_audit.csv"

print("\n========== RESTORATION DRY RUN ==========")

# 1. Connect to all three databases (read-only operations)
original_client = chromadb.PersistentClient(
    path=str(ORIGINAL_PATH)
)

test_client = chromadb.PersistentClient(
    path=str(TEST_PATH)
)

backup_client = chromadb.PersistentClient(
    path=str(BACKUP_PATH)
)

original = original_client.get_collection("job_embeddings")
test = test_client.get_collection("job_embeddings")
backup = backup_client.get_collection("job_embeddings")

# 2. Retrieve records
original_data = original.get(
    include=["documents", "embeddings", "metadatas"]
)

test_data = test.get(
    include=["documents", "embeddings", "metadatas"]
)

backup_data = backup.get(
    include=["documents", "embeddings", "metadatas"]
)

print("\nDATABASE COUNTS")
print("Original:", len(original_data["ids"]))
print("Test:", len(test_data["ids"]))
print("Backup:", len(backup_data["ids"]))

# 3. Load mapping
with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
    mappings = list(csv.DictReader(f))

print("\nMAPPING COUNT:", len(mappings))

original_map = {
    vector_id: i
    for i, vector_id in enumerate(original_data["ids"])
}

test_map = {
    vector_id: i
    for i, vector_id in enumerate(test_data["ids"])
}

backup_map = {
    vector_id: i
    for i, vector_id in enumerate(backup_data["ids"])
}

# 4. Validate mapping and restoration targets
errors = []
target_ids = set()

for row in mappings:
    original_id = row["VectorID"]
    rowid = int(row["SQLiteRowID"])
    test_id = f"job_KAGGLE-{rowid:06d}"

    if original_id not in original_map:
        errors.append(f"Missing original: {original_id}")

    if test_id not in test_map:
        errors.append(f"Missing test: {test_id}")

    if original_id not in backup_map and False:
        errors.append(f"Missing original backup: {original_id}")

    if test_id not in backup_map:
        errors.append(f"Missing backup: {test_id}")

    if test_id in target_ids:
        errors.append(f"Duplicate target: {test_id}")

    target_ids.add(test_id)

# 5. Count live vectors
live_ids = [
    vector_id
    for vector_id in test_data["ids"]
    if vector_id.startswith("job_LIVE-")
]

print("\nLIVE VECTOR COUNT:", len(live_ids))

# 6. Verify backup and test IDs
test_ids = set(test_data["ids"])
backup_ids = set(backup_data["ids"])

if test_ids != backup_ids:
    errors.append("Test and backup vector IDs differ")

if len(original_data["ids"]) != 1068:
    errors.append("Original vector count is not 1068")

if len(mappings) != 1068:
    errors.append("Mapping count is not 1068")

if len(target_ids) != 1068:
    errors.append("Unique restoration target count is not 1068")

if len(test_data["ids"]) != 1169:
    errors.append("Test vector count is not 1169")

if len(backup_data["ids"]) != 1169:
    errors.append("Backup vector count is not 1169")

if len(live_ids) != 101:
    errors.append("Live vector count is not 101")

if target_ids & set(live_ids):
    errors.append("Restoration targets overlap with live vectors")

# 7. Final result
print("\n========== VALIDATION RESULTS ==========")
print("Unique Kaggle targets:", len(target_ids))
print("Live vectors:", len(live_ids))
print("Test/backup ID sets match:", test_ids == backup_ids)
print("Validation errors:", len(errors))

for error in errors:
    print("ERROR:", error)

if not errors:
    print("\nDRY RUN PASSED")
    print("No database records were modified.")
else:
    print("\nDRY RUN FAILED")
    print("Do not perform restoration yet.")

print("\n========== DRY RUN COMPLETE ==========")
