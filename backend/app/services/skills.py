"""Deterministic skill matching: does the profile text really contain a required skill?"""

import re

# Common spellings of the same thing; a requirement counts as covered if any variant appears.
ALIASES: dict[str, list[str]] = {
    "kubernetes": ["k8s"],
    "javascript": ["js", "ecmascript"],
    "typescript": ["ts"],
    "postgresql": ["postgres"],
    "node.js": ["nodejs", "node js", "node"],
    "react": ["react.js", "reactjs"],
    "vue": ["vue.js", "vuejs"],
    "golang": ["go"],
    "c#": ["csharp", ".net", "dotnet"],
    "ci/cd": ["cicd", "ci cd", "continuous integration"],
    "amazon web services": ["aws"],
    "google cloud": ["gcp", "google cloud platform"],
    "machine learning": ["ml"],
    "rest": ["rest api", "restful", "rest apis"],
}


def _variants(skill: str) -> set[str]:
    s = skill.lower().strip()
    out = {s, *ALIASES.get(s, [])}
    for canonical, alts in ALIASES.items():  # the skill may itself be an alias
        if s in alts:
            out |= {canonical, *alts}
    return out


def covers(text: str, skill: str) -> bool:
    """Whole-token match, so 'Go' does not match 'good' and 'Java' does not match 'JavaScript'."""
    hay = text.lower()
    return any(
        re.search(rf"(?<![\w+#.]){re.escape(v)}(?![\w+#]|\.\w)", hay) for v in _variants(skill) if v
    )
