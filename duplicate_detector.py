
import sqlite3
import re
import hashlib
import html
from datetime import datetime, timezone
from itertools import combinations
from sentence_transformers import SentenceTransformer, util
import torch

DB_PATH = "archive/jobs_database_step6_test.db"

MODEL_NAME = "all-MiniLM-L6-v2"

WEIGHTS = {
    "company": 0.25,
    "title": 0.25,
    "description": 0.30,
    "location": 0.10,
    "url": 0.10
}

HIGH_THRESHOLD = 85
REVIEW_THRESHOLD = 65

TITLE_CANDIDATE_THRESHOLD = 0.50
DESCRIPTION_CANDIDATE_THRESHOLD = 0.45

# Additional classification rules
HIGH_DESCRIPTION_THRESHOLD = 0.80
MIN_DESCRIPTION_THRESHOLD = 0.65
MIN_TITLE_COMPATIBILITY = 0.75

model = None


# Cities checked when looking for possible location conflicts.
KNOWN_CITIES = [
    "Chennai", "Pune", "Bangalore", "Bengaluru",
    "Mumbai", "Hyderabad", "Delhi", "New Delhi",
    "Noida", "Gurgaon", "Gurugram", "Kolkata",
    "Ahmedabad", "Jaipur", "Kochi", "Coimbatore",
    "Trivandrum", "Thiruvananthapuram", "Mysore",
    "Mysuru", "Indore", "Lucknow", "Nagpur",
    "London", "Amsterdam", "Lausanne", "Berlin",
    "Paris", "New York", "San Francisco", "Seattle",
    "Toronto", "Singapore", "Sydney", "Melbourne"
]

SENIORITY_TERMS = {
    "intern", "internship", "junior", "jr",
    "senior", "sr", "staff", "lead",
    "principal", "manager", "director"
}


def normalize(value):
    if not value:
        return ""

    value = html.unescape(str(value))
    value = re.sub(r"<[^>]+>", " ", value)

    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9\s]", " ", value)
    value = re.sub(r"\s+", " ", value)

    return value


def similarity(text1, text2):

    text1 = normalize(text1)
    text2 = normalize(text2)

    if not text1 or not text2:
        return None

    if text1 == text2:
        return 1.0

    from difflib import SequenceMatcher

    return SequenceMatcher(None, text1, text2).ratio()


def prepare_description(job):

    return " ".join([
        job["Skills"] or "",
        job["Responsibilities"] or "",
        job["Keywords"] or ""
    ]).strip()


def extract_cities(text):

    text = html.unescape(str(text or "")).lower()

    found = set()

    for city in KNOWN_CITIES:

        pattern = r"\b" + re.escape(city.lower()) + r"\b"

        if re.search(pattern, text):
            found.add(city.lower())

    return found


def extract_seniority(title):

    words = set(normalize(title).split())

    return words.intersection(SENIORITY_TERMS)

def extract_experience(title):
    title = title.lower()

    return set(
        re.findall(
            r"\b\d+\s*(?:to|-)\s*\d+\s*(?:years|yrs)\b|\b\d+\s*\+?\s*(?:years|yrs)\b",
            title
        )
    )


def title_is_compatible(title1, title2):

    title1 = normalize(title1)
    title2 = normalize(title2)

    if not title1 or not title2:
        return False

    title_score = similarity(title1, title2)

    if title_score < MIN_TITLE_COMPATIBILITY:
        return False

    seniority1 = extract_seniority(title1)
    seniority2 = extract_seniority(title2)

    # Internship and regular employment are different role types.
    internship_terms = {"intern", "internship"}

    is_intern1 = bool(seniority1.intersection(internship_terms))
    is_intern2 = bool(seniority2.intersection(internship_terms))

    if is_intern1 != is_intern2:
        return False

    # Other seniority differences are allowed through
    # so compare_jobs() can flag them for manual review.
    return True



def load_jobs(connection):

    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            JobID,
            Title,
            Skills,
            Responsibilities,
            Keywords,
            Company,
            Location,
            ApplicationURL,
            PostedDate
        FROM job_descriptions
        WHERE IsActive = 1
        ORDER BY JobID
    """)

    columns = [column[0] for column in cursor.description]

    return [
        dict(zip(columns, row))
        for row in cursor.fetchall()
    ]



def create_duplicate_table(connection):

    connection.execute("""
        CREATE TABLE IF NOT EXISTS duplicate_pairs (
            PairID TEXT PRIMARY KEY,
            JobID1 TEXT NOT NULL,
            JobID2 TEXT NOT NULL,

            CompanyScore REAL,
            TitleScore REAL,
            DescriptionScore REAL,
            LocationScore REAL,
            URLScore REAL,

            TotalScore REAL,
            DuplicateType TEXT,
            Classification TEXT,
            Warning TEXT,

            ReviewStatus TEXT DEFAULT 'Pending',

            DetectedAt TEXT DEFAULT CURRENT_TIMESTAMP,

            UNIQUE(JobID1, JobID2)
        )
    """)

    connection.commit()


def ensure_detection_tracking(connection):

    # Add LastSeenAt to an existing duplicate_pairs table.
    cursor = connection.cursor()

    cursor.execute("PRAGMA table_info(duplicate_pairs)")

    columns = [
        row[1] for row in cursor.fetchall()
    ]

    if "LastSeenAt" not in columns:
        connection.execute("""
            ALTER TABLE duplicate_pairs
            ADD COLUMN LastSeenAt TEXT
        """)
    connection.execute("""
        UPDATE duplicate_pairs
        SET LastSeenAt = DetectedAt
        WHERE LastSeenAt IS NULL
        OR LastSeenAt = ''
    """)

    # Store the timestamp of the latest detection run.
    connection.execute("""
        CREATE TABLE IF NOT EXISTS detection_runs (
            RunID INTEGER PRIMARY KEY CHECK (RunID = 1),
            LastRunAt TEXT NOT NULL
        )
    """)



def create_embeddings(jobs):

    global model

    if model is None:
        model = SentenceTransformer(MODEL_NAME)

    all_job_embeddings = []

    for job in jobs:

        description = prepare_description(job)

        if not description:
            description = "No description available"

        # Tokenize the complete description without truncation.
        tokens = model.tokenizer(
            description,
            add_special_tokens=False
        )["input_ids"]

        # Keep each chunk within the model's 256-token limit.
        chunk_size = model.max_seq_length - 2

        chunks = [
            tokens[i:i + chunk_size]
            for i in range(0, len(tokens), chunk_size)
        ]

        chunk_embeddings = []

        for chunk in chunks:

            chunk_text = model.tokenizer.decode(
                chunk,
                skip_special_tokens=True
            )

            embedding = model.encode(
                chunk_text,
                convert_to_tensor=True,
                show_progress_bar=False
            )

            chunk_embeddings.append(embedding)

        all_job_embeddings.append(chunk_embeddings)

    return all_job_embeddings




def calculate_description_similarity(embeddings1, embeddings2):

    if not embeddings1 or not embeddings2:
        return 0.0

    embeddings1 = torch.stack(embeddings1)
    embeddings2 = torch.stack(embeddings2)

    similarities = util.cos_sim(
        embeddings1,
        embeddings2
    )

    # Find the optimal one-to-one chunk matching.
    from scipy.optimize import linear_sum_assignment

    cost_matrix = 1 - similarities.cpu().numpy()

    row_indices, col_indices = linear_sum_assignment(
        cost_matrix
    )

    matched_scores = similarities[
        row_indices,
        col_indices
    ]

    # Unmatched chunks receive zero similarity.
    total_chunks = max(
        len(embeddings1),
        len(embeddings2)
    )

    final_score = matched_scores.sum() / total_chunks

    return float(final_score.item())



def classify_score(score):

    if score >= HIGH_THRESHOLD:
        return "High-confidence candidate"

    if score >= REVIEW_THRESHOLD:
        return "Manual review"

    return "Keep separate"

def extract_explicit_locations(description):

    text = description.lower()

    patterns = [
        r"location\s*:\s*([^.;\n]{0,120})",
        r"work location\s*:\s*([^.;\n]{0,120})",
        r"onsite\s*[:(]\s*([^.;\n)]{0,100})",
        r"based in\s+([^.;\n]{0,100})",
        r"office location\s*:\s*([^.;\n]{0,100})"
    ]

    locations = set()

    for pattern in patterns:

        matches = re.findall(pattern, text)

        for match in matches:
            locations.update(extract_cities(match))

    return locations



def check_location_conflict(job1, job2):

    warnings = []

    location1 = normalize(job1["Location"])
    location2 = normalize(job2["Location"])

    description1 = prepare_description(job1)
    description2 = prepare_description(job2)

    # Extract cities from structured database locations.
    structured_cities1 = extract_cities(location1)
    structured_cities2 = extract_cities(location2)

    # Extract only explicitly mentioned job locations.
    explicit_cities1 = extract_explicit_locations(description1)
    explicit_cities2 = extract_explicit_locations(description2)

    # Normalize alternative spellings.
    def canonical_city(city):

        aliases = {
            "bangalore": "bengaluru",
            "gurgaon": "gurugram",
            "new delhi": "delhi",
            "mysore": "mysuru",
            "trivandrum": "thiruvananthapuram"
        }

        return aliases.get(city, city)

    structured_cities1 = {
        canonical_city(city) for city in structured_cities1
    }

    structured_cities2 = {
        canonical_city(city) for city in structured_cities2
    }

    explicit_cities1 = {
        canonical_city(city) for city in explicit_cities1
    }

    explicit_cities2 = {
        canonical_city(city) for city in explicit_cities2
    }

    # Compare structured database locations.
    if location1 and location2:

        if structured_cities1 and structured_cities2:

            if not structured_cities1.intersection(structured_cities2):

                warnings.append(
                    "Structured location conflict: "
                    + str(job1["Location"])
                    + " vs "
                    + str(job2["Location"])
                )

        elif not structured_cities1 and not structured_cities2:

            if location1 != location2:

                warnings.append(
                    "Structured location conflict: "
                    + str(job1["Location"])
                    + " vs "
                    + str(job2["Location"])
                )

    else:
        warnings.append("Location information missing")

    # Compare each job's explicit description locations
    # against its own structured database location.
    for job, structured_cities, explicit_cities in [
        (job1, structured_cities1, explicit_cities1),
        (job2, structured_cities2, explicit_cities2)
    ]:

        if structured_cities and explicit_cities:

            # If the database city appears anywhere in the
            # explicitly listed locations, the locations
            # are compatible.
            if structured_cities.intersection(explicit_cities):
                continue

            warnings.append(
                "Possible location conflict in "
                + job["JobID"]
                + ": database location is "
                + str(job["Location"])
                + ", description explicitly mentions "
                + ", ".join(sorted(explicit_cities))
            )

    return warnings


def is_exact_duplicate(job1, job2):

    company1 = normalize(job1["Company"])
    company2 = normalize(job2["Company"])

    title1 = normalize(job1["Title"])
    title2 = normalize(job2["Title"])

    location1 = normalize(job1["Location"])
    location2 = normalize(job2["Location"])

    description1 = normalize(prepare_description(job1))
    description2 = normalize(prepare_description(job2))

    required_fields = [
        company1, company2,
        title1, title2,
        location1, location2,
        description1, description2
    ]

    if not all(required_fields):
        return False

    return (
        company1 == company2
        and title1 == title2
        and location1 == location2
        and description1 == description2
    )


def compare_jobs(job1, job2, embedding1, embedding2):

    company_score = similarity(
        job1["Company"],
        job2["Company"]
    )

    title_score = similarity(
        job1["Title"],
        job2["Title"]
    )

    description_score = calculate_description_similarity(
        embedding1,
        embedding2
    )

    description_score = max(
        0.0,
        min(1.0, description_score)
    )

    location_score = similarity(
        job1["Location"],
        job2["Location"]
    )

    # Different URLs are not treated as negative evidence.
    url1 = normalize(job1["ApplicationURL"])
    url2 = normalize(job2["ApplicationURL"])

    if url1 and url2 and url1 == url2:
        url_score = 1.0
    else:
        url_score = None

    scores = {
        "company": company_score,
        "title": title_score,
        "description": description_score,
        "location": location_score,
        "url": url_score
    }

    # Normalize weights using only available scores.
    available_weight = sum(
        WEIGHTS[field]
        for field in scores
        if scores[field] is not None
    )

    total = 0.0

    if available_weight > 0:

        for field, weight in WEIGHTS.items():

            score = scores[field]

            if score is not None:
                total += (
                    score
                    * weight
                    / available_weight
                    * 100
                )

    warnings = []

    if company_score is None:
        warnings.append("Company information missing")

    if title_score is None:
        warnings.append("Title information missing")

    if description_score < MIN_DESCRIPTION_THRESHOLD:
        warnings.append("Low description similarity")

    warnings.extend(
        check_location_conflict(job1, job2)
    )

    title_compatible = title_is_compatible(
        job1["Title"],
        job2["Title"]
    )

    experience1 = extract_experience(job1["Title"])
    experience2 = extract_experience(job2["Title"])

    if experience1 != experience2:
        warnings.append("Experience requirement differs")

    if not title_compatible:
        warnings.append(
            "Title compatibility requires review"
        )

    seniority1 = extract_seniority(job1["Title"])
    seniority2 = extract_seniority(job2["Title"])

    if seniority1 != seniority2:
        warnings.append(
            "Seniority requirement differs"
        )

    # Determine exact versus semantic.
    exact_duplicate = is_exact_duplicate(job1, job2)

    duplicate_type = (
        "Exact"
        if exact_duplicate
        else "Semantic"
    )

    classification = classify_score(total)

    # Classification safeguards.
    if description_score < MIN_DESCRIPTION_THRESHOLD:
        classification = "Keep separate"

    elif classification == "High-confidence candidate":

        if description_score < HIGH_DESCRIPTION_THRESHOLD:
            classification = "Manual review"

        if not title_compatible:
            classification = "Manual review"

        if warnings:
            classification = "Manual review"

    elif warnings and classification == "High-confidence candidate":
        classification = "Manual review"

    return {
        "scores": scores,
        "total": round(total, 2),
        "classification": classification,
        "duplicate_type": duplicate_type,
        "warning": "; ".join(warnings) if warnings else None
    }


def generate_pair_id(job_id1, job_id2):

    ids = sorted([job_id1, job_id2])

    raw = ids[0] + "|" + ids[1]

    return hashlib.sha256(
        raw.encode()
    ).hexdigest()



def save_pair(connection, job1, job2, result, run_timestamp):

    scores = result["scores"]

    job_id1, job_id2 = sorted([
        job1["JobID"],
        job2["JobID"]
    ])

    pair_id = generate_pair_id(job_id1, job_id2)

    connection.execute("""
        INSERT INTO duplicate_pairs (
            PairID,
            JobID1,
            JobID2,
            CompanyScore,
            TitleScore,
            DescriptionScore,
            LocationScore,
            URLScore,
            TotalScore,
            DuplicateType,
            Classification,
            Warning,
            LastSeenAt
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

        ON CONFLICT(JobID1, JobID2)
        DO UPDATE SET
            CompanyScore = excluded.CompanyScore,
            TitleScore = excluded.TitleScore,
            DescriptionScore = excluded.DescriptionScore,
            LocationScore = excluded.LocationScore,
            URLScore = excluded.URLScore,
            TotalScore = excluded.TotalScore,
            DuplicateType = excluded.DuplicateType,
            Classification = excluded.Classification,
            Warning = excluded.Warning,
            LastSeenAt = excluded.LastSeenAt
    """, (
        pair_id,
        job_id1,
        job_id2,
        scores["company"],
        scores["title"],
        scores["description"],
        scores["location"],
        scores["url"],
        result["total"],
        result["duplicate_type"],
        result["classification"],
        result["warning"],
        run_timestamp
    ))

def detect_duplicates():

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    try:

        jobs = load_jobs(connection)

        print("Total active jobs:", len(jobs))

        run_timestamp = datetime.now(
            timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S.%f")

        create_duplicate_table(connection)
        ensure_detection_tracking(connection)

        connection.execute("""
            INSERT INTO detection_runs (RunID, LastRunAt)
            VALUES (1, ?)
            ON CONFLICT(RunID) DO UPDATE SET
                LastRunAt = excluded.LastRunAt
        """, (run_timestamp,))

        if len(jobs) < 2:
            print("Not enough jobs to compare.")
            connection.commit()
            return

        embeddings = create_embeddings(jobs)

        # Group jobs by normalized company.
        company_groups = {}

        for index, job in enumerate(jobs):

            company = normalize(job["Company"])

            if not company:
                continue

            company_groups.setdefault(
                company, []
            ).append(index)

        candidates = set()

        # Generate candidate pairs.
        for indices in company_groups.values():

            for i, j in combinations(indices, 2):

                job1 = jobs[i]
                job2 = jobs[j]

                title_sim = similarity(
                    job1["Title"],
                    job2["Title"]
                )

                description_sim = calculate_description_similarity(
                    embeddings[i],
                    embeddings[j]
                )
                if (
                    title_is_compatible(
                        job1["Title"],
                        job2["Title"]
                    )
                    and description_sim >= DESCRIPTION_CANDIDATE_THRESHOLD
                ):
                    candidates.add((i, j))


        print("Candidate pairs:", len(candidates))

        high_count = 0
        review_count = 0
        separate_count = 0

        for i, j in sorted(candidates):

            result = compare_jobs(
                jobs[i],
                jobs[j],
                embeddings[i],
                embeddings[j]
            )

            # Store only suspected duplicate pairs.
            save_pair(
                connection,
                jobs[i],
                jobs[j],
                result,
                run_timestamp
            )
            if result["classification"] == "Keep separate":
                separate_count += 1
                continue

            if result["classification"] == "High-confidence candidate":
                high_count += 1

            else:
                review_count += 1

            print("\n------------------------------")
            print("Job 1:", jobs[i]["Title"])
            print("Job 2:", jobs[j]["Title"])
            print("Company:", jobs[i]["Company"])
            print("Score:", result["total"])
            print("Description similarity:",
                  round(result["scores"]["description"] * 100, 2))
            print("Type:", result["duplicate_type"])
            print("Classification:", result["classification"])
            print("Warning:", result["warning"])

        connection.commit()

        print("\n========== SUMMARY ==========")
        print("Total jobs:", len(jobs))
        print("Candidate pairs:", len(candidates))
        print("High-confidence candidates:", high_count)
        print("Manual review candidates:", review_count)
        print("Keep separate:", separate_count)

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


if __name__ == "__main__":
    detect_duplicates()
