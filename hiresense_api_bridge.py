import sys
import json
import traceback
from contextlib import redirect_stdout

from hiresense_engine import search_jobs


def process_request(request):
    with redirect_stdout(sys.stderr):
        jobs = search_jobs(
            query=request.get("query", ""),
            top_k=int(request.get("top_k", 10)),
            location=request.get("location"),
            job_type=request.get("job_type"),
            experience_level=request.get("experience_level"),
            source=request.get("source"),
            candidate_profile=request.get("candidate_profile"),
            require_application_url=bool(
                request.get("require_application_url", False)
            ),
            exclude_kaggle=bool(
                request.get("exclude_kaggle", False)
            )
        )

    return {"jobs": jobs}


for line in sys.stdin:
    try:
        request = json.loads(line)
        result = process_request(request)
        print(json.dumps(result, default=str), flush=True)

    except Exception:
        traceback.print_exc(file=sys.stderr)
        print(json.dumps({"error": "Python search failed"}), flush=True)