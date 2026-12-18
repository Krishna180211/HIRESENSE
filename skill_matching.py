import re


SKILL_ALIASES = {
    "react": ["react", "reactjs", "react.js"],
    "machine learning": ["machine learning", "ml"],
    "javascript": ["javascript", "js"],
    "python": ["python"],
    "java": ["java"],
    "express": ["express", "express.js", "expressjs"],
    "node.js": ["node.js", "nodejs"],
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
