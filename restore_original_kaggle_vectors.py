
import csv
import chromadb
from pathlib import Path

BASE = Path.cwd()

ORIGINAL_PATH = BASE / "vector_db"
TEST_PATH = BASE / "vector_db_step6_test"
BACKUP_PATH = BASE / "vector_db_step6_test_backup_20261213_142051"
CSV_PATH = BASE / "job_id_mapping_audit.csv"

BATCH_SIZE = 100


def get_records(collection):
    return collection.get(
        include=["documents", "metadatas", "embeddings"]
    )


def make_map(data):
    return {
        vector_id: i
        for i, vector_id in enumerate(data["ids"])
    }


def same_record(data_a, index_a, data_b, index_b):
    return (
        data_a["documents"][index_a]
        == data_b["documents"][index_b]
        and data_a["metadatas"][index_a]
        == data_b["metadatas"][index_b]
        and list(data_a["embeddings"][index_a])
        == list(data_b["embeddings"][index_b])
    )


print("\n========== KAGGLE RESTORATION ==========")

# Connect only to the original, test, and test-backup stores.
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

original_data = get_records(original)
test_before = get_records(test)
backup_data = get_records(backup)

original_map = make_map(original_data)
test_map = make_map(test_before)
backup_map = make_map(backup_data)

# Basic inventory checks.
if len(original_data["ids"]) != 1068:
    raise RuntimeError("Expected exactly 1,068 original vectors.")

if len(test_before["ids"]) != 1169:
    raise RuntimeError("Expected exactly 1,169 test vectors.")

if len(backup_data["ids"]) != 1169:
    raise RuntimeError("Expected exactly 1,169 backup vectors.")

if set(test_map) != set(backup_map):
    raise RuntimeError("Test and backup vector IDs do not match.")

# Verify the current test collection still matches its backup exactly.
print("\nChecking test collection against backup...")

for vector_id in test_before["ids"]:
    i = test_map[vector_id]
    j = backup_map[vector_id]

    if not same_record(test_before, i, backup_data, j):
        raise RuntimeError(
            f"Test record differs from backup: {vector_id}"
        )

print("Backup verification: PASSED")

# Load and validate mapping.
with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
    mappings = list(csv.DictReader(f))

if len(mappings) != 1068:
    raise RuntimeError("Expected exactly 1,068 CSV mappings.")

target_ids = []
seen_original = set()
seen_targets = set()

for row in mappings:
    original_id = row["VectorID"]
    rowid = int(row["SQLiteRowID"])
    target_id = f"job_KAGGLE-{rowid:06d}"

    if original_id in seen_original:
        raise RuntimeError(f"Duplicate original ID: {original_id}")

    if target_id in seen_targets:
        raise RuntimeError(f"Duplicate target ID: {target_id}")

    if original_id not in original_map:
        raise RuntimeError(f"Original vector missing: {original_id}")

    if target_id not in test_map:
        raise RuntimeError(f"Test vector missing: {target_id}")

    seen_original.add(original_id)
    seen_targets.add(target_id)
    target_ids.append((original_id, target_id))

if len(seen_targets) != 1068:
    raise RuntimeError("Expected 1,068 unique Kaggle targets.")

# Identify live vectors and verify they match the backup.
live_ids = [
    vector_id
    for vector_id in test_before["ids"]
    if vector_id.startswith("job_LIVE-")
]

if len(live_ids) != 101:
    raise RuntimeError(
        f"Expected 101 live vectors, found {len(live_ids)}."
    )

for vector_id in live_ids:
    if not same_record(
        test_before,
        test_map[vector_id],
        backup_data,
        backup_map[vector_id]
    ):
        raise RuntimeError(
            f"Live vector differs from backup: {vector_id}"
        )

if seen_targets.intersection(live_ids):
    raise RuntimeError("Kaggle targets overlap with live vectors.")

print("Original vectors:", len(original_data["ids"]))
print("Kaggle targets:", len(target_ids))
print("Live vectors:", len(live_ids))
print("Backup records:", len(backup_data["ids"]))

# Require explicit confirmation before writing.
print("\nWARNING: This will modify the TEST ChromaDB.")
print("Production databases and SQLite will not be modified.")
confirmation = input(
    "\nType RESTORE 1068 KAGGLE VECTORS to continue: "
)

if confirmation != "RESTORE 1068 KAGGLE VECTORS":
    print("\nCancelled. No records were modified.")
    raise SystemExit(0)

# Restore in batches using original stored documents and embeddings.
# Keep the existing migrated IDs and test metadata.
print("\nStarting restoration...")

for start in range(0, len(target_ids), BATCH_SIZE):
    batch = target_ids[start:start + BATCH_SIZE]

    new_ids = []
    new_documents = []
    new_embeddings = []
    existing_metadatas = []

    for original_id, target_id in batch:
        oi = original_map[original_id]
        ti = test_map[target_id]

        new_ids.append(target_id)
        new_documents.append(
            original_data["documents"][oi]
        )
        new_embeddings.append(
            list(original_data["embeddings"][oi])
        )
        existing_metadatas.append(
            test_before["metadatas"][ti]
        )

    test.update(
        ids=new_ids,
        documents=new_documents,
        embeddings=new_embeddings,
        metadatas=existing_metadatas
    )

    print(
        f"Restored {min(start + len(batch), 1068)}/1068"
    )

# Fetch the updated test collection and verify everything.
print("\nVerifying restored records...")

test_after = get_records(test)
after_map = make_map(test_after)

if len(test_after["ids"]) != 1169:
    raise RuntimeError("Test vector count changed after restoration.")

restored_document_matches = 0
restored_embedding_matches = 0
metadata_preserved = 0

for original_id, target_id in target_ids:
    oi = original_map[original_id]
    ti = after_map[target_id]

    if (
        test_after["documents"][ti]
        == original_data["documents"][oi]
    ):
        restored_document_matches += 1

    if (
        list(test_after["embeddings"][ti])
        == list(original_data["embeddings"][oi])
    ):
        restored_embedding_matches += 1

    old_ti = test_map[target_id]

    if (
        test_after["metadatas"][ti]
        == test_before["metadatas"][old_ti]
    ):
        metadata_preserved += 1

# Verify every live vector is unchanged.
live_unchanged = True

for vector_id in live_ids:
    if not same_record(
        test_before,
        test_map[vector_id],
        test_after,
        after_map[vector_id]
    ):
        live_unchanged = False
        print("LIVE VECTOR CHANGED:", vector_id)

print("\n========== RESTORATION RESULTS ==========")
print("Documents matching original:",
      restored_document_matches, "/ 1068")
print("Embeddings matching original:",
      restored_embedding_matches, "/ 1068")
print("Metadata preserved:",
      metadata_preserved, "/ 1068")
print("Live vectors unchanged:", live_unchanged)
print("Final test vector count:", len(test_after["ids"]))

if (
    restored_document_matches == 1068
    and restored_embedding_matches == 1068
    and metadata_preserved == 1068
    and live_unchanged
    and len(test_after["ids"]) == 1169
):
    print("\nRESTORATION SUCCESSFUL")
else:
    print("\nRESTORATION VERIFICATION FAILED")
    print("Keep the backup. Do not run further migrations.")

print("\n========== COMPLETE ==========")

