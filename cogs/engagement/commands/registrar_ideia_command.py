"""Private, explicit staff acknowledgement of an implemented idea."""
import asyncio
import logging

import discord

from config import MAIN_GUILD_ID
from utils import has_full_access, is_allowed_guild
from ..profile_ideas import register_idea

log = logging.getLogger(__name__)


async def execute(it, autor, titulo, referencia, confirmada):
    mentions = discord.AllowedMentions.none()
    try:
        if (not it.guild or it.guild.id != MAIN_GUILD_ID or not is_allowed_guild(it.guild.id)
                or it.user.bot or not (has_full_access(it.user) or it.user.guild_permissions.administrator)):
            return await it.response.send_message(
                "Só a administração autorizada do Animes Café pode registrar ideias.",
                ephemeral=True, allowed_mentions=mentions,
            )
        if not isinstance(autor, discord.Member) or autor.guild.id != it.guild.id or autor.bot:
            return await it.response.send_message(
                "Escolha um membro do Animes Café que não seja um bot.", ephemeral=True, allowed_mentions=mentions,
            )
        if confirmada is not True:
            return await it.response.send_message(
                "Nada registrado. Confirme somente ideias já aprovadas e implementadas no bot.",
                ephemeral=True, allowed_mentions=mentions,
            )
        await it.response.defer(ephemeral=True, thinking=True)
        try:
            result = await asyncio.to_thread(register_idea, autor.id, titulo, referencia, it.user.id)
        except ValueError as error:
            text = str(error)
        else:
            if result is None:
                text = "Não consegui confirmar o registro. Tente novamente com a mesma referência."
            else:
                inserted, author_id, ref = result
                text = ("**Ideia registrada no perfil do autor.**" if inserted else
                        "**Referência já registrada.** Nenhuma ideia foi somada.")
                text += f"\nReferência **`{ref}`** · Autor <@{author_id}>"
        await it.edit_original_response(content=text, allowed_mentions=mentions)
    except discord.HTTPException as error:
        log.warning("profile_idea_feedback_failed error_type=%s", type(error).__name__)
