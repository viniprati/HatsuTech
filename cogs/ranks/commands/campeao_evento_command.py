"""Private confirmation of a final that was not scored by the bot."""
import asyncio
import logging

import discord

from config import ADMIN_AUDIT_DM_USER_IDS, EVENTS_TEAM_ROLE_ID, MAIN_GUILD_ID
from utils import is_allowed_guild
from ..event_final import register_manual_win

log = logging.getLogger(__name__)


async def execute(it, membro, evento, modalidade):
    mentions = discord.AllowedMentions.none()
    try:
        authorized = it.user.id in ADMIN_AUDIT_DM_USER_IDS or any(
            role.id == EVENTS_TEAM_ROLE_ID for role in getattr(it.user, "roles", ())
        )
        if (not it.guild or it.guild.id != MAIN_GUILD_ID or not is_allowed_guild(it.guild.id)
                or it.user.bot or not authorized):
            return await it.response.send_message(
                "Sua conta não tem autorização para registrar vencedores aqui.",
                ephemeral=True, allowed_mentions=mentions,
            )
        if not isinstance(membro, discord.Member) or membro.guild.id != it.guild.id or membro.bot:
            return await it.response.send_message(
                "Escolha um membro do Animes Café que não seja um bot.", ephemeral=True, allowed_mentions=mentions,
            )
        await it.response.defer(ephemeral=True, thinking=True)
        try:
            receipt = await asyncio.to_thread(register_manual_win, membro.id, evento, modalidade, it.user.id)
        except ValueError as error:
            text = str(error)
        else:
            if receipt is None:
                text = "Não consegui confirmar a vitória. Tente de novo com o mesmo membro, edição e modalidade."
            else:
                title = discord.utils.escape_markdown(discord.utils.escape_mentions(receipt.title))
                mode = "Lobby" if modalidade == "config" else "Evento 2"
                status = ("**Vitória registrada.**" if receipt.added else
                          "**Vitória já registrada.** Nenhuma vitória extra foi somada.")
                badge = ("**Campeão de Eventos** disponível no perfil." if receipt.awarded else
                         "A edição foi salva. Não consegui confirmar a insígnia. Consulte `/perfil` para atualizar.")
                text = (f"{status}\n<@{membro.id}> · {title} · {mode}\n{badge}\n"
                        "Essa edição conta uma vez para **Tríplice Coroa**.")
        await it.edit_original_response(content=text, allowed_mentions=mentions)
    except discord.HTTPException as error:
        log.warning("event_champion_feedback_failed error_type=%s", type(error).__name__)
