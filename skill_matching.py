import re


SKILL_ALIASES = {
    # Programming languages
    "python": ["python"],
    "java": ["java"],
    "c": [
        "c programming",
        "programming in c",
        "c language",
        "embedded c"
    ],
    "c++": ["c++"],
    "javascript": ["javascript", "js"],

    # Web development
    "html": ["html"],
    "css": ["css"],
    "react": ["react", "reactjs", "react.js"],
    "tailwind css": ["tailwind css", "tailwind"],
    "node.js": ["node.js", "nodejs"],
    "express": ["express", "express.js", "expressjs"],

    # Databases
    "mysql": ["mysql"],
    "oracle sql": ["oracle sql"],
    "sql": ["sql", "mysql", "oracle sql"],

    # Tools and operating systems
    "git": ["git"],
    "github": ["github"],
    "linux": ["linux"],

    # AI and development
    "machine learning": ["machine learning", "ml"],
    "agentic ai": ["agentic ai"],
    "prompt engineering": ["prompt engineering"],
    "large language models": ["large language models", "llms"],
    "rag": ["rag", "retrieval-augmented generation"],
    "flask": ["flask"],
    "rest api": ["rest api", "rest apis"],
    "semantic search": ["semantic search"],

    # Data structures and algorithms
    "data structures": ["data structures"],
    "algorithms": ["algorithms"],
}



ALIAS_TO_CANONICAL = {
    alias.lower(): canonical
    for canonical, aliases in SKILL_ALIASES.items()
    for alias in aliases
}


def skill_matches(resume_text, required_skill):
    required_skill = required_skill.strip().lower()

    canonical_skill = ALIAS_TO_CANONICAL.get(
        required_skill,
        required_skill
    )

    aliases = SKILL_ALIASES.get(
        canonical_skill,
        [required_skill]
    )

    for alias in aliases:
        pattern = (
            r'(?<![a-zA-Z0-9])'
            + re.escape(alias)
            + r'(?![a-zA-Z0-9])'
        )

        if re.search(pattern, resume_text, re.IGNORECASE):
            return True

    return False
