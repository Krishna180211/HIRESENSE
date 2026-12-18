import re
import requests

def get_github_repo_dependencies(owner: str, repo: str) -> list:
    """
    Fetches the package.json file from the default branch of a GitHub repository
    and extracts dependency and devDependency package names.
    """
    url = f"https://api.github.com/repos/{owner}/{repo}/contents/package.json"
    headers = {"Accept": "application/vnd.github.v3.raw"}
    
    try:
        response = requests.get(url, headers=headers, timeout=5)
        if response.status_code == 200:
            data = response.json()
            deps = []
            if isinstance(data, dict):
                deps.extend(data.get("dependencies", {}).keys())
                deps.extend(data.get("devDependencies", {}).keys())
            return deps
    except Exception:
        pass
    return []


def get_github_projects(github_url: str) -> str:
    """
    Fetches up to 10 public repositories for a given GitHub profile URL,
    including project names, descriptions, primary language, and dependencies
    parsed from package.json.
    """
    match = re.search(r"github\.com/([^/]+)", github_url)
    if not match:
        return ""
    
    username = match.group(1)
    api_url = f"https://api.github.com/users/{username}/repos?sort=updated&per_page=10"
    
    try:
        response = requests.get(api_url, timeout=10)
        if response.status_code != 200:
            return ""
        
        repos = response.json()
        project_summaries = []
        
        for repo in repos:
            repo_name = repo.get("name", "")
            description = repo.get("description", "") or "No description provided."
            language = repo.get("language", "")
            
            # Fetch package.json dependencies for Node/JS projects
            dependencies = get_github_repo_dependencies(username, repo_name)
            dep_str = f" Dependencies used: {', '.join(dependencies)}." if dependencies else ""
            
            # Tag explicit ecosystem terms if node packages exist
            node_tag = " Node.js Express.js JavaScript" if dependencies else ""
            
            summary = f"Project Name: {repo_name}. Language: {language}. Description: {description}.{dep_str}{node_tag}"
            project_summaries.append(summary)
            
        return "\n".join(project_summaries)
    except Exception:
        return ""


def build_candidate_project_text(github_input: str = "", linkedin_input: str = "") -> str:
    """
    Aggregates project details fetched from external developer profiles.
    """
    github_text = get_github_projects(github_input) if github_input else ""
    return github_text.strip()