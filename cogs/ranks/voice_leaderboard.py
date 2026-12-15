"""Voice rankings shared by /voice_rank, the admin panel and /userinfo."""
from __future__ import annotations

import asyncio
from itertools import islice

import discord

from database import voice_col


def _batches(query, field):
    # Read a single sorted cursor off the event loop. Old bot accounts and
    # departed members can occupy an entire batch before the first valid score.
    rows = iter(voice_col.find(query, {field: 1}).sort(field, -1))
    while batch := list(islice(rows, 50)):
        yield batch


async def voice_leaders(
    guild: discord.Guild, query: dict, field: str, *, limit: int = 10,
) -> list[tuple[discord.Member, int]]:
    batches = _batches(query, field)
    path = field.split(".")
    leaders = []
    while batch := await asyncio.to_thread(next, batches, None):
        for row in batch:
            try:
                uid = int(row["_id"])
                value = row
                for key in path:
                    value = value[key]
                seconds = int(value)
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            member = guild.get_member(uid)
            if member is None or member.bot or seconds <= 0:
                continue
            leaders.append((member, seconds))
            if len(leaders) == limit:
                return leaders
    return leaders


async def top_voice(guild: discord.Guild, query=None, field="time") -> tuple[discord.Member, int] | None:
    leaders = await voice_leaders(guild, query or {}, field, limit=1)
    return leaders[0] if leaders else None
