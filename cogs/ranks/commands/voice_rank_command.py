from __future__ import annotations
import discord
from discord.app_commands import Choice

from utils import ensure_guild_interaction, get_brt_keys
from ..voice_leaderboard import voice_leaders


async def execute(self, it: discord.Interaction, periodo: Choice[str] = None):
    await it.response.defer()
    if not await ensure_guild_interaction(it, "o comando /voice_rank"):
        return
    mode = periodo.value if periodo else "global"
    keys = get_brt_keys()

    if mode == "global":
        sort_target = "time"
        query = {}
        title_suf = "Global 🌍"
    else:
        key_map = {"daily": "day", "weekly": "week", "monthly": "month"}
        current_key = keys[key_map[mode]]
        query = {f"stats_{mode}.key": current_key}
        sort_target = f"stats_{mode}.value"
        title_suf = f"{periodo.name}"

    leaders = await voice_leaders(it.guild, query, sort_target)
    lines = [
        f"**{i}.** {member.mention} — `{seconds // 3600}h {(seconds % 3600) // 60}m`"
        for i, (member, seconds) in enumerate(leaders, start=1)
    ]

    desc = "\n".join(lines) if lines else "🦗 Nenhum membro atual ficou em call neste período."
    embed = discord.Embed(title=f"🎙️ Rank Voz - {title_suf}", description=desc, color=discord.Color.green())
    embed.set_footer(text="Reset automático às 00:00 (Brasília)")
    await it.followup.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
