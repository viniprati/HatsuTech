"""An immutable staff confirmation per canonical reference, shared by both profile views."""
from datetime import datetime, timezone
import re
import unicodedata

from config import MAIN_GUILD_ID
from database import profile_ideas_col

CONFIRMED = "approved_implemented"
_GITHUB = re.compile(
    r"(?:(?:issue|pr)\s*#?\s*|#|https://github\.com/viniprati/hatsutech/(?:issues|pull)/)?"
    r"0*([1-9][0-9]{0,14})/?", re.ASCII | re.IGNORECASE,
)
_INTERNAL = re.compile(r"id:\s*([a-z0-9][a-z0-9._-]{0,63})", re.ASCII | re.IGNORECASE)


def canonical_reference(value):
    ref = unicodedata.normalize("NFKC", value).strip()
    # Issues and pull requests share GitHub's number space within this repository.
    match = _GITHUB.fullmatch(ref)
    if match:
        return "#" + match[1]
    match = _INTERNAL.fullmatch(ref)
    if match:
        return "id:" + match[1].lower()
    raise ValueError("Use #83, PR #83, a URL da issue ou PR do HatsuTech ou um ID como id:CAFE-42.")


def register_idea(author_id, title, reference, staff_id):
    """Return (inserted, original author, canonical reference), or None on an unconfirmed write."""
    ref = canonical_reference(reference)
    title = " ".join(title.split())
    if not 1 <= len(title) <= 120 or any(unicodedata.category(c) in ("Cc", "Cf") for c in title):
        raise ValueError("Informe um título de 1 a 120 caracteres, sem controles invisíveis.")
    if any(type(uid) is not int or not 0 < uid < 2**64 for uid in (author_id, staff_id)):
        raise ValueError("Escolha um membro válido.")
    gid = str(MAIN_GUILD_ID)
    key = {"_id": f"{gid}:{ref}"}
    # MongoDB's unique _id and equality-only upsert serialize simultaneous submissions.
    # No independent counter to increment, race or repair after a restart.
    result = profile_ideas_col.update_one(key, {"$setOnInsert": {
        "guild_id": gid, "reference": ref, "title": title, "author_id": str(author_id),
        "status": CONFIRMED, "confirmed_by": str(staff_id), "confirmed_at": datetime.now(timezone.utc),
    }}, upsert=True)
    if not result.acknowledged:
        return None
    if result.upserted_id is not None:
        return True, author_id, ref
    original = profile_ideas_col.find_one(key, {"author_id": 1})
    if original and str(original.get("author_id", "")).isdecimal():
        return False, int(original["author_id"]), ref
    return None
