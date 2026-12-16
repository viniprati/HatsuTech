"""Credit an implemented idea by optional reference or by author and title."""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import re
from threading import Lock
import unicodedata

from config import MAIN_GUILD_ID
from database import get_db_failure_generation, profile_ideas_col

CONFIRMED = "approved_implemented"
_AUTHOR_LOCKS = tuple(Lock() for _ in range(64))
_FIELDS = {"author_id": 1, "title": 1, "reference": 1, "status": 1}
_GITHUB = re.compile(
    r"(?:(?:issue|pr)\s*#?\s*|#|https://github\.com/viniprati/hatsutech/(?:issues|pull)/)?"
    r"0*([1-9][0-9]{0,14})/?", re.ASCII | re.IGNORECASE,
)
_INTERNAL = re.compile(r"id:\s*([a-z0-9][a-z0-9._-]{0,63})", re.ASCII | re.IGNORECASE)


@dataclass(frozen=True)
class IdeaReceipt:
    inserted: bool
    author_id: int
    reference: str | None
    title: str
    total: int | None


def canonical_reference(value):
    ref = unicodedata.normalize("NFKC", value).strip()
    # Issues and pull requests share GitHub's number space within this repository.
    match = _GITHUB.fullmatch(ref)
    if match:
        return "#" + match[1]
    # Bare codes such as CAFE-42 are aliases for their explicit id: form.
    # Numeric references belong to GitHub unless they include the id: prefix.
    if re.fullmatch(r"[a-zA-Z][a-zA-Z0-9._-]*[0-9][a-zA-Z0-9._-]*", ref):
        ref = "id:" + ref
    match = _INTERNAL.fullmatch(ref)
    if match:
        return "id:" + match[1].lower()
    raise ValueError("Deixe a referência em branco ou use #83, a URL de uma issue ou PR do HatsuTech ou id:CAFE-42.")


def _title_key(title):
    folded = unicodedata.normalize("NFKD", " ".join(title.split()).casefold())
    return "".join(c for c in folded if not unicodedata.combining(c))


def _previous(gid, uid, ref, title_key, fallback_id):
    if ref:
        # An existing explicit reference always identifies its original author.
        # Different explicit references may legitimately have the same title.
        return (profile_ideas_col.find_one({"_id": f"{gid}:{ref}"}, _FIELDS)
                or profile_ideas_col.find_one({"_id": fallback_id}, _FIELDS))
    # Use the existing author/status index. Older referenced ideas have no title key.
    for row in profile_ideas_col.find({"guild_id": gid, "author_id": uid, "status": CONFIRMED}, _FIELDS):
        if isinstance(row.get("title"), str) and _title_key(row["title"]) == title_key:
            return row
    return None


def register_idea(author_id, title, reference: str | None, staff_id) -> IdeaReceipt | None:
    """Credit one immutable idea. A retry always describes the original author's record."""
    ref = canonical_reference(reference) if reference and reference.strip() else None
    title = " ".join(title.split())
    if not 1 <= len(title) <= 120 or any(unicodedata.category(c) in ("Cc", "Cf") for c in title):
        raise ValueError("Informe um título de 1 a 120 caracteres, sem controles invisíveis.")
    if any(type(uid) is not int or not 0 < uid < 2**64 for uid in (author_id, staff_id)):
        raise ValueError("Escolha um membro válido.")
    gid, uid = str(MAIN_GUILD_ID), str(author_id)
    title_key = _title_key(title)
    fallback_id = f"{gid}:title:{uid}:{sha256(title_key.encode('utf-8')).hexdigest()}"
    key = {"_id": f"{gid}:{ref}" if ref else fallback_id}
    inserted = False
    # Serialize mixed submissions with/without a reference in this bot. MongoDB
    # also enforces the unique key across concurrent writers and restarts.
    with _AUTHOR_LOCKS[author_id % len(_AUTHOR_LOCKS)]:
        generation = get_db_failure_generation()
        original = _previous(gid, uid, ref, title_key, fallback_id)
        if get_db_failure_generation() != generation:
            return None
        if original is None:
            result = profile_ideas_col.update_one(key, {"$setOnInsert": {
                "guild_id": gid, "reference": ref, "title": title, "author_id": uid,
                "status": CONFIRMED, "confirmed_by": str(staff_id), "confirmed_at": datetime.now(timezone.utc),
            }}, upsert=True)
            if not result.acknowledged:
                return None
            inserted = result.upserted_id is not None
            if not inserted:
                original = profile_ideas_col.find_one(key, _FIELDS)
    if not inserted:
        if (not original or original.get("status") != CONFIRMED
                or not str(original.get("author_id", "")).isdecimal() or not isinstance(original.get("title"), str)):
            return None
        author_id, title, ref = int(original["author_id"]), original["title"], original.get("reference")
    # A confirmed record implies at least one point. The resilient wrapper
    # returns zero on a failed count, so never report that as a real total.
    total = profile_ideas_col.count_documents({"guild_id": gid, "author_id": str(author_id), "status": CONFIRMED})
    return IdeaReceipt(inserted, author_id, ref, title, total or None)
