"""Own-server profile cards; all settings are scoped to the interaction author."""
from __future__ import annotations

import asyncio
import io
import logging
import math
import time
from itertools import chain
from uuid import uuid4

import discord

from utils import is_allowed_guild
from ..profile_exclusive import EXCLUSIVE_NAMES
from ..profile_renderer import (
    BADGE_SPECS, TRIUMPH_SPECS, MAX_AVATAR_BYTES, _number, _progress, badge_png, format_hours, profile_description,
)
from ..profile_service import member_facts
from ..profile_special import BETA, beta_badge

log = logging.getLogger(__name__)
THEMES = {"cafe": "Café", "sakura": "Sakura", "midnight": "Meia-noite"}
COLLECTION_GROUPS = ("achievements", "triumphs", "special", "legacy", "exclusive")
OPTION_DESCRIPTIONS = {
    **dict.fromkeys(TRIUMPH_SPECS, "Conquista triunfante"),
    **dict.fromkeys(EXCLUSIVE_NAMES, "Insígnia Exclusiva"),
}
UNITS = {"days": "dias", "active_days": "dias", "voice_hours": "h", "chat": "pontos", "guild_xp": "XP",
         "wins": "vitórias", "podiums": "meses", "months": "meses", "team_xp": "XP", "master": "insígnias",
         "legacy_editions": "edições"}


def badge_status(badge, featured):
    detail = badge.get("detail")
    prefix = f"**{detail}**\n" if detail else ""
    if badge["unlocked"]:
        if badge["id"] in featured:
            return "featured", prefix + "Desbloqueada · Em destaque"
        return "unlocked", prefix + "Desbloqueada"
    if not badge["available"]:
        return "locked", detail or "Dados indisponíveis"
    spec = BADGE_SPECS.get(badge["id"]) or TRIUMPH_SPECS.get(badge["id"])
    if spec is None:
        return "locked", prefix + "Bloqueada"
    kind = spec[1]
    if kind not in UNITS:
        return "locked", "Bloqueada"
    current = badge["current"]
    value = format_hours(current) if kind == "voice_hours" else _number(math.floor(current))
    second = {"wins": "modalidades", "months": "dias neste mês", "team_xp": "expansões"}
    if kind in second:
        progress = f"{_number(min(current, badge['target']))} de {_number(badge['target'])} {UNITS[kind]}"
        detail = f"{min(badge['secondary'], 2)} de 2 {second[kind]}"
        return "locked", f"**{progress}**\n**{detail}** · Bloqueada"
    return "locked", f"**{value} de {_number(badge['target'])} {UNITS[kind]}** · Bloqueada"


def _badge_rows(view, group, featured, artwork):
    for badge in group:
        _, status = badge_status(badge, featured)
        text = f"**{badge['name']}**\n{badge['description']}\n{status}"
        if artwork:
            thumb = discord.ui.Thumbnail(f"attachment://{badge['id']}.png", description=badge["name"])
            view.add_item(discord.ui.Section(text, accessory=thumb))
        else:
            view.add_item(discord.ui.TextDisplay(text))


def collection_pages(profile):
    """Keep the extra sections together within Discord's ten-file limit."""
    regular = profile["achievements"]
    pages = [regular[i:i + 10] for i in range(0, len(regular), 10)] or [[]]
    groups = [[page, [], [], [], []] for page in pages]
    for index, key in enumerate(COLLECTION_GROUPS[1:], 1):
        section = profile.get(key, [])
        if sum(map(len, groups[-1])) + len(section) > 10:
            groups.append([[] for _ in COLLECTION_GROUPS])
        groups[-1][index] = section
    return [tuple(group) for group in groups]


def collection_view(profile, artwork, page=0):
    """Each private message stays within ten attachments and 40 components."""
    featured = profile.get("featured", [])
    view = discord.ui.LayoutView()
    badges, triumphs, special, legacy, exclusive = collection_pages(profile)[page]
    earned = [b for b in badges if b["unlocked"]]
    earned.sort(key=lambda b: featured.index(b["id"]) if b["id"] in featured else len(featured))
    goals, missing, creator = [], [], []
    for badge in badges:
        if badge["unlocked"]:
            continue
        if badge["id"] == "criador_da_hatsu":
            creator.append(badge)
        elif badge["available"]:
            goals.append(badge)
        else:
            missing.append(badge)
    goals.sort(key=lambda b: (b["id"] != "primeiro_gole", -_progress(b["progress"])))
    total = "desbloqueadas" if profile["data_available"] else "confirmadas · dados parciais"
    if not page:
        count = sum(b["unlocked"] for b in profile["achievements"])
        view.add_item(discord.ui.TextDisplay(
            f"## Conquistas do Café\n**{count} de {len(BADGE_SPECS)} regulares {total}**"
        ))
        for title, group in (("Para desbloquear", goals), ("Suas insígnias", earned),
                             ("Sem dados agora", missing), ("Exclusiva", creator)):
            if group:
                view.add_item(discord.ui.Separator())
                view.add_item(discord.ui.TextDisplay(f"### {title}"))
                _badge_rows(view, group, featured, artwork)
    elif badges:
        # Avoid extra subheadings on a full page of ten illustrated sections.
        view.add_item(discord.ui.TextDisplay("## Conquistas regulares · continuação"))
        _badge_rows(view, goals + earned + missing + creator, featured, artwork)
    count = sum(b["unlocked"] for b in triumphs)
    for group, heading in (
        (triumphs, f"## Conquistas triunfantes\n**{count} de {len(triumphs)} {total}** · Fora da meta de Barista Mestre."),
        (special, "## Reconhecimentos especiais\nFora do total e da meta de Barista Mestre."),
        (legacy, "## Legado\nEdições especiais fora do total de conquistas."),
        (exclusive, "## Insígnia Exclusiva"),
    ):
        if not group:
            continue
        if view.children:
            view.add_item(discord.ui.Separator())
        view.add_item(discord.ui.TextDisplay(heading))
        _badge_rows(view, group, featured, artwork)
    return view


def _collection_files(profile, page=0):
    files = []
    for badge in chain.from_iterable(collection_pages(profile)[page]):
        aid = badge["id"]
        state, _ = badge_status(badge, profile.get("featured", []))
        files.append(discord.File(io.BytesIO(badge_png(badge.get("art", aid), state)), filename=f"{aid}.png"))
    return files


def _unlocked(profile):
    return {b["id"]: b["name"] for group in COLLECTION_GROUPS
            for b in profile.get(group, []) if b["unlocked"]}


class FeaturedSelect(discord.ui.Select):
    def to_component_dict(self):
        # discord.py 2.7.1 includes disabled=False even in modals. Discord only
        # accepts that field on message selects.
        payload = super().to_component_dict()
        payload.pop("disabled", None)
        return payload


class FeaturedModal(discord.ui.Modal, title="Destacar insígnias"):
    def __init__(self, panel):
        super().__init__(timeout=120)
        self.panel = panel
        self.names = _unlocked(panel.profile)
        self.beta_join = next((b["joined_at"] for b in panel.profile.get("special", []) if b["id"] == BETA), None)
        current = [aid for aid in panel.profile.get("featured", []) if aid in self.names]
        names = ", ".join(self.names[aid] for aid in current) or "Nenhuma insígnia"
        self.add_item(discord.ui.TextDisplay(
            f"**Em destaque ({len(current)}/3)**\n{names}\n\n"
            "Ao enviar, você salva a seleção para o próximo `/perfil`. "
            "Cartões já enviados ficam como estão."
        ))
        # Present the saved order first so submitting without changes preserves it.
        options = [discord.SelectOption(label=self.names[aid], value=aid, default=aid in current,
                                        description=OPTION_DESCRIPTIONS.get(aid))
                   for aid in dict.fromkeys([*current, *self.names])]
        self.select = FeaturedSelect(
            placeholder="Escolha suas insígnias", required=False,
            min_values=0, max_values=min(3, len(options)), options=options,
        )
        self.add_item(discord.ui.Label(
            text="Escolha até 3 insígnias", component=self.select,
            description="Para remover todos os destaques, desmarque tudo e envie.",
        ))

    async def interaction_check(self, it):
        return await self.panel.interaction_check(it)

    async def on_error(self, it, error):
        await self.panel.on_error(it, error, self.select)

    async def on_submit(self, it):
        selected = list(self.select.values)
        if (len(selected) > 3 or len(set(selected)) != len(selected)
                or not set(selected).issubset(self.names)):
            return await it.response.send_message(
                "Escolha até 3 insígnias desbloqueadas, sem repetir.", ephemeral=True,
                allowed_mentions=discord.AllowedMentions.none(),
            )
        # A modal opened from a public card must never edit that message.
        await it.response.defer(ephemeral=True, thinking=True)

        async def save():
            return await asyncio.to_thread(
                self.panel.cog.profiles.save_settings, self.panel.guild_id, self.panel.owner_id,
                {"featured": selected},
            )

        warning = ""
        if BETA in selected:
            async with self.panel.cog.beta.verified(self.panel.owner_id, member=it.user) as state:
                self.panel.refresh_beta()
                if not state.eligible or state.joined_at != self.beta_join:
                    reason = ("Verificação do beta indisponível." if state.stale else
                              "Sua participação no beta mudou.")
                    return await it.edit_original_response(
                        content=f"{reason} Nada foi salvo. Reabra **Destacar insígnias**.",
                        allowed_mentions=discord.AllowedMentions.none(),
                    )
                if state.stale:
                    warning = "\nVerificação do beta indisponível. Vale a última confirmação."
                self.names[BETA] = beta_badge(state)["name"]
                saved = await save()
        else:
            saved = await save()
        if saved:
            self.panel.profile["featured"] = selected
            names = ", ".join(self.names[aid] for aid in selected)
            message = f"**Destaques salvos ({len(selected)}/3)**\n{names}" if selected else "**Destaques removidos.**"
            message += "\nUse `/perfil` para ver o novo cartão."
        else:
            message = "Não consegui salvar os destaques. Abra **Destacar insígnias** para tentar de novo."
        await it.edit_original_response(content=message + warning, allowed_mentions=discord.AllowedMentions.none())


class ProfileView(discord.ui.View):
    def __init__(self, cog, owner_id: int, guild_id: int, profile: dict):
        super().__init__(timeout=180)
        self.cog, self.owner_id, self.guild_id, self.profile = cog, owner_id, guild_id, profile

    def refresh_beta(self):
        """Reflect a join or leave received while the private controls were open."""
        state = self.cog.beta.recent.get(self.owner_id)
        if state is None:
            return
        for index, badge in enumerate(self.profile.get("special", [])):
            if badge["id"] == BETA:
                if not state.eligible or state.joined_at != badge["joined_at"]:
                    self.profile["featured"] = [aid for aid in self.profile["featured"] if aid != BETA]
                self.profile["special"][index] = beta_badge(state)

    async def interaction_check(self, it: discord.Interaction) -> bool:
        if it.user.id == self.owner_id and it.guild_id == self.guild_id:
            return True
        await it.response.send_message("Use `/perfil` para abrir seu próprio cartão.", ephemeral=True)
        return False

    async def on_error(self, it, error, item):
        log.error("profile_component_failed request_id=%s error_type=%s", it.id, type(error).__name__)
        message = "Não consegui atualizar o perfil agora. Tente novamente mais tarde."
        try:
            if it.response.is_done():
                await it.followup.send(message, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
            else:
                await it.response.send_message(message, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException:
            log.warning("profile_component_delivery_failed request_id=%s", it.id)

    @discord.ui.button(label="Ver conquistas", style=discord.ButtonStyle.secondary)
    async def achievements(self, it: discord.Interaction, button: discord.ui.Button):
        await it.response.defer(ephemeral=True, thinking=True)
        self.refresh_beta()
        profile = self.profile.copy()
        for page in range(len(collection_pages(profile))):
            await self._send_collection(it, profile, page)

    @staticmethod
    async def _send_collection(it, profile, page):
        async def send(files):
            view = collection_view(profile, artwork=bool(files), page=page)
            mentions = discord.AllowedMentions.none()
            if page:
                await it.followup.send(view=view, files=files, ephemeral=True, allowed_mentions=mentions)
            else:
                await it.edit_original_response(view=view, attachments=files, allowed_mentions=mentions)

        try:
            await send(await asyncio.to_thread(_collection_files, profile, page))
        except (OSError, discord.HTTPException) as error:
            log.info("profile_collection_text_only request_id=%s error_type=%s", it.id, type(error).__name__)
            await send([])

    @discord.ui.button(label="Destacar insígnias", style=discord.ButtonStyle.secondary)
    async def feature(self, it: discord.Interaction, button: discord.ui.Button):
        self.refresh_beta()
        if not self.profile["data_available"]:
            return await it.response.send_message(
                "Não consegui consultar seus destaques. Abra `/perfil` novamente mais tarde.", ephemeral=True,
            )
        if not _unlocked(self.profile):
            return await it.response.send_message(
                "Você pode destacar até 3 insígnias. Ganhe **Primeiro Gole** com um ponto no chat "
                "ou tempo no ranking de voz. Depois, abra `/perfil` de novo.", ephemeral=True,
            )
        await it.response.send_modal(FeaturedModal(self))


async def execute(cog, it: discord.Interaction, *, tema=None, sobre=None, publico=False):
    if not it.guild or not is_allowed_guild(it.guild.id):
        return await it.response.send_message("Use `/perfil` em um servidor autorizado.", ephemeral=True)
    if not isinstance(it.user, discord.Member) or it.user.bot:
        return await it.response.send_message("O perfil está disponível para membros do servidor.", ephemeral=True)
    if sobre is not None and len(sobre) > 100:
        return await it.response.send_message("Escreva até 100 caracteres no campo sobre.", ephemeral=True)
    theme = getattr(tema, "value", tema)
    if theme is not None and theme not in THEMES:
        return await it.response.send_message("Escolha um dos temas disponíveis.", ephemeral=True)
    if cog.profile_render_slots.locked():
        return await it.response.send_message("Estou preparando outros cartões. Tente novamente em alguns segundos.", ephemeral=True)

    request_id = uuid4().hex[:12]
    started = time.monotonic()
    async with cog.profile_render_slots:
        await it.response.defer(ephemeral=not publico, thinking=True)
        try:
            facts = member_facts(it.user)
            facts["beta"] = await cog.beta.resolve(it.user.id, member=it.user)
            profile = await asyncio.to_thread(cog.profiles.read_profile, facts, request_id)
            if sobre is not None or theme is not None:
                # Normalize settings using the same rules as profile reads.
                from ..profile_rules import build_profile
                settings = {}
                if sobre is not None:
                    settings["bio"] = sobre
                if theme is not None:
                    settings["theme"] = theme
                normalized = build_profile(facts, profile_doc=settings, data_available=False)
                settings = {key: normalized[key] for key in settings}
                saved = await asyncio.to_thread(cog.profiles.save_settings, it.guild.id, it.user.id, settings)
                if not saved:
                    return await it.edit_original_response(
                        content="Não consegui salvar sua personalização agora. Tente novamente mais tarde.",
                        allowed_mentions=discord.AllowedMentions.none(),
                    )
                profile.update(settings)
            avatar = None
            try:
                # Request a still even for animated avatars. The card uses a 324 px crop.
                avatar = await asyncio.wait_for(
                    it.user.display_avatar.with_size(512).with_format("png").read(), timeout=8,
                )
                if len(avatar) > MAX_AVATAR_BYTES:
                    avatar = None
            except (discord.Forbidden, discord.NotFound, discord.HTTPException, asyncio.TimeoutError):
                log.info("profile_avatar_fallback request_id=%s", request_id)
            from ..profile_renderer import render_profile
            png = await asyncio.to_thread(render_profile, profile, avatar)
            content = None
            if not profile["data_available"]:
                content = "Alguns dados estão indisponíveis agora. Tente novamente mais tarde para atualizar suas estatísticas."
            elif not profile.get("persistence_available", True):
                content = "Cartão atualizado; não consegui salvar novos desbloqueios agora. Consulte novamente mais tarde."
            warning = None
            if facts["beta"].stale:
                warning = "Verificação do beta indisponível."
                if facts["beta"].present is not None:
                    warning += " Vale a última confirmação."
                if not publico:
                    content = f"{content}\n{warning}" if content else warning
            await it.edit_original_response(
                content=content, attachments=[discord.File(
                    io.BytesIO(png), filename="perfil-animes-cafe.png", description=profile_description(profile),
                )],
                view=ProfileView(cog, it.user.id, it.guild.id, profile),
                allowed_mentions=discord.AllowedMentions.none(),
            )
            if publico and warning:
                try:
                    await it.followup.send(warning, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
                except discord.HTTPException as error:
                    log.info("profile_beta_notice_failed request_id=%s error_type=%s", request_id, type(error).__name__)
            log.info("profile_rendered request_id=%s elapsed_ms=%s data_available=%s",
                     request_id, round((time.monotonic() - started) * 1000), profile["data_available"])
        except (discord.Forbidden, discord.NotFound, discord.HTTPException) as error:
            log.warning("profile_delivery_failed request_id=%s error_type=%s", request_id, type(error).__name__)
            try:
                await it.followup.send("Não consegui enviar o cartão. Verifique se posso anexar arquivos e tente novamente.",
                                       ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
            except (discord.Forbidden, discord.NotFound, discord.HTTPException):
                pass
        except Exception as error:
            log.error("profile_failed request_id=%s error_type=%s", request_id, type(error).__name__)
            await it.edit_original_response(content="Não consegui preparar seu perfil agora. Tente novamente mais tarde.",
                                            allowed_mentions=discord.AllowedMentions.none())
