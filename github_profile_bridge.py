
import sys
import json
import re
import traceback
from contextlib import redirect_stdout

import requests

from profile_fetcher import (
    extract_github_skills,
    get_github_projects
)


def analyze_github_profile(github_url):
    match = re.fullmatch(
        r"https://(?:www\.)?github\.com/([A-Za-z0-9-]+)/?",
        github_url.strip()
    )

    if not match:
        raise ValueError("Enter a valid public GitHub profile URL.")

    username = match.group(1)

    headers = {"User-Agent": "HireSense"}

    # Fetch public GitHub profile metadata.
    response = requests.get(
        f"https://api.github.com/users/{username}",
        headers=headers,
        timeout=15
    )

    if response.status_code == 404:
        raise ValueError("GitHub user does not exist.")

    response.raise_for_status()
    user = response.json()

    # Fetch recent public repositories.
    repo_response = requests.get(
        f"https://api.github.com/users/{username}/repos",
        params={"sort": "updated", "per_page": 10},
        headers=headers,
        timeout=15
    )
    repo_response.raise_for_status()

    repositories = [
        {
            "name": repo.get("name"),
            "url": repo.get("html_url"),
            "description": repo.get("description") or "",
            "language": repo.get("language"),
            "stars": repo.get("stargazers_count", 0),
            "forks": repo.get("forks_count", 0),
            "updated_at": repo.get("updated_at")
        }
        for repo in repo_response.json()
    ]

    # Run existing source-code skill extraction.
    github_result = extract_github_skills(github_url)

    # Fetch existing project summaries.
    project_text = get_github_projects(github_url)

    github_skills = github_result.get("skills", [])
    github_evidence = github_result.get("evidence", [])

    return {
        "github_username": username,
        "github_url": github_url,
        "github_name": user.get("name"),
        "github_bio": user.get("bio"),
        "github_public_repos": user.get("public_repos", 0),
        "github_followers": user.get("followers", 0),
        "github_repositories": repositories,
        "github_skills": github_skills,
        "github_skill_evidence": github_evidence,
        "github_evidence": github_evidence,
        "github_projects": project_text
    }



if __name__ == "__main__":
    try:
        if len(sys.argv) < 2:
            raise ValueError("GitHub profile URL is required.")

        github_url = sys.argv[1]

        with redirect_stdout(sys.stderr):
            result = analyze_github_profile(github_url)

        print(json.dumps(result, default=str))

    except Exception as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
