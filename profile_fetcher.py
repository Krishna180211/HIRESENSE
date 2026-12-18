import os
import re
import requests
import base64
import json
import tempfile
import subprocess
import shutil
from pypdf import PdfReader

def get_github_readme(owner: str, repo: str) -> str:
    """
    Fetches and decodes README content from a public GitHub repository.
    """
    url = f"https://api.github.com/repos/{owner}/{repo}/readme"

    try:
        response = requests.get(url, timeout=10)

        if response.status_code != 200:
            return ""

        data = response.json()
        encoded_content = data.get("content", "")

        if not encoded_content:
            return ""

        readme_text = base64.b64decode(
            encoded_content
        ).decode("utf-8", errors="replace")

        return readme_text[:2500]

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
            response = requests.get(url, timeout=10)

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
    Clone a public repository temporarily and read up to max_files
    relevant source files without using the GitHub REST API.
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

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            repo_url = f"https://github.com/{owner}/{repo}.git"

            result = subprocess.run(
                [
                    "git", "clone", "--depth", "1",
                    "--quiet", repo_url, temp_dir
                ],
                capture_output=True,
                text=True,
                timeout=90
            )

            if result.returncode != 0:
                print(f"Clone failed for {repo}: {result.stderr[:200]}")
                return {}

            candidates = []

            for root, dirs, files in os.walk(temp_dir):
                dirs[:] = [
                    directory for directory in dirs
                    if directory.lower() not in ignored_directories
                ]

                for filename in files:
                    extension = os.path.splitext(filename)[1].lower()

                    if extension not in allowed_extensions:
                        continue

                    full_path = os.path.join(root, filename)
                    relative_path = os.path.relpath(
                        full_path, temp_dir
                    )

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

                    try:
                        if os.path.getsize(full_path) > 200000:
                            continue
                    except OSError:
                        continue

                    candidates.append(relative_path)

            candidates.sort(
                key=lambda path: (
                    os.path.basename(path).lower() not in priority_names,
                    path.count(os.sep),
                    path.lower()
                )
            )

            for relative_path in candidates[:max_files]:
                full_path = os.path.join(temp_dir, relative_path)

                try:
                    with open(
                        full_path, "r", encoding="utf-8",
                        errors="replace"
                    ) as source_file:
                        source_content[relative_path] = source_file.read(
                            20000
                        )
                except OSError:
                    continue

    except subprocess.TimeoutExpired:
        print(f"Clone timed out for {repo}")
    except Exception as error:
        print(f"Git source extraction error ({repo}): {error}")

    return source_content


def extract_github_skills(
    github_url: str, max_files_per_repo: int = 5
) -> dict:
    """
    Discover public repositories from the GitHub profile page,
    clone each repository once, and extract source-code evidence.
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

    try:
        profile_url = f"https://github.com/{username}?tab=repositories"

        response = requests.get(
            profile_url,
            headers={"User-Agent": "HireSense"},
            timeout=20
        )

        if response.status_code != 200:
            print(f"GitHub profile request failed: {response.status_code}")
            return {"skills": [], "evidence": []}

        repository_names = sorted(set(re.findall(
            rf'href="/{re.escape(username)}/([A-Za-z0-9_.-]+)"',
            response.text
        )))

        ignored_repositories = {
            "issues", "projects", "packages", "settings"
        }

        repository_names = [
            name for name in repository_names
            if name.lower() not in ignored_repositories
        ]

    except Exception as error:
        print(f"GitHub repository discovery error: {error}")
        return {"skills": [], "evidence": []}

    for repo_name in repository_names:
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
        response = requests.get(api_url, timeout=10)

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
