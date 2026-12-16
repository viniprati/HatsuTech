"""Admin backfill for the 2026 edition. Run in a worker, without Discord calls."""
from dataclasses import dataclass
from datetime import datetime, timezone
import logging
from threading import Lock

from pymongo import UpdateOne

from config import MAIN_GUILD_ID
from database import (
    TransactionUnavailable, get_db_failure_generation, guild_reward_receipts_col,
    is_db_online, msg_col, profiles_col, run_transaction, vip_col, voice_col,
)
from .profile_legacy import LEGACY, SAO_PAULO, VIP_DATES, listed_ids, receipt_query, vip_days
from .profile_rules import _doc_belongs, _earned, _user_matches, has_legacy_activity

log = logging.getLogger(__name__)
GID = str(MAIN_GUILD_ID)
YEAR = 2026
BADGE = LEGACY[YEAR][0]
BATCH_SIZE = 250
_sync_lock = Lock()


@dataclass
class SyncResult:
    eligible: int = 0
    existing: int = 0
    granted: int = 0
    conflicts: int = 0
    pending: int = 0
    interrupted: bool = False


def _valid_id(uid):
    return (isinstance(uid, str) and uid.isascii() and uid.isdecimal() and len(uid) <= 20
            and not uid.startswith("0") and int(uid) < 2**64)


def _candidates(now):
    """Collect all evidence before the first write, including accounts without profiles."""
    today = now.astimezone(SAO_PAULO).date()
    if today.year < YEAR:
        return set()
    generation = get_db_failure_generation()
    candidates = {uid for uid in listed_ids(YEAR) if _valid_id(uid)}
    fields = {"user_id": 1, "guild_id": 1, "active_days": 1, "activity_2026": 1}
    for doc in profiles_col.find({"_id": {"$regex": f"^{GID}:[0-9]+$"}}, fields):
        uid = doc["_id"].split(":")[1]
        if _valid_id(uid) and has_legacy_activity(doc, None, None, GID, uid, today, YEAR):
            candidates.add(uid)

    fields = {"user_id": 1, "guild_id": 1, "stats_daily": 1, "stats_weekly": 1, "stats_monthly": 1}
    for collection, chat in ((msg_col, True), (voice_col, False)):
        # Only the Café chat channel has trustworthy counters without a guild ID.
        scope = [GID, MAIN_GUILD_ID, None] if chat else [GID, MAIN_GUILD_ID]
        for doc in collection.find({"guild_id": {"$in": scope}}, fields):
            uid = doc["_id"]
            if _valid_id(uid) and has_legacy_activity(
                    None, doc if chat else None, None if chat else doc, GID, uid, today, YEAR):
                candidates.add(uid)

    for doc in vip_col.find({"guild_id": {"$in": [GID, MAIN_GUILD_ID]}}, {**VIP_DATES, "user_id": 1}):
        uid = str(doc["_id"]).split(":")[-1]
        if (_valid_id(uid) and doc["_id"] in (uid, f"{GID}:{uid}")
                and doc.get("user_id") in (None, uid, int(uid)) and any(vip_days(doc, now, YEAR))):
            candidates.add(uid)

    # Deduplicate high-volume receipts on MongoDB before transferring any results.
    for row in guild_reward_receipts_col.aggregate([
        {"$match": receipt_query(GID, now, YEAR)},
        {"$group": {"_id": {"$arrayElemAt": [{"$split": ["$_id", ":"]}, 1]}}},
    ]):
        if _valid_id(row["_id"]):
            candidates.add(row["_id"])
    # Resilient cursors can end early after a failure, even if another read reconnects.
    if not is_db_online() or get_db_failure_generation() != generation:
        raise TransactionUnavailable("Incomplete activity scan")
    return candidates


def _batch(session, users, now, simulate):
    """Read and credit each batch in the same retryable snapshot."""
    keys = {f"{GID}:{uid}": uid for uid in users}
    rows = profiles_col.find({"_id": {"$in": list(keys)}}, {"guild_id": 1, "user_id": 1, "earned": 1},
                             session=session)
    profiles = {row["_id"]: row for row in rows}
    existing = conflicts = 0
    writes = []
    for key, uid in keys.items():
        profile = profiles.get(key, {})
        earned = profile.get("earned", {})
        if not _doc_belongs(profile, GID) or not _user_matches(profile, uid) or not isinstance(earned, dict):
            conflicts += 1
        elif _earned(profile, BADGE):
            existing += 1
        elif BADGE in earned:
            conflicts += 1  # Leave malformed award values untouched for manual review.
        elif not simulate:
            writes.append(UpdateOne({"_id": key}, {
                "$setOnInsert": {"guild_id": GID, "user_id": uid},
                "$min": {f"earned.{BADGE}": now},
            }, upsert=True))
    if writes:
        result = profiles_col.bulk_write(writes, session=session)
        if not result.acknowledged or result.modified_count + result.upserted_count != len(writes):
            raise TransactionUnavailable("Unconfirmed legacy awards")
    return existing, len(writes), conflicts


def sync_2026(*, simulate=False, bot_ids=(), now=None):
    """Return None for a concurrent invocation. Report only committed batches."""
    if not _sync_lock.acquire(blocking=False):
        return None
    try:
        now = now or datetime.now(timezone.utc)
        users = sorted(_candidates(now).difference(bot_ids))
        report = SyncResult(eligible=len(users), pending=len(users))
        for start in range(0, len(users), BATCH_SIZE):
            batch = users[start:start + BATCH_SIZE]
            try:
                existing, granted, conflicts = run_transaction(
                    lambda session: _batch(session, batch, now, simulate)
                )
            except TransactionUnavailable:
                report.interrupted = True
                break
            report.existing += existing
            report.granted += granted
            report.conflicts += conflicts
            report.pending -= existing + granted + conflicts
        log.info("legacy_sync_2026 simulate=%s eligible=%s existing=%s granted=%s conflicts=%s interrupted=%s",
                 simulate, report.eligible, report.existing, report.granted, report.conflicts, report.interrupted)
        return report
    finally:
        _sync_lock.release()
