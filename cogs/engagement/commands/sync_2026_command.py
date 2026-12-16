"""Private administrative command for the 2026 Legacy backfill."""
import asyncio
import logging

import discord

from config import ADMIN_AUDIT_DM_USER_IDS, MAIN_GUILD_ID
from utils import is_allowed_guild
from ..profile_legacy_sync import sync_2026
from ..profile_renderer import _number

log = logging.getLogger(__name__)


def _summary(result, simulate):
    if result is None:
        return "Já existe uma sincronização em andamento. Aguarde a conclusão."
    action = "Simulação" if simulate else "Sincronização"
    lines = [
        f"**Legado do Café · 2026 — {action}**",
        f"Contas com evidência · **{_number(result.eligible)}**",
        f"Já tinham a insígnia · **{_number(result.existing)}**",
    ]
    if simulate:
        lines.append("Nenhum perfil foi alterado.")
        if not result.interrupted:
            lines.append(f"Receberiam a insígnia · **{_number(result.pending)}**")
    else:
        lines.append(f"Novas concessões confirmadas · **{_number(result.granted)}**")
    if result.conflicts:
        lines.append(f"Registros inconsistentes preservados · **{_number(result.conflicts)}**")
    if result.interrupted:
        lines.append("Operação interrompida. Totais parciais. Repita o comando com as mesmas opções.")
    elif simulate:
        lines.append("Para conceder, execute `/sync_2026` sem a opção de simulação.")
    else:
        lines.append("Processamento concluído. As próximas concessões continuam pelo `/perfil`.")
    return "\n".join(lines)


async def execute(it, simular=False):
    mentions = discord.AllowedMentions.none()
    try:
        if (not it.guild or it.guild.id != MAIN_GUILD_ID or not is_allowed_guild(it.guild.id)
                or it.user.bot or it.user.id not in ADMIN_AUDIT_DM_USER_IDS):
            return await it.response.send_message(
                "Sua conta não tem autorização para sincronizar o Legado aqui.",
                ephemeral=True, allowed_mentions=mentions,
            )
        await it.response.defer(ephemeral=True, thinking=True)
        # Skip known bots without requiring current Discord membership or issuing REST calls.
        bots = {str(member.id) for member in it.guild.members if member.bot}
        try:
            result = await asyncio.to_thread(sync_2026, simulate=simular, bot_ids=bots)
            content = _summary(result, simular)
        except Exception as error:
            log.warning("legacy_sync_2026_failed error_type=%s", type(error).__name__)
            content = ("Não consegui confirmar a sincronização. Verifique o banco e a lista privada de 2026. "
                       "Você pode repetir o comando sem duplicar concessões.")
        await it.edit_original_response(content=content, allowed_mentions=mentions)
    except discord.HTTPException as error:
        log.warning("legacy_sync_2026_feedback_failed error_type=%s", type(error).__name__)
