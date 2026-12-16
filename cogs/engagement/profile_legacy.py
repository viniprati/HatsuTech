"""Dated evidence for the annual commemorative pins. No Discord or database imports."""
from __future__ import annotations

from datetime import date, datetime, timezone
import logging
import math
from pathlib import Path
from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)
PRIVATE = Path(__file__).resolve().parents[2] / "private"
SAO_PAULO = ZoneInfo("America/Sao_Paulo")
LEGACY = {
    2025: ("legado_do_cafe_2025", "Legado do Café · 2025", "Usou a HatsuTech em 2025."),
    2026: ("legado_do_cafe_2026", "Legado do Café · 2026", "Atividade no Café em 2026."),
    2027: ("legado_do_cafe_2027", "Legado do Café · 2027", "Atividade no Café em 2027."),
}
ACTIVITY_YEARS = tuple(year for year in LEGACY if year >= 2026)
GUARDIAN = "guardiao_do_legado"
GUARDIAN_ART = (GUARDIAN, "guardiao_do_legado_2")


def year_bounds(year: int):
    """Inclusive local start and exclusive local end as MongoDB UTC timestamps."""
    return (datetime(year, 1, 1, tzinfo=SAO_PAULO).astimezone(timezone.utc),
            datetime(year + 1, 1, 1, tzinfo=SAO_PAULO).astimezone(timezone.utc))


def guardian_level(editions: int) -> dict:
    """The permanent award keeps one ID. Its presentation follows distinct editions."""
    level = editions - 1
    detail = f"{editions} edições · "
    if editions < len(LEGACY):
        detail += f"Falta 1 para o nível {level + 1}."
    else:
        detail += "Coleção completa."
    return {"name": f"Guardião do Legado · Nível {level}", "level": level,
            "description": "Cada nova edição do Legado do Café eleva seu nível.",
            "art": GUARDIAN_ART[level - 1], "detail": detail}


def listed_ids(year: int):
    """Stream the optional supplement. Leave read errors visible to bulk callers."""
    try:
        with (PRIVATE / f"legado-{year}.txt").open(encoding="utf-8-sig") as entries:
            for line in entries:
                yield line.strip()
    except FileNotFoundError:
        return


def listed_years(user_id: str) -> set[int]:
    """Check only this member, on the worker thread. Never log the file contents."""
    if not user_id.isascii() or not user_id.isdecimal() or len(user_id) > 20 or not 0 < int(user_id) < 2**64:
        return set()
    years = set()
    for year in LEGACY:
        try:
            if user_id in listed_ids(year):
                years.add(year)
        except (OSError, UnicodeError):
            log.warning("profile_legacy_list_unavailable year=%s", year)
    return years


def presence_days(doc, today: date, year: int):
    days = doc.get("active_days")
    for raw in [doc.get(f"activity_{year}"), *(days[:7] if isinstance(days, list) else [])]:
        if not isinstance(raw, str):
            continue
        try:
            day = date.fromisoformat(raw)
        except ValueError:
            continue
        if day.year == year and day <= today and day.isoformat() == raw:
            yield raw


def ranking_periods(doc, today: date, year: int):
    """Ranking keys come from utils.get_brt_keys, including Monday-based week 00."""
    cutoff = min(today, date(year, 12, 31))
    if cutoff.year != year:
        return
    for period, fmt in (("daily", "%Y-%m-%d"), ("weekly", "%Y-%W"), ("monthly", "%Y-%m")):
        stats = doc.get(f"stats_{period}")
        if not isinstance(stats, dict):
            continue
        key, value = stats.get("key"), stats.get("value")
        if not isinstance(key, str) or not key.startswith(f"{year}-") or key > cutoff.strftime(fmt):
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            continue
        if isinstance(value, float) and not math.isfinite(value):
            continue
        try:
            if period == "weekly":
                # %W is the calendar year's week number, not an ISO week-year.
                valid = len(key) == 7 and key[-2:].isascii() and key[-2:].isdecimal()
            else:
                valid = datetime.strptime(key, fmt).strftime(fmt) == key
        except ValueError:
            continue
        if valid:
            yield period, key


def receipt_query(guild_id: str, now: datetime, year: int, user_id: str | None = None):
    start, end = year_bounds(year)
    return activity_receipts(guild_id, user_id, {"$gte": start, "$lt": end, "$lte": now})


def activity_receipts(guild_id, user_id, dates):
    """Match the actual voice server inside the receipt, not just its shared economy key."""
    uid = user_id if user_id is not None else "([0-9]+)"
    owner = user_id if user_id is not None else r"\1"
    prefix = f"^{guild_id}:{uid}:"
    return {
        "$or": [
            {"_id": {"$regex": prefix + r"message:message:[0-9]+$"}},
            {"_id": {"$regex": prefix + rf"voice:voice:{guild_id}:{owner}:[0-9]+(?:\.[0-9]+)?$"}},
        ],
        "created_at": dates,
    }


VIP_DATES = {prefix + field: 1 for prefix in ("", "highlight_")
             for field in ("last_activity_at", "inactivity_observed_at")}


def vip_days(doc, now: datetime, year: int):
    """The VIP monitor initializes both dates even for inactive owners."""
    for prefix in ("", "highlight_"):
        start = doc.get(prefix + "inactivity_observed_at")
        activity = doc.get(prefix + "last_activity_at")
        if not isinstance(start, datetime) or not isinstance(activity, datetime):
            continue
        # PyMongo returns naive UTC datetimes by default.
        start = start if start.tzinfo else start.replace(tzinfo=timezone.utc)
        activity = activity if activity.tzinfo else activity.replace(tzinfo=timezone.utc)
        if start < activity <= now and activity.astimezone(SAO_PAULO).year == year:
            yield activity.astimezone(SAO_PAULO).date().isoformat()
