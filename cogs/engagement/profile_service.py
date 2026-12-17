"""Profile reads and bounded activity records through resilient collections."""
from __future__ import annotations

import asyncio
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
import logging

from config import MAIN_GUILD_ID
from database import (
    eco_users_col, event_col, get_db_failure_generation, guild_reward_receipts_col, guilds_col, is_db_online, msg_col,
    guild_contributions_col, guild_history_col, profile_finals_col, profile_ideas_col, profiles_col, vip_col, voice_col,
)
from utils import BOT_OWNER_ID, get_data_guild_id
from .profile_exclusive import EXCLUSIVE_NAMES
from .profile_finals import EVENT_MODES, winners
from .profile_ideas import CONFIRMED
from .profile_legacy import (
    ACTIVITY_YEARS, LEGACY, SAO_PAULO, VIP_DATES, activity_receipts, listed_years, receipt_query, vip_days,
)
from .profile_rules import _doc_belongs, _earned, _finite, _user_matches, build_profile, has_legacy_activity

log = logging.getLogger(__name__)
MAX_ACTIVITY_CACHE = 10_000


def _previous_presence(gid, uid, chat, now):
    """Import exact local dates only. A global voice counter can include AFK time."""
    matches = activity_receipts(gid, uid, {"$gte": now - timedelta(days=7), "$lte": now})
    dates = {row["_id"] for row in guild_reward_receipts_col.aggregate([
        {"$match": matches},
        {"$group": {"_id": {"$dateToString": {"date": "$created_at", "format": "%Y-%m-%d",
                                               "timezone": SAO_PAULO.key}}}},
    ])}
    daily = chat.get("stats_daily")
    if (_doc_belongs(chat, gid) and _user_matches(chat, uid) and isinstance(daily, dict)
            and _finite(daily.get("value"), 0) > 0):
        try:
            day = date.fromisoformat(daily["key"])
        except (KeyError, TypeError, ValueError):
            pass
        else:
            if day <= now.astimezone(SAO_PAULO).date() and day.isoformat() == daily["key"]:
                dates.add(day.isoformat())
    return sorted(dates)


def _legacy_years(gid, uid, stored, chat, voice, now):
    years = listed_years(uid)
    today = now.astimezone(SAO_PAULO).date()
    owners = None
    for year in ACTIVITY_YEARS:
        if year > today.year or year in years or _earned(stored, LEGACY[year][0]):
            continue
        if has_legacy_activity(stored, chat, voice, gid, uid, today, year):
            years.add(year)
            continue
        if guild_reward_receipts_col.find_one(receipt_query(gid, now, year, uid), {"_id": 1}):
            years.add(year)
            continue
        if owners is None:
            owners = list(vip_col.find({
                "_id": {"$in": [uid, f"{gid}:{uid}"]}, "guild_id": {"$in": [gid, int(gid)]},
                "user_id": {"$in": [uid, int(uid), None]},
            }, VIP_DATES))
        if any(day for owner in owners for day in vip_days(owner, now, year)):
            years.add(year)
    return years


def save_event_champion(uid: str, now: datetime) -> bool:
    """Automatic and staff-confirmed finals preserve the same first award."""
    gid = str(MAIN_GUILD_ID)
    result = profiles_col.update_one(
        {"_id": f"{gid}:{uid}"},
        {"$min": {"earned.campeao_de_eventos": now},
         "$setOnInsert": {"guild_id": gid, "user_id": uid}},
        upsert=True,
    )
    return bool(result.acknowledged)


async def record_event_achievements(guild, scores: dict, *, source: str):
    """Keep newly observed winners when an event closes, before later editions replace it."""
    if guild is None or guild.id != MAIN_GUILD_ID or not isinstance(scores, dict):
        return
    winner_ids = winners(scores)
    now = datetime.now(timezone.utc)
    saved = 0
    for winner in winner_ids:
        uid = int(winner)
        member = guild.get_member(uid)
        if member is not None and member.bot:
            continue
        if not await asyncio.to_thread(save_event_champion, winner, now):
            log.warning("profile_event_awards_incomplete source=%s saved=%s winners=%s", source, saved, len(winner_ids))
            return
        saved += 1
    log.info("profile_event_awards_saved source=%s saved=%s", source, saved)


def member_facts(member) -> dict:
    guild = member.guild
    primary = getattr(member, "primary_guild", None)
    return {
        "user_id": str(member.id), "guild_id": str(guild.id),
        "data_guild_id": str(get_data_guild_id(guild.id)),
        "main_guild_id": str(MAIN_GUILD_ID),
        "display_name": member.display_name, "username": member.name,
        "server_name": guild.name, "joined_at": member.joined_at,
        "role_ids": [role.id for role in member.roles],
        "premium_since": member.premium_since,
        "server_tag": bool(
            primary and getattr(primary, "id", None) == guild.id
            and getattr(primary, "identity_enabled", False)
        ),
        "owner_id": BOT_OWNER_ID,
    }


class ProfileService:
    def __init__(self):
        self.activity_cache = OrderedDict()
        self.activity_lock = asyncio.Lock()

    @staticmethod
    def read_profile(facts: dict, request_id: str) -> dict:
        """Called in a worker thread; never create economy records just to read."""
        key = f"{facts['guild_id']}:{facts['user_id']}"
        initial_failures = get_db_failure_generation()
        stored = profiles_col.find_one({"_id": key}) or {}
        online = is_db_online() and get_db_failure_generation() == initial_failures
        chat = voice = economy = team = None
        idea_count = None
        events, finals, contributions, slot_receipts = [], [], [], []
        now = datetime.now(timezone.utc)
        legacy_years = set()
        imported = []
        if online:
            uid = facts["user_id"]
            gid = facts["data_guild_id"]
            if gid == str(MAIN_GUILD_ID):
                idea_count = profile_ideas_col.count_documents({
                    "guild_id": gid, "author_id": uid, "status": CONFIRMED,
                })
                chat = msg_col.find_one({"_id": uid}) or {}
                voice = voice_col.find_one({"_id": uid}) or {}
                # Read closed memberships first. An exit racing this read may
                # postpone an award, but cannot count the same XP twice.
                contributions = list(guild_contributions_col.find({"server_id": gid, "user_id": uid}))
                team = guilds_col.find_one({"members.user_id": {"$in": [int(uid), uid]}})
                events = [event_col.find_one({"_id": config}, {
                    "last_event_id": 1, "last_event_guild_id": 1, "guild_id": 1, "last_event_scores": 1,
                }) or {} for config in EVENT_MODES]
                finals = list(profile_finals_col.find({"guild_id": gid, "winners": uid}, {
                    "guild_id": 1, "winners": {"$elemMatch": {"$eq": uid}}, "kind": 1, "edition": 1,
                }))
                team_ids = {row["team_id"] for row in contributions if "team_id" in row}
                if team and "_id" in team:
                    team_ids.add(team["_id"])
                if team_ids:
                    slot_receipts = list(guild_history_col.find({
                        "guild_id": {"$in": list(team_ids)}, "type": {"$in": ["slot_donation", "slot_purchase"]},
                    }))
                if facts["guild_id"] == gid:
                    legacy_years = _legacy_years(gid, uid, stored, chat, voice, now)
                    if "presence_import" not in stored:
                        imported = _previous_presence(gid, uid, chat, now)
                        stored = {**stored, "presence_import": imported}
            economy = eco_users_col.find_one({"_id": f"{gid}:{uid}"}) or {"guild_id": gid, "user_id": uid}
            online = is_db_online() and get_db_failure_generation() == initial_failures
        profile = build_profile(
            facts, chat_doc=chat, voice_doc=voice, economy_doc=economy,
            guild_doc=team, profile_doc=stored, event_docs=events,
            finals=finals, contributions=contributions, slot_receipts=slot_receipts, idea_count=idea_count,
            data_available=online, now=now, legacy_years=legacy_years,
        )
        profile["persistence_available"] = online
        newly = profile.get("newly_unlocked", [])
        if online and (newly or imported):
            # $min keeps the first confirmed observation during concurrent requests.
            update = {"$setOnInsert": {"guild_id": facts["guild_id"], "user_id": facts["user_id"]}}
            if newly:
                update["$min"] = {f"earned.{badge}": now for badge in newly}
            if imported:
                update["$addToSet"] = {"presence_import": {"$each": imported}}
            result = profiles_col.update_one(
                {"_id": key}, update, upsert=True,
            )
            profile["persistence_available"] = bool(result.acknowledged)
            log.log(
                logging.INFO if result.acknowledged else logging.WARNING,
                "profile_achievements_observed request_id=%s count=%s saved=%s",
                request_id, len(newly), bool(result.acknowledged),
            )
        return profile

    @staticmethod
    def save_settings(guild_id: int, user_id: int, settings: dict) -> bool:
        # Callers validate values; this allowlist prevents writing achievement facts.
        values = {key: settings[key] for key in ("bio", "theme", "featured") if key in settings}
        if not values:
            return True
        target = {"_id": f"{guild_id}:{user_id}"}
        # Recheck ownership in the write itself, even for a previously opened modal.
        exclusive = [aid for aid in values.get("featured", []) if aid in EXCLUSIVE_NAMES]
        if exclusive:
            if guild_id != MAIN_GUILD_ID or len(exclusive) != 1:
                return False
            target.update(guild_id=str(guild_id), user_id=str(user_id), exclusive_badge=exclusive[0])
        result = profiles_col.update_one(
            target,
            {"$set": {**values, "updated_at": datetime.now(timezone.utc)},
             "$setOnInsert": {"guild_id": str(guild_id), "user_id": str(user_id)}},
            upsert=not exclusive,
        )
        return bool(result.acknowledged and (not exclusive or result.matched_count == 1))

    async def record_activity(self, member, now: datetime | None = None):
        if not is_db_online():
            return
        now = now or datetime.now(timezone.utc)
        local_day = now.astimezone(SAO_PAULO).date()
        day = local_day.isoformat()
        key = f"{member.guild.id}:{member.id}"
        # One successful write per member/day; cap in memory and on disk.
        async with self.activity_lock:
            if self.activity_cache.get(key) == day:
                return
            fields = {
                "guild_id": str(member.guild.id), "user_id": str(member.id),
                "active_days": {"$slice": [
                    {"$setUnion": [{"$ifNull": ["$active_days", []]}, [day]]}, 7,
                ]},
            }
            # Seed once from the historic presence set before the seven-day
            # window changes. Two distinct dates per month suffice thereafter.
            seed = {"$setUnion": [{"$ifNull": ["$active_days", []]},
                                  {"$cond": [{"$ifNull": ["$activity_2026", False]}, ["$activity_2026"], []]}]}
            fields["presence_days"] = {"$let": {
                "vars": {"days": {"$ifNull": ["$presence_days", seed]}},
                "in": {"$cond": [
                    {"$gte": [{"$size": {"$filter": {
                        "input": "$$days", "as": "d",
                        "cond": {"$eq": [{"$substrBytes": ["$$d", 0, 7]}, day[:7]]},
                    }}}, 2]},
                    "$$days", {"$setUnion": ["$$days", [day]]},
                ]},
            }}
            if member.guild.id == MAIN_GUILD_ID and local_day.year in ACTIVITY_YEARS:
                # Retain proof beyond the seven-day cap. Only /perfil grants the pin.
                marker = f"activity_{local_day.year}"
                fields[marker] = {"$ifNull": [f"${marker}", day]}
            result = await asyncio.to_thread(
                profiles_col.update_one, {"_id": key}, [{"$set": fields}], upsert=True,
            )
            if result.acknowledged:
                self.activity_cache[key] = day
                self.activity_cache.move_to_end(key)
                while len(self.activity_cache) > MAX_ACTIVITY_CACHE:
                    self.activity_cache.popitem(last=False)
            else:
                log.debug("profile_activity_not_saved source=database")
