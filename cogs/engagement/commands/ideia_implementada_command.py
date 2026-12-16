"""Manual credit for an approved idea after the bot implements it."""
import asyncio
import logging

import discord

from config import ADMIN_AUDIT_DM_USER_IDS, MAIN_GUILD_ID
from utils import is_allowed_guild
from ..profile_ideas import register_idea
from ..profile_special import idea_badge

log = logging.getLogger(__name__)


def _confirmation(receipt):
    if receipt is None:
        return "Não consegui confirmar o registro. Tente novamente com os mesmos dados."
    heading = ("**Ideia registrada · +1 ponto**" if receipt.inserted
               else "**Ideia já registrada.** Nenhum ponto adicionado.")
    title = discord.utils.escape_markdown(discord.utils.escape_mentions(receipt.title))
    total = receipt.total
    if total is None:
        progress = "Total e nível indisponíveis. Consulte de novo com os mesmos dados."
    else:
        level = idea_badge(total)["level"]
        points = "1 ponto" if total == 1 else f"{total} pontos"
        progress = f"**{points} · Idealizador da Hatsu · {level}**"
    author = f"Autor <@{receipt.author_id}>"
    if receipt.reference:
        author += f" · Referência `{receipt.reference}`"
    return f"{heading}\n{title}\n{author}\n{progress}"


async def execute(it, membro, ideia, referencia=None):
    mentions = discord.AllowedMentions.none()
    try:
        if (not it.guild or it.guild.id != MAIN_GUILD_ID or not is_allowed_guild(it.guild.id)
                or it.user.bot or it.user.id not in ADMIN_AUDIT_DM_USER_IDS):
            return await it.response.send_message(
                "Sua conta não tem autorização para registrar ideias aqui.",
                ephemeral=True, allowed_mentions=mentions,
            )
        if not isinstance(membro, discord.Member) or membro.guild.id != it.guild.id or membro.bot:
            return await it.response.send_message(
                "Escolha um membro do Animes Café que não seja um bot.", ephemeral=True, allowed_mentions=mentions,
            )
        await it.response.defer(ephemeral=True, thinking=True)
        try:
            receipt = await asyncio.to_thread(register_idea, membro.id, ideia, referencia, it.user.id)
        except ValueError as error:
            text = str(error)
        else:
            text = _confirmation(receipt)
        await it.edit_original_response(content=text, allowed_mentions=mentions)
    except discord.HTTPException as error:
        log.warning("profile_idea_feedback_failed error_type=%s", type(error).__name__)
