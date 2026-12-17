"""Pure profile and achievement rules.

This module deliberately has no Discord or database imports.  Callers collect
the facts they are allowed to expose and pass them here; missing facts remain
unknown instead of being converted into zeroes or fabricated achievements.
"""
from __future__ import annotations

import math
import re
from datetime import date, datetime, timezone
from typing import Any

from .profile_exclusive import exclusive_badges
from .profile_legacy import ACTIVITY_YEARS, GUARDIAN, LEGACY, SAO_PAULO, guardian_level, presence_days, ranking_periods
from .profile_progress import BARISTA_IDS, attendance, treasure, victories
from .profile_special import IDEALIZADOR, beta_badge, idea_badge

MAIN_GUILD_ID = "609159041499004982"
SUPPORTER_ROLE_ID = 1512225314502086746
VIP_ROLE_LABELS = {
    999723165225857074: "VIP Berserk",
    1121511055059861524: "VIP Mugetsu",
    1351596017631494195: "VIP Monarch",
}

ACHIEVEMENTS = (
    ("lenda_do_cafe", "Lenda do Café", "Complete 365 dias desde a sua entrada no servidor.", 365.0, "days"),
    ("cafeinado", "Cafeinado", "Acumule 10.000 pontos no ranking de chat.", 10_000.0, "chat"),
    ("voz_do_cafe", "Voz do Café", "Alcance 100 h no ranking de voz, incluindo bônus.", 100.0, "voice_hours"),
    ("criador_da_hatsu", "Criador da Hatsu", "Reservada ao criador. Não conta para Barista Mestre.", 1.0, "owner"),
    ("maratonista", "Maratonista", "Alcance 1.000 h no ranking de voz, incluindo bônus.", 1_000.0, "voice_hours"),
    ("primeiro_gole", "Primeiro Gole", "Registre um ponto no chat ou tempo no ranking de voz.", 1.0, "participation"),
    ("presenca_marcante", "Presença Marcante", "Participe por 7 dias distintos no lobby ou em voz.", 7.0, "active_days"),
    ("alma_da_guilda", "Alma da Guilda", "Contribua com 1.000 XP pessoais na guilda atual.", 1_000.0, "guild_xp"),
    ("campeao_de_eventos", "Campeão de Eventos", "Termine um evento em 1º com pontos. Empates valem.", 1.0, "event_win"),
    ("apoiador_do_cafe", "Apoiador do Café", "Mantenha a tag visível, um boost ou o cargo Apoiador.", 1.0, "supporter"),
    ("tesouro_da_guilda", "Tesouro da Guilda", "Some 10.000 XP e ajude a pagar 2 expansões de vagas na mesma guilda.", 10_000, "team_xp"),
    ("barista_mestre", "Barista Mestre",
     f"Reúna as {len(BARISTA_IDS)} insígnias de participação.", len(BARISTA_IDS), "master"),
)
ACHIEVEMENT_IDS = tuple(item[0] for item in ACHIEVEMENTS)

TRIUMPHS = (
    ("triplice_coroa", "Tríplice Coroa", "Vença 3 edições de eventos em pelo menos 2 modalidades.", 3, "wins"),
    ("coroa_do_cafe", "Coroa do Café", "Termine 3 meses no Top 3 do ranking de chat.", 3, "podiums"),
    ("casa_sempre_aberta", "Casa Sempre Aberta", "Participe em 2 dias distintos a cada mês durante 12 meses seguidos.", 12, "months"),
    (GUARDIAN, "Guardião do Legado", "Reúna duas edições diferentes do Legado do Café.", 2, "legacy_editions"),
)
TRIUMPH_IDS = tuple(item[0] for item in TRIUMPHS)

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _finite(value: Any, default: float | None = None) -> float | None:
    if isinstance(value, bool):
        return default
    try:
        number = float(value)
        return number if math.isfinite(number) and number >= 0 else default
    except (TypeError, ValueError, OverflowError):
        return default


def _text(value: Any, fallback: str = "") -> str:
    if value is None:
        value = fallback
    value = _CONTROL.sub("", str(value)).strip()
    return value or fallback


def _safe_datetime(value: Any) -> datetime | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _doc_belongs(doc: Any, data_guild_id: str, *, allow_legacy: bool = True) -> bool:
    if not isinstance(doc, dict):
        return False
    explicit = doc.get("guild_id")
    return (explicit is None and allow_legacy) or str(explicit) == str(data_guild_id)


def _user_matches(doc: Any, user_id: str) -> bool:
    if not isinstance(doc, dict):
        return False
    if "user_id" in doc and str(doc["user_id"]) != user_id:
        return False
    return "_id" not in doc or str(doc["_id"]).split(":")[-1] == user_id


def _earned(profile_doc: Any, achievement_id: str) -> bool:
    if not isinstance(profile_doc, dict) or not isinstance(profile_doc.get("earned"), dict):
        return False
    value = profile_doc["earned"].get(achievement_id)
    if isinstance(value, datetime):
        return True
    if isinstance(value, str):
        try:
            datetime.fromisoformat(value.replace("Z", "+00:00"))
            return True
        except ValueError:
            return False
    return False


def has_legacy_activity(profile, chat, voice, guild_id, user_id, today, year):
    """Apply the same ownership checks before granting or skipping fallback reads."""
    if (_doc_belongs(profile, guild_id) and _user_matches(profile, user_id)
            and any(presence_days(profile, today, year))):
        return True
    # Only the chat counter is tied to one specific Café channel. Unscoped
    # voice rankings can mix calls from the main and test servers.
    for doc, unscoped in ((chat, True), (voice, False)):
        if (_doc_belongs(doc, guild_id, allow_legacy=unscoped) and _user_matches(doc, user_id)
                and any(ranking_periods(doc, today, year))):
            return True
    return False


def _member_xp(guild_doc: Any, user_id: str) -> float | None:
    if not isinstance(guild_doc, dict):
        return None
    members = guild_doc.get("members")
    if not isinstance(members, list):
        return None
    for member in members:
        if not isinstance(member, dict) or str(member.get("user_id")) != str(user_id):
            continue
        return _finite(member.get("xp"))
    return None


def build_profile(
    facts: dict,
    *,
    chat_doc: dict | None = None,
    voice_doc: dict | None = None,
    economy_doc: dict | None = None,
    guild_doc: dict | None = None,
    profile_doc: dict | None = None,
    event_docs=(),
    finals=(),
    contributions=(),
    slot_receipts=(),
    idea_count: int | None = None,
    legacy_years=(),
    data_available: bool = True,
    now: datetime | None = None,
) -> dict:
    """Build a safe renderer payload from already-authorized facts."""
    now_utc = _safe_datetime(now) or datetime.now(timezone.utc)
    today = now_utc.astimezone(SAO_PAULO).date()
    user_id = str(facts.get("user_id", ""))
    main_guild_id = str(facts.get("main_guild_id") or MAIN_GUILD_ID)
    data_guild_id = str(facts.get("data_guild_id") or facts.get("guild_id") or "")
    real_guild_id = str(facts.get("guild_id", data_guild_id))
    is_main = data_guild_id == main_guild_id
    db_ok = bool(data_available)
    if not isinstance(profile_doc, dict) or not _doc_belongs(profile_doc, real_guild_id) or not _user_matches(profile_doc, user_id):
        profile_doc = {}

    # Chat/voice counters are legacy global records. They are trusted only for
    # the canonical main guild, never for an arbitrary test/foreign guild.
    chat_valid = db_ok and is_main and _doc_belongs(chat_doc, data_guild_id) and _user_matches(chat_doc, user_id)
    voice_valid = db_ok and is_main and _doc_belongs(voice_doc, data_guild_id) and _user_matches(voice_doc, user_id)
    economy_valid = db_ok and _doc_belongs(economy_doc, data_guild_id, allow_legacy=is_main) and _user_matches(economy_doc, user_id)
    guild_valid = (db_ok and is_main and _doc_belongs(guild_doc, data_guild_id)
                   and str(guild_doc.get("server_id", data_guild_id)) == data_guild_id)
    chat = _finite(chat_doc.get("count", 0)) if chat_valid else None
    voice_seconds = _finite(voice_doc.get("time", 0)) if voice_valid else None
    voice_hours = voice_seconds / 3600 if voice_seconds is not None else None
    eter = _finite(economy_doc.get("eter", 0)) if economy_valid else None
    essencia = _finite(economy_doc.get("essencia", 0)) if economy_valid else None

    joined = _safe_datetime(facts.get("joined_at"))
    days = max(0.0, (now_utc - joined).total_seconds() / 86400) if joined else None
    role_ids = {int(x) for x in (facts.get("role_ids") or ()) if str(x).isdigit()}
    active_days = profile_doc.get("active_days", []) if db_ok else None
    valid_days = set()
    if isinstance(active_days, list):
        for value in active_days[:7]:
            if not isinstance(value, str):
                continue
            try:
                parsed = date.fromisoformat(value)
                if parsed <= today:
                    valid_days.add(parsed.isoformat())
            except ValueError:
                continue
    active_count = len(valid_days) if isinstance(active_days, list) else None
    guild_xp = _member_xp(guild_doc, user_id) if guild_valid else None
    participation = bool((chat or 0) > 0 or (voice_seconds or 0) > 0) if (chat is not None or voice_seconds is not None) else None
    supporter = bool(facts.get("server_tag")) or bool(_safe_datetime(facts.get("premium_since"))) or SUPPORTER_ROLE_ID in role_ids
    event_win = None
    wins = modes = podiums = months = month_days = team_xp = expansions = None
    if db_ok:
        months, month_days = attendance(profile_doc, today)
        if is_main:
            event_win, wins, modes, podiums = victories(event_docs, finals, user_id, main_guild_id, today)
            team_xp, expansions = treasure(guild_doc if guild_valid else None, guild_xp,
                                            contributions, slot_receipts, user_id, main_guild_id)

    # Count confirmed editions once, including those granted by this very read.
    newly_unlocked = []
    legacy = []
    main_profile = is_main and real_guild_id == main_guild_id
    if main_profile:
        years = set(legacy_years)
        for year, (aid, name, description) in LEGACY.items():
            if year > today.year:
                continue
            if not _earned(profile_doc, aid):
                if not db_ok:
                    continue
                if year not in years and (year not in ACTIVITY_YEARS or not has_legacy_activity(
                        profile_doc, chat_doc, voice_doc, main_guild_id, user_id, today, year)):
                    continue
                newly_unlocked.append(aid)
            legacy.append({"id": aid, "name": name, "description": description, "unlocked": True})

    values = {
        "days": days, "chat": chat, "voice_hours": voice_hours,
        "owner": 1.0 if is_main and facts.get("owner_id") is not None and str(facts.get("owner_id")) == user_id else 0.0,
        "participation": 1.0 if participation else (0.0 if participation is False else None),
        "active_days": float(active_count) if active_count is not None else None,
        "guild_xp": guild_xp, "event_win": 1.0 if event_win else (0.0 if event_win is False else None),
        "supporter": 1.0 if supporter else 0.0,
        "wins": wins, "podiums": podiums, "months": months, "team_xp": team_xp,
        "legacy_editions": len(legacy) if db_ok else None,
    }
    secondary = {"wins": modes, "months": month_days, "team_xp": expansions}
    achievements = []
    triumphs = []
    for aid, name, description, target, kind in (*ACHIEVEMENTS, *TRIUMPHS):
        if kind == "legacy_editions" and not main_profile:
            continue
        if kind == "master":
            # Last regular badge, including unlocks first observed during this read.
            earned = {a["id"] for a in achievements if a["unlocked"]}
            values[kind] = len(earned & BARISTA_IDS) if db_ok and is_main else None
        current = values[kind]
        available = current is not None
        ratio = min(1.0, current / target) if available else 0.0
        if available and kind in ("wins", "team_xp"):
            ratio = min(ratio, secondary[kind] / 2)
        unlocked_now = ratio >= 1
        # Supporter is a live entitlement; a stale earned record must not retain it.
        unlocked = unlocked_now if aid == "apoiador_do_cafe" else unlocked_now or _earned(profile_doc, aid)
        progress = 1.0 if unlocked else ratio
        if db_ok and unlocked_now and not _earned(profile_doc, aid):
            newly_unlocked.append(aid)
        group = triumphs if aid in TRIUMPH_IDS else achievements
        badge = {"id": aid, "name": name, "description": description, "progress": progress,
                 "unlocked": unlocked, "current": current if current is not None else 0.0,
                 "target": target, "available": available, "secondary": secondary.get(kind)}
        if aid == GUARDIAN and unlocked and len(legacy) >= target:
            badge.update(guardian_level(len(legacy)))
        group.append(badge)

    special = []
    if is_main:
        ideas = idea_badge(idea_count if db_ok else None)
        special = [ideas, beta_badge(facts.get("beta"))]
        if ideas["unlocked"] and not _earned(profile_doc, IDEALIZADOR):
            newly_unlocked.append(IDEALIZADOR)

    exclusive = exclusive_badges(profile_doc, main_guild_id, user_id) if main_profile and db_ok else []
    configured_featured = profile_doc.get("featured")
    unlocked_ids = {a["id"] for a in (*achievements, *triumphs, *legacy, *special, *exclusive) if a["unlocked"]}
    if isinstance(configured_featured, list):
        featured = list(dict.fromkeys(str(aid) for aid in configured_featured if str(aid) in unlocked_ids))[:3]
    else:
        featured = [a["id"] for a in achievements if a["unlocked"]][:3]
    theme = _text(profile_doc.get("theme") if isinstance(profile_doc, dict) else None, "cafe").lower()
    if theme not in {"cafe", "sakura", "midnight"}:
        theme = "cafe"
    bio = _text(profile_doc.get("bio") if isinstance(profile_doc, dict) else None)[:100]
    vip_label = next((label for role, label in reversed(VIP_ROLE_LABELS.items()) if role in role_ids), "Sem VIP") if is_main else "Sem VIP"
    guild_name = _text(guild_doc.get("name") if guild_valid and guild_xp is not None else None,
                       "Sem guilda" if db_ok else "Guilda indisponível")
    joined_label = joined.strftime("%d/%m/%Y") if joined else "Data indisponível"
    return {
        "display_name": _text(facts.get("display_name"), "Membro")[:64], "username": _text(facts.get("username"))[:64],
        "server_name": _text(facts.get("server_name"), "Servidor")[:64], "joined_label": joined_label,
        "vip_label": vip_label, "guild_name": guild_name[:64],
        "chat_points": int(chat) if chat is not None else None, "voice_seconds": voice_seconds,
        "eter": int(eter) if eter is not None else None, "essencia": int(essencia) if essencia is not None else None,
        "bio": bio, "theme": theme, "featured": featured, "achievements": achievements,
        "triumphs": triumphs, "legacy": legacy,
        "special": special, "exclusive": exclusive,
        "data_available": bool(data_available), "newly_unlocked": newly_unlocked,
    }
