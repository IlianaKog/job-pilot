"""Location filter applied after collection.

Most sources cannot filter by place, so every job is checked here against what the user typed.
Rules:
- No location typed: keep everything (only remote jobs if "remote" is ticked).
- Location typed: keep jobs whose location names that place (aliases and big cities included,
  e.g. Greece also matches "Athens" and "Αθήνα").
- Location typed and "remote" ticked: additionally keep remote jobs open to that place
  ("Worldwide", "Anywhere", or a region it belongs to, e.g. "Europe"/"EMEA" for Greece).
If several places are typed ("Athens, Greece") the first, most specific one is used.
"""

import re
import unicodedata

# place -> other names that mean the same or lie inside it (lowercase, accents are stripped anyway)
ALIASES: dict[str, set[str]] = {
    "greece": {"greece", "ελλαδα", "hellas", "hellenic republic", "athens", "αθηνα", "athina", "attica", "attiki",
               "αττικη", "thessaloniki", "θεσσαλονικη", "patras", "πατρα", "heraklion", "ηρακλειο", "larissa",
               "λαρισα", "volos", "βολος", "ioannina", "ιωαννινα", "chania", "χανια", "crete", "κρητη"},
    "athens": {"athens", "αθηνα", "athina", "attica", "attiki", "αττικη"},
    "thessaloniki": {"thessaloniki", "θεσσαλονικη", "salonica"},
    "cyprus": {"cyprus", "κυπρος", "nicosia", "λευκωσια", "limassol", "λεμεσος", "larnaca"},
    "germany": {"germany", "deutschland", "berlin", "munich", "münchen", "hamburg", "frankfurt", "cologne", "köln"},
    "united kingdom": {"united kingdom", "uk", "england", "london", "manchester", "edinburgh", "scotland"},
    "netherlands": {"netherlands", "holland", "amsterdam", "rotterdam", "utrecht", "the hague"},
    "united states": {"united states", "usa", "us", "new york", "san francisco", "seattle", "austin", "boston"},
}
ALIASES["ελλαδα"] = ALIASES["hellas"] = ALIASES["greece"]
ALIASES["αθηνα"] = ALIASES["athina"] = ALIASES["athens"]
ALIASES["uk"] = ALIASES["england"] = ALIASES["united kingdom"]
ALIASES["usa"] = ALIASES["us"] = ALIASES["united states"]

EUROPE = {"europe", "european union", "eu", "emea", "eea", "cet", "cest", "eet"}
REGIONS: dict[str, set[str]] = {
    "greece": EUROPE, "athens": EUROPE, "thessaloniki": EUROPE, "cyprus": EUROPE,
    "germany": EUROPE, "united kingdom": EUROPE, "netherlands": EUROPE,
    "united states": {"north america", "americas"},
}
ANYWHERE = {"remote", "anywhere", "worldwide", "global", "earth"}


def norm(text: str) -> str:
    """Lowercase and strip accents, so 'Αθήνα' == 'αθηνα' and 'Zürich' == 'zurich'."""
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def _has_term(text: str, terms: set[str]) -> bool:
    return any(re.search(rf"(?<!\w){re.escape(norm(t))}(?!\w)", text) for t in terms)


def place_terms(wanted: str) -> tuple[set[str], set[str]]:
    """(names of the place, regions that contain it) for the most specific place typed."""
    place = norm(wanted.split(",")[0].strip())
    key = next((k for k in ALIASES if norm(k) == place), None)
    if key is None:
        return {place}, set()
    return ALIASES[key], REGIONS.get(key, set())


def matches_location(job_location: str, job_remote: bool, wanted: str | None, remote: bool) -> bool:
    if not wanted or not wanted.strip():
        return job_remote or not remote
    loc = norm(job_location or "")
    names, regions = place_terms(wanted)
    if _has_term(loc, names):
        return True
    if remote and job_remote:
        # a remote job with no stated restriction, or one open to the wider region
        return not loc.strip() or _has_term(loc, ANYWHERE | regions)
    return False
