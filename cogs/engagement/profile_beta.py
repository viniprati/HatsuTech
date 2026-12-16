"""Check one account in the test guild. Unknown results must never revoke a badge."""
import asyncio
from collections import OrderedDict
import logging
import time

import aiohttp
import discord

from config import TEST_GUILD_ID
from database import profile_beta_col
from utils import is_allowed_guild

log = logging.getLogger(__name__)
BETA_GUILD_ID = 1442105700246491189


def beta_source(guild_id):
    # Never redirect membership checks to a different server via an env override.
    return guild_id == TEST_GUILD_ID == BETA_GUILD_ID and is_allowed_guild(guild_id)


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
        # One authoritative lookup avoids treating cache misses or stale cached
        # members as conclusive. Never request a list or expose the response.
        try:
            member = await asyncio.wait_for(guild.fetch_member(uid), timeout=5)
        except discord.NotFound as error:
            return False if error.code == 10007 else None  # Unknown Member, not Unknown Guild
        except discord.RateLimited as error:
            self.retry_at = time.monotonic() + error.retry_after
            return None
        except (discord.HTTPException, aiohttp.ClientError, OSError, asyncio.TimeoutError):
            return None
        if not member or member.id != uid or member.guild.id != BETA_GUILD_ID or (member.bot and not probe):
            return None
        return True

    async def check_access(self):
        # Probe the bot's own membership after gateway readiness, without writing any profile.
        available = self.bot.user and await self._lookup(self.bot.user.id, probe=True)
        if available:
            log.info("profile_beta_access status=available")
        else:
            log.warning("profile_beta_access status=unconfirmed")

    def _remember(self, uid, present):
        self.recent[uid] = present
        self.recent.move_to_end(uid)
        if len(self.recent) > 10_000:
            self.recent.popitem(last=False)

    async def _save(self, uid, present, *, requested):
        key = {"_id": f"{BETA_GUILD_ID}:{uid}"}
        # Gateway events only update previously observed accounts. No guild roster.
        if requested or uid in self.recent:
            self._remember(uid, present)
        result = await asyncio.to_thread(
            profile_beta_col.update_one, key, {"$set": {"present": present}}, upsert=requested,
        )
        if not result.acknowledged:
            log.warning("profile_beta_state_not_saved")
        elif result.matched_count:
            self._remember(uid, present)

    async def observe(self, guild_id, user, present):
        if not beta_source(guild_id) or user.bot:
            return
        async with self.locks[user.id % len(self.locks)]:
            await self._save(user.id, present, requested=False)

    async def resolve(self, uid, *, source_guild=None):
        """Return (membership or None, using last confirmation). Serialize with join/leave events."""
        async with self.locks[uid % len(self.locks)]:
            # An authenticated interaction inside the test guild already proves membership.
            live = True if beta_source(source_guild) else await self._lookup(uid)
            if live is not None:
                await self._save(uid, live, requested=True)
                return live, False
            if uid not in self.recent:
                saved = await asyncio.to_thread(
                    profile_beta_col.find_one, {"_id": f"{BETA_GUILD_ID}:{uid}"}, {"present": 1},
                )
                if saved and type(saved.get("present")) is bool:
                    self._remember(uid, saved["present"])
            return self.recent.get(uid), True
