import os
import re
import requests
import base64
import json
import tempfile
import subprocess
import base64
import shutil
from pypdf import PdfReader

def get_github_api_headers():
    """Build authentication headers for GitHub API requests."""
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"
    }

    token = os.getenv("GITHUB_TOKEN", "").strip()

    if token:
        headers["Authorization"] = f"Bearer {token}"

    return headers

def get_github_readme(owner: str, repo: str) -> str:
    """
    Finds and retrieves a README from anywhere in a GitHub repository.
    Returns an empty string when no README exists.
    """
    base_url = f"https://api.github.com/repos/{owner}/{repo}"
    headers = get_github_api_headers()

    try:
        repo_response = requests.get(
            base_url,
            headers=headers,
            timeout=20
        )

        if repo_response.status_code != 200:
            return ""

        branch = repo_response.json().get("default_branch", "main")

        tree_url = f"{base_url}/git/trees/{branch}?recursive=1"
        tree_response = requests.get(
            tree_url,
            headers=headers,
            timeout=30
        )

        if tree_response.status_code != 200:
            return ""

        readme_files = [
            item["path"]
            for item in tree_response.json().get("tree", [])
            if item.get("type") == "blob"
            and item["path"].split("/")[-1].lower().startswith("readme")
        ]

        if not readme_files:
            return ""

        readme_files.sort(
            key=lambda file: ("/" in file, len(file))
        )

        for readme_path in readme_files:
            encoded_path = requests.utils.quote(readme_path, safe="/")
            content_url = f"{base_url}/contents/{encoded_path}?ref={branch}"

            response = requests.get(
                content_url,
                headers=headers,
                timeout=20
            )

            if response.status_code != 200:
                continue

            data = response.json()
            encoded_content = data.get("content", "").strip()

            if data.get("encoding") == "base64" and encoded_content:
                return base64.b64decode(
                    encoded_content
                ).decode("utf-8", errors="replace")[:2500]

        return ""

    except Exception:
        return ""


def get_github_repo_dependencies(owner: str, repo: str) -> list:
    """
    Extracts dependency names from common Python and JavaScript
    project configuration files.
    """
    files = [
        "package.json",
        "requirements.txt",
        "pyproject.toml"
    ]

    dependencies = []

    for filename in files:
        url = (
            f"https://api.github.com/repos/{owner}/{repo}"
            f"/contents/{filename}"
        )

        try:
            response = requests.get(
                url,
                headers=get_github_api_headers(),
                timeout=10
            )

            if response.status_code != 200:
                continue

            data = response.json()
            encoded_content = data.get("content", "")

            if not encoded_content:
                continue

            content = base64.b64decode(
                encoded_content
            ).decode("utf-8", errors="replace")

            if filename == "package.json":
                config = json.loads(content)

                for section in ["dependencies", "devDependencies"]:
                    dependencies.extend(
                        config.get(section, {}).keys()
                    )

            elif filename == "requirements.txt":
                for line in content.splitlines():
                    line = line.strip()

                    if line and not line.startswith("#"):
                        match = re.match(
                            r"^([A-Za-z0-9_.-]+)",
                            line
                        )

                        if match:
                            dependencies.append(match.group(1))

            elif filename == "pyproject.toml":
                in_dependencies = False

                for line in content.splitlines():
                    stripped = line.strip()

                    if stripped.startswith("["):
                        in_dependencies = (
                            stripped == "[project]"
                            or stripped == "[project.dependencies]"
                        )

                    elif in_dependencies and stripped.startswith('"'):
                        match = re.match(
                            r'"([A-Za-z0-9_.-]+)',
                            stripped
                        )

                        if match:
                            dependencies.append(match.group(1))

        except Exception:
            continue

    return sorted(set(dependencies), key=str.lower)




def get_github_source_content(owner: str, repo: str, max_files: int = 5) -> dict:
    """
    Fetch source-code files from a public GitHub repository
    using the GitHub REST API.
    """
    source_content = {}

    allowed_extensions = {
        ".py", ".js", ".jsx", ".ts", ".tsx",
        ".html", ".css", ".java", ".c", ".cpp",
        ".h", ".go", ".rs", ".php"
    }

    ignored_directories = {
        ".git", "node_modules", "venv", ".venv",
        "__pycache__", "dist", "build", "site-packages",
        "tests", "test", "__tests__", "vendor", "coverage"
    }

    priority_names = {
        "main.py", "app.py", "server.py", "index.js",
        "index.ts", "app.js", "server.js", "main.java"
    }

    headers = get_github_api_headers()

    try:
        # Get repository default branch
        repo_url = f"https://api.github.com/repos/{owner}/{repo}"

        response = requests.get(
            repo_url,
            headers=headers,
            timeout=20
        )

        if response.status_code != 200:
            print(
                f"GitHub repository details failed: {repo} | "
                f"Status: {response.status_code} | "
                f"Error: {response.text[:300]}"
            )
            return {}

        default_branch = response.json().get("default_branch")

        if not default_branch:
            return {}

        # Retrieve repository file tree
        tree_url = (
            f"https://api.github.com/repos/{owner}/{repo}"
            f"/git/trees/{default_branch}?recursive=1"
        )

        response = requests.get(
            tree_url,
            headers=headers,
            timeout=30
        )

        if response.status_code != 200:
            print(f"GitHub source tree failed: {repo}")
            return {}

        tree_data = response.json()

        if tree_data.get("truncated"):
            print(f"Warning: GitHub tree truncated for {repo}")

        candidates = []

        for item in tree_data.get("tree", []):
            if item.get("type") != "blob":
                continue

            file_path = item.get("path", "")
            filename = file_path.split("/")[-1]
            extension = os.path.splitext(filename)[1].lower()

            if extension not in allowed_extensions:
                continue

            path_parts = file_path.lower().split("/")

            if any(
                directory in ignored_directories
                for directory in path_parts[:-1]
            ):
                continue

            lower_name = filename.lower()

            if (
                lower_name.startswith("test_")
                or lower_name.endswith("_test.py")
                or lower_name.endswith(".min.js")
                or lower_name.endswith(".min.css")
                or lower_name.endswith(".map")
                or lower_name.startswith(("bundle.", "vendor."))
            ):
                continue

            if item.get("size", 0) > 200000:
                continue

            candidates.append(file_path)

        candidates.sort(
            key=lambda path: (
                os.path.basename(path).lower() not in priority_names,
                path.count("/"),
                path.lower()
            )
        )

        # Fetch selected source files through GitHub Contents API
        for file_path in candidates[:max_files]:
            content_url = (
                f"https://api.github.com/repos/{owner}/{repo}"
                f"/contents/{file_path}"
            )

            try:
                file_response = requests.get(
                    content_url,
                    headers=headers,
                    params={"ref": default_branch},
                    timeout=20
                )

                if file_response.status_code != 200:
                    continue

                file_data = file_response.json()

                if file_data.get("encoding") != "base64":
                    continue

                encoded_content = file_data.get("content", "")
                decoded_content = base64.b64decode(
                    encoded_content
                ).decode("utf-8", errors="replace")

                source_content[file_path] = decoded_content[:20000]

            except Exception as error:
                print(f"Source file retrieval failed ({file_path}): {error}")
                continue

    except Exception as error:
        print(f"GitHub API source extraction error ({repo}): {error}")

    return source_content


def extract_github_skills(
    github_url: str, max_files_per_repo: int = 5
) -> dict:
    """
    Discover public repositories using the authenticated GitHub API,
    clone each public repository, and extract source-code evidence.
    """

    match = re.search(
        r"github\.com/([^/?#]+)",
        github_url
    )

    if not match:
        return {"skills": [], "evidence": []}

    username = match.group(1)

    skill_patterns = {
        "Python": [
            r"\bdef\s+\w+\s*\(",
            r"\bif\s+__name__\s*=="
        ],
        "JavaScript": [
            r"\b(?:const|let|var)\s+\w+\s*=",
            r"\bfunction\s+\w+\s*\("
        ],
        "Java": [
            r"\bpublic\s+class\s+\w+",
            r"\bpublic\s+static\s+void\s+main"
        ],
        "Flask": [
            r"from\s+flask\s+import",
            r"Flask\s*\("
        ],
        "FastAPI": [
            r"from\s+fastapi\s+import",
            r"FastAPI\s*\("
        ],
        "Django": [
            r"from\s+django\.",
            r"django\.urls"
        ],
        "React": [
            r"from\s+['\"]react['\"]",
            r"\buseState\s*\("
        ],
        "Node.js": [
            r"\brequire\s*\(\s*['\"](?:express|http|fs|path)['\"]",
            r"\bprocess\.env\b"
        ],
        "Express.js": [
            r"require\s*\(\s*['\"]express['\"]",
            r"\bexpress\s*\("
        ],
        "SQLite": [
            r"\bsqlite3\.connect\s*\(",
            r"\bsqlite3\.Connection\b"
        ],
        "MySQL": [
            r"\bmysql\.connector\.connect\s*\(",
            r"\bpymysql\.connect\s*\("
        ],
        "Pandas": [
            r"\bpd\.DataFrame\s*\(",
            r"\bpd\.read_csv\s*\("
        ],
        "NumPy": [
            r"\bnp\.array\s*\(",
            r"\bnp\.mean\s*\("
        ],
        "Scikit-learn": [
            r"from\s+sklearn\.",
            r"import\s+sklearn"
        ],
        "PyTorch": [
            r"import\s+torch\b",
            r"torch\.nn\."
        ],
        "TensorFlow": [
            r"import\s+tensorflow\b",
            r"tf\.keras\."
        ],
        "ChromaDB": [
            r"import\s+chromadb\b",
            r"chromadb\.Client\s*\("
        ],
        "HTML": [
            r"<!DOCTYPE\s+html",
            r"<html[\s>]"
        ],
        "CSS": [
            r"[\w.#-]+\s*\{[^{}]*\b(?:color|margin|padding|display)\s*:"
        ]
    }

    evidence = []
    discovered_skills = set()
    documented_skill_terms = {
        "Python": ["python"],
        "JavaScript": ["javascript", "js"],
        "Java": ["java"],
        "Flask": ["flask"],
        "FastAPI": ["fastapi"],
        "Django": ["django"],
        "React": ["react", "reactjs"],
        "Node.js": ["node.js", "nodejs"],
        "Express.js": ["express.js", "express"],
        "SQLite": ["sqlite", "sqlite3"],
        "MySQL": ["mysql"],
        "Pandas": ["pandas"],
        "NumPy": ["numpy"],
        "Scikit-learn": ["scikit-learn", "sklearn"],
        "PyTorch": ["pytorch", "torch"],
        "TensorFlow": ["tensorflow"],
        "ChromaDB": ["chromadb", "chroma db"],
        "HTML": ["html"],
        "CSS": ["css"]
    }

    dependency_skill_map = {"flask": "Flask", "fastapi": "FastAPI", "django": "Django", "react": "React", "react-dom": "React", "express": "Express.js", "chromadb": "ChromaDB", "scikit-learn": "Scikit-learn", "sklearn": "Scikit-learn", "pandas": "Pandas", "numpy": "NumPy", "torch": "PyTorch", "tensorflow": "TensorFlow", "pymysql": "MySQL", "mysql-connector-python": "MySQL","ejs": "EJS","eslint": "Code Quality","mocha": "Testing",}


    try:
        auth_response = requests.get(
            "https://api.github.com/user",headers=get_github_api_headers(),timeout=15
        )
        auth_response.raise_for_status()

        authenticated_username = auth_response.json().get("login")

        if not authenticated_username or authenticated_username.lower() != username.lower():
            raise ValueError(
                "GitHub URL must belong to the authenticated GitHub account."
            )
        api_url = (
            f"https://api.github.com/users/{username}/repos"
            "?sort=updated&per_page=100"
        )

        response = requests.get(
            api_url,
            headers=get_github_api_headers(),
            timeout=20
        )

        if response.status_code != 200:
            print(f"GitHub repository API failed: {response.status_code}")
            return {"skills": [], "evidence": []}

        repositories = response.json()

        repository_names = [
            repo["name"]
            for repo in repositories
            if repo.get("name")
        ]

    except Exception as error:
        print(f"GitHub repository discovery error: {error}")
        return {"skills": [], "evidence": []}


    for repo_name in repository_names:
                # README evidence: documented skills
        readme = get_github_readme(username, repo_name)

        if readme:
            for skill, terms in documented_skill_terms.items():
                if any(
                    re.search(
                        r"(?<!\w)" + re.escape(term) + r"(?!\w)",
                        readme,
                        re.IGNORECASE
                    )
                    for term in terms
                ):
                    discovered_skills.add(skill)

                    evidence.append({
                        "skill": skill,
                        "repository": repo_name,
                        "file": "README.md",
                        "evidence_type": "documented"
                    })

        # Dependency evidence: declared packages
        dependencies = get_github_repo_dependencies(
            username, repo_name
        )

        for dependency in dependencies:
            normalized_dependency = dependency.lower().replace("_", "-")

            skill = dependency_skill_map.get(normalized_dependency)

            if skill:
                discovered_skills.add(skill)

                evidence.append({
                    "skill": skill,
                    "repository": repo_name,
                    "file": "dependency configuration",
                    "evidence_type": "dependency"
                })
        source_files = get_github_source_content(
            username,
            repo_name,
            max_files=max_files_per_repo
        )

        for file_path, content in source_files.items():
            for skill, patterns in skill_patterns.items():
                if any(
                    re.search(pattern, content, re.IGNORECASE)
                    for pattern in patterns
                ):
                    discovered_skills.add(skill)

                    evidence.append({
                        "skill": skill,
                        "repository": repo_name,
                        "file": file_path,
                        "evidence_type": "demonstrated"
                    })

    return {
        "skills": sorted(discovered_skills),
        "evidence": evidence
    }


def get_github_projects(github_url: str) -> str:
    """
    Fetches up to 10 public repositories with metadata,
    dependencies, and README content.
    """
    match = re.search(r"github\.com/([^/]+)", github_url)

    if not match:
        return ""

    username = match.group(1)
    api_url = (
        f"https://api.github.com/users/{username}/repos"
        "?sort=updated&per_page=10"
    )

    try:
        response = requests.get(
            api_url,
            headers=get_github_api_headers(),
            timeout=10
        )

        if response.status_code != 200:
            return ""

        repos = response.json()
        project_summaries = []

        for repo in repos:
            repo_name = repo.get("name", "")
            description = repo.get("description", "") or "No description provided."
            language = repo.get("language", "")

            dependencies = get_github_repo_dependencies(
                username, repo_name
            )

            readme = get_github_readme(username, repo_name)

            dep_str = (
                f"\nRuntime dependencies (not verified skills): "
                f"{', '.join(dependencies)}."
                if dependencies else ""
            )

            readme_str = (
                f"\nREADME Content:\n{readme}"
                if readme else "\nREADME Content: Not available."
            )

            summary = (
                f"Project Name: {repo_name}. "
                f"Language: {language or 'Not specified'}. "
                f"Description: {description}."
                f"{dep_str}"
                f"{readme_str}"
            )

            project_summaries.append(summary)

        return "\n\n".join(project_summaries)

    except Exception as error:
        print(f"GitHub project extraction error: {error}")
        return ""


def extract_linkedin_pdf_text(pdf_path: str) -> str:
    """
    Extracts selectable text from a LinkedIn profile PDF.
    """

    if not pdf_path:
        return ""

    if not os.path.isfile(pdf_path):
        raise FileNotFoundError(
            f"LinkedIn PDF not found: {pdf_path}"
        )

    try:
        reader = PdfReader(pdf_path)

        if reader.is_encrypted:
            result = reader.decrypt("")

            if result == 0:
                raise ValueError(
                    "The LinkedIn PDF is password-protected."
                )

        pages_text = []

        for page in reader.pages:
            pages_text.append(page.extract_text() or "")

        linkedin_text = "\n".join(pages_text).strip()

        if not linkedin_text:
            raise ValueError(
                "No selectable text found in the PDF. "
                "Please use a text-based LinkedIn PDF."
            )

        return linkedin_text

    except (FileNotFoundError, ValueError):
        raise

    except Exception as error:
        raise ValueError(
            f"Could not read LinkedIn PDF: {error}"
        ) from error


def build_candidate_project_text(
    github_input: str = "",
    linkedin_pdf_path: str = ""
) -> str:
    """
    Combines GitHub public project details and LinkedIn PDF text.
    """

    github_text = (
        get_github_projects(github_input)
        if github_input else ""
    )

    linkedin_text = (
        extract_linkedin_pdf_text(linkedin_pdf_path)
        if linkedin_pdf_path else ""
    )

    profile_parts = []

    if github_text:
        profile_parts.append(
            "GITHUB PUBLIC PROJECTS:\n" + github_text
        )

    if linkedin_text:
        profile_parts.append(
            "LINKEDIN PROFILE (PDF):\n" + linkedin_text
        )

    return "\n\n".join(profile_parts).strip()
