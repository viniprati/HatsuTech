from __future__ import annotations
from ..cog import *
from ..monthly_chat import monthly_leaders


async def execute(self, it: discord.Interaction, periodo: Choice[str] = None):
    await it.response.defer()
    if not await ensure_guild_interaction(it, "o comando /rank"):
        return
    mode = periodo.value if periodo else "global"
    keys = get_brt_keys()

    if mode == "global":
        sort_target = "count"
        query = {}
        display_val = "count"
        title_suf = "Global 🌍"
    else:
        key_map = {"daily": "day", "weekly": "week", "monthly": "month"}
        current_key = keys[key_map[mode]]
        query = {f"stats_{mode}.key": current_key}
        sort_target = f"stats_{mode}.value"
        display_val = sort_target
        title_suf = f"{periodo.name}"

    if mode == "monthly":
        leaders = await asyncio.to_thread(monthly_leaders, it.guild, keys["month"])
        lines = [f"**{i}.** {member.mention} — `{fmt_rank_score(score)} pts`"
                 for i, (member, score) in enumerate(leaders, 1)]
    else:
        lb = await asyncio.to_thread(lambda: list(msg_col.find(query).sort(sort_target, -1).limit(50)))
        lines = _rank_lines(lb, it.guild, display_val)

    desc = "\n".join(lines) if lines else "🦗 Nenhum membro atual pontuou neste período ainda."
    embed = discord.Embed(title=f"🏆 Rank Chat - {title_suf}", description=desc, color=discord.Color.purple())
    embed.set_footer(text="Reset automático às 00:00 (Brasília)")
    await it.followup.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())


def _rank_lines(lb, guild, display_val):
    lines = []
    for u in lb:
        try:
            uid = int(u["_id"])
        except (KeyError, TypeError, ValueError):
            continue
        member = guild.get_member(uid)
        if member is None:
            continue
        val = u
        try:
            if "." in display_val:
                for k in display_val.split("."): val = val[k]
            else:
                val = val[display_val]
        except: val = 0
        if float(val) <= 0:
            continue
        i = len(lines) + 1
        lines.append(f"**{i}.** {member.mention} — `{fmt_rank_score(val)} pts`")
        if len(lines) >= 10:
            break

    return lines
