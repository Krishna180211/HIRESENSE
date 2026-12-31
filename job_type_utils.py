import re

def normalize_job_type(title="", employment_type="", tags=None):
    # Normalize job types using titles and structured employment metadata.
    title = str(title or "").lower()
    metadata = str(employment_type or "").lower()

    if isinstance(tags, (list, tuple)):
        metadata += " " + " ".join(map(str, tags)).lower()
    else:
        metadata += " " + str(tags or "").lower()

    metadata = re.sub(r"[_/]+", " ", metadata)
    combined = metadata + " " + title

    if re.search(r"\bintern(ship)?\b", title) or re.search(r"\bintern(ship)?\b", metadata):
        return "Internship"
    if re.search(r"\bpart[ -]?time\b", combined):
        return "Part-time"
    if re.search(r"\bfull[ -]?time\b|\bfulltime\b", combined):
        return "Full-time"
    if re.search(r"\bcontract\b|\bfixed[ -]?term\b|\bfreelance\b", combined):
        return "Contract"
    if re.search(r"\btemporary\b|\btemp\b", combined):
        return "Temporary"
    return "Job"