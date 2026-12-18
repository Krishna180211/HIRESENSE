import sys
import json
import traceback
from contextlib import redirect_stdout

from hiresense_engine import search_jobs

try:
    request = json.load(sys.stdin)

    with redirect_stdout(sys.stderr):
        jobs = search_jobs(
            query=request.get("query", ""),
            top_k=int(request.get("top_k", 10)),
            location=request.get("location"),
            job_type=request.get("job_type"),
            experience_level=request.get("experience_level"),
            source=request.get("source"),
            candidate_profile=request.get("candidate_profile")
        )

    print(json.dumps({"jobs": jobs}, default=str))

except Exception:
    traceback.print_exc(file=sys.stderr)
    sys.exit(1)
