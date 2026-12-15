"""Preserve a final before replacing its slot, including pre-ID events."""
from uuid import uuid4

from pymongo import ReturnDocument

from config import MAIN_GUILD_ID
from database import profile_finals_col
from cogs.engagement.profile_finals import last_final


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
