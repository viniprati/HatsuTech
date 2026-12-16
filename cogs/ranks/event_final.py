"""Preserve automatic scores and staff-confirmed finals for profile achievements."""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import unicodedata
from uuid import uuid4

from pymongo import ReturnDocument

from config import MAIN_GUILD_ID
from database import profile_finals_col
from cogs.engagement.profile_finals import EVENT_MODES, last_final
from cogs.engagement.profile_service import save_event_champion


def _archive(doc):
    gid = str(MAIN_GUILD_ID)
    final = last_final(doc, gid)
    if not final:
        return True
    key = f"{gid}:{final['kind']}:{final['edition']}"
    return profile_finals_col.update_one({"_id": key}, {"$setOnInsert": final}, upsert=True).acknowledged


def close_event(collection, query, guild_id):
    gid = str(guild_id)
    previous = collection.find_one(query)
    if not previous or str(previous.get("edition_guild_id", gid)) != gid:
        return None
    # Also retries a previous interrupted archive. Never overwrite the last
    # copy of a result if it has not been durably recorded.
    if not _archive(previous):
        return None
    closed = collection.find_one_and_update(
        {**query, "edition_id": previous.get("edition_id")},
        [{"$set": {"active": False, "last_event_scores": {"$ifNull": ["$current_scores", {}]},
                   "last_event_id": {"$ifNull": ["$edition_id", uuid4().hex]},
                   "last_event_guild_id": gid}}],
        return_document=ReturnDocument.AFTER,
    )
    if closed:
        # The final remains readable in the event slot even on a write failure.
        _archive(closed)
    return closed


@dataclass(frozen=True)
class ManualWin:
    title: str
    added: bool
    awarded: bool


def manual_edition(event):
    """Keep a stable edition across spelling variants, recipients and mode changes."""
    title = " ".join(unicodedata.normalize("NFKC", event).split())
    if not 1 <= len(title) <= 100 or not title.isprintable() or not any(c.isalpha() for c in title):
        raise ValueError("Informe o nome da edição com até 100 caracteres, por exemplo Torneio de Natal 2026.")
    folded = unicodedata.normalize("NFD", title.casefold())
    key = "".join(c for c in folded if not unicodedata.combining(c))
    return title, "manual-" + sha256(key.encode("utf-8")).hexdigest()


def register_manual_win(member_id: int, event: str, mode: str, actor_id: int) -> ManualWin | None:
    if mode not in EVENT_MODES:
        raise ValueError("Escolha Lobby ou Evento 2.")
    if any(type(value) is not int or not 0 < value < 2**64 for value in (member_id, actor_id)):
        raise ValueError("Escolha um membro válido.")
    title, edition = manual_edition(event)
    gid, uid = str(MAIN_GUILD_ID), str(member_id)
    now = datetime.now(timezone.utc)
    proof = {"by": str(actor_id), "at": now}
    # Reserve one modality for the entire edition. The first write includes
    # the first winner, so an interrupted request cannot leave an empty final.
    key = {"_id": f"{gid}:{edition}"}
    result = profile_finals_col.update_one(key, {"$setOnInsert": {
        "guild_id": gid, "kind": mode, "edition": edition, "manual_title": title,
        "winners": [uid], "confirmations": {uid: proof},
    }}, upsert=True)
    if not result.acknowledged:
        return None
    added = result.upserted_id is not None
    if not added:
        final = profile_finals_col.find_one(key, {"kind": 1, "manual_title": 1})
        if not final:
            return None
        if final["kind"] != mode:
            raise ValueError("Essa edição já existe em outra modalidade. Confira o nome e a modalidade originais.")
        title = final["manual_title"]
        # A tie adds a distinct co-winner. A retry cannot overwrite the first confirmation.
        tie = profile_finals_col.update_one(
            {**key, "kind": mode, "winners": {"$ne": uid}},
            {"$addToSet": {"winners": uid}, "$set": {f"confirmations.{uid}": proof}},
        )
        if not tie.acknowledged:
            return None
        added = bool(tie.modified_count)
    # The durable final can also restore this award on the next /perfil.
    return ManualWin(title, added, save_event_champion(uid, now))
