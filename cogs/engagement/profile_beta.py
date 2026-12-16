"""Track only the requesting member's most recently verified stay in the test guild."""
import asyncio
from collections import OrderedDict
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import datetime, timezone
import logging
import time

import aiohttp
import discord

from config import MAIN_GUILD_ID, TEST_GUILD_ID
from database import profile_beta_col, profiles_col
from utils import is_allowed_guild
from .profile_special import BETA, BetaState

log = logging.getLogger(__name__)
BETA_GUILD_ID = 1442105700246491189


def beta_source(guild_id):
    # Never redirect membership checks to a different server via an env override.
    return guild_id == TEST_GUILD_ID == BETA_GUILD_ID and is_allowed_guild(guild_id)


def confirmed_stay(joined_at, *, now=None):
    """Use complete 24-hour periods. An incomplete Discord response proves no duration."""
    if not isinstance(joined_at, datetime) or joined_at.tzinfo is None:
        return None
    joined = joined_at.astimezone(timezone.utc)
    elapsed = (now or datetime.now(timezone.utc)) - joined
    if elapsed.days < 0:
        return None
    # ISO UTC retains Discord's precision across a BSON round trip.
    return BetaState(True, joined.isoformat(), elapsed.days)


def _snapshot(doc):
    if doc and doc.get("present") is False:
        return BetaState(False)
    if (doc and doc.get("present") is True and isinstance(doc.get("joined_at"), str)
            and type(doc.get("days")) is int and doc["days"] >= 0):
        return BetaState(True, doc["joined_at"], doc["days"])
    # Old boolean-only records have no evidence for even the first seven days.
    return BetaState(None)


def _key(uid):
    return {"_id": f"{BETA_GUILD_ID}:{uid}"}


def _record(uid, state, *, requested):
    key = _key(uid)
    doc = profile_beta_col.find_one(key)
    previous = _snapshot(doc)
    # Remove the saved choice in both profiles before advancing the snapshot.
    # A changed join timestamp also detects a full leave/rejoin while offline.
    changed = previous.joined_at is not None and previous.joined_at != state.joined_at
    if not state.eligible or changed:
        result = profiles_col.update_many(
            {"_id": {"$in": [f"{gid}:{uid}" for gid in (MAIN_GUILD_ID, BETA_GUILD_ID)]}, "featured": BETA},
            {"$pull": {"featured": BETA}},
        )
        if not result.acknowledged:
            log.warning("profile_beta_removal_not_saved")
            return
    # Gateway events update only previously queried accounts. No guild roster.
    if state != previous and (requested or doc):
        result = profile_beta_col.update_one(
            key, {"$set": {"present": state.present, "joined_at": state.joined_at, "days": state.days}},
            upsert=requested,
        )
        if not result.acknowledged:
            log.warning("profile_beta_state_not_saved")
    return bool(doc)


class BetaMembership:
    def __init__(self, bot):
        self.bot = bot
        self.recent = OrderedDict()
        self.locks = [asyncio.Lock() for _ in range(64)]
        self.retry_at = 0.0

    async def _lookup(self, uid, *, probe=False):
        if not beta_source(BETA_GUILD_ID) or time.monotonic() < self.retry_at:
            return None
        guild = self.bot.get_guild(BETA_GUILD_ID)
        if guild is None or guild.unavailable:
            return None
        try:
            member = await asyncio.wait_for(guild.fetch_member(uid), timeout=5)
        except discord.NotFound as error:
            return BetaState(False) if error.code == 10007 else None
        except discord.RateLimited as error:
            self.retry_at = time.monotonic() + error.retry_after
            return None
        except (discord.HTTPException, aiohttp.ClientError, OSError, asyncio.TimeoutError):
            return None
        if not member or member.id != uid or member.guild.id != BETA_GUILD_ID or (member.bot and not probe):
            return None
        return confirmed_stay(getattr(member, "joined_at", None))

    async def check_access(self):
        # Probe the bot's own membership without writing any profile.
        state = self.bot.user and await self._lookup(self.bot.user.id, probe=True)
        if state and state.present:
            log.info("profile_beta_access status=available")
        else:
            log.warning("profile_beta_access status=unconfirmed")

    def _remember(self, uid, state):
        self.recent[uid] = state
        self.recent.move_to_end(uid)
        if len(self.recent) > 10_000:
            self.recent.popitem(last=False)

    async def observe(self, guild_id, user, present):
        if not beta_source(guild_id) or user.bot:
            return
        state = confirmed_stay(getattr(user, "joined_at", None)) if present else BetaState(False)
        if state is None:
            return
        async with self.locks[user.id % len(self.locks)]:
            known = await asyncio.to_thread(_record, user.id, state, requested=False)
            if known or user.id in self.recent:
                self._remember(user.id, state)

    @asynccontextmanager
    async def verified(self, uid, *, member=None):
        """Keep a highlight write inside the same lock as its check and gateway changes."""
        async with self.locks[uid % len(self.locks)]:
            # Only an interaction in the test guild carries the relevant join timestamp.
            state = None
            if member and member.id == uid and beta_source(member.guild.id):
                state = confirmed_stay(getattr(member, "joined_at", None))
            if state is None:
                state = await self._lookup(uid)
            if state is not None:
                await asyncio.to_thread(_record, uid, state, requested=True)
            else:
                last = self.recent.get(uid)
                if not last or last.present is None:
                    last = _snapshot(await asyncio.to_thread(profile_beta_col.find_one, _key(uid)))
                state = replace(last, stale=True)
            self._remember(uid, state)
            yield state

    async def resolve(self, uid, *, member=None):
        async with self.verified(uid, member=member) as state:
            return state
