"""Dated evidence for the two commemorative pins. No Discord or database imports."""
from __future__ import annotations

from datetime import date, datetime, timezone
import logging
import math
from pathlib import Path
from zoneinfo import ZoneInfo

log = logging.getLogger(__name__)
PRIVATE = Path(__file__).resolve().parents[2] / "private"
SAO_PAULO = ZoneInfo("America/Sao_Paulo")
START = datetime(2026, 1, 1, tzinfo=SAO_PAULO).astimezone(timezone.utc)
END = datetime(2027, 1, 1, tzinfo=SAO_PAULO).astimezone(timezone.utc)
LEGACY = {
    2025: ("legado_do_cafe_2025", "Legado do Café · 2025", "Usou a HatsuTech em 2025."),
    2026: ("legado_do_cafe_2026", "Legado do Café · 2026", "Atividade no Café em 2026."),
}


def listed_years(user_id: str) -> set[int]:
    """Check only this member, on the worker thread. Never log the file contents."""
    if not user_id.isascii() or not user_id.isdecimal() or len(user_id) > 20 or not 0 < int(user_id) < 2**64:
        return set()
    years = set()
    for year in LEGACY:
        try:
            with (PRIVATE / f"legado-{year}.txt").open(encoding="utf-8-sig") as entries:
                if any(line.strip() == user_id for line in entries):
                    years.add(year)
        except FileNotFoundError:
            pass  # An unconfigured installation has no manual grants.
        except (OSError, UnicodeError):
            log.warning("profile_legacy_list_unavailable year=%s", year)
    return years


def presence_days(doc, today: date):
    days = doc.get("active_days")
    for raw in [doc.get("activity_2026"), *(days[:7] if isinstance(days, list) else [])]:
        if not isinstance(raw, str):
            continue
        try:
            day = date.fromisoformat(raw)
        except ValueError:
            continue
        if day.year == 2026 and day <= today and day.isoformat() == raw:
            yield raw


def ranking_periods(doc, today: date):
    """Ranking keys come from utils.get_brt_keys, including Monday-based week 00."""
    cutoff = min(today, date(2026, 12, 31))
    if cutoff.year != 2026:
        return
    for period, fmt in (("daily", "%Y-%m-%d"), ("weekly", "%Y-%W"), ("monthly", "%Y-%m")):
        stats = doc.get(f"stats_{period}")
        if not isinstance(stats, dict):
            continue
        key, value = stats.get("key"), stats.get("value")
        if not isinstance(key, str) or not key.startswith("2026-") or key > cutoff.strftime(fmt):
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


def receipt_query(guild_id: str, now: datetime, user_id: str | None = None):
    return activity_receipts(guild_id, user_id, {"$gte": START, "$lt": END, "$lte": now})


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


def vip_days(doc, now: datetime):
    """The VIP monitor initializes both dates even for inactive owners."""
    for prefix in ("", "highlight_"):
        start = doc.get(prefix + "inactivity_observed_at")
        activity = doc.get(prefix + "last_activity_at")
        if not isinstance(start, datetime) or not isinstance(activity, datetime):
            continue
        # PyMongo returns naive UTC datetimes by default.
        start = start if start.tzinfo else start.replace(tzinfo=timezone.utc)
        activity = activity if activity.tzinfo else activity.replace(tzinfo=timezone.utc)
        if start < activity <= now and START <= activity < END:
            yield activity.astimezone(SAO_PAULO).date().isoformat()
