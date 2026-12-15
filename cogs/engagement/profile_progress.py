"""Evidence for multi-period profile goals. No writes or Discord dependencies."""
from collections import defaultdict, deque
from datetime import date, datetime, timezone

from .profile_finals import EVENT_MODES, last_final


BARISTA_IDS = frozenset({
    "lenda_do_cafe", "cafeinado", "voz_do_cafe", "maratonista", "primeiro_gole",
    "presenca_marcante", "alma_da_guilda", "campeao_de_eventos", "apoiador_do_cafe",
    "triplice_coroa", "coroa_do_cafe", "casa_sempre_aberta", "tesouro_da_guilda",
})


def victories(events, finals, uid, gid, today):
    """Merge the two live archive slots with permanent results by edition."""
    wins, months = set(), set()
    latest = [last_final(doc, gid) for doc in events or ()]
    champion = False if any(latest) else None
    if any(uid in doc["winners"] for doc in latest if doc):
        champion = True
    for result in [*latest, *finals]:
        if not isinstance(result, dict) or result.get("guild_id") != gid:
            continue
        if not isinstance(result.get("winners"), list) or uid not in result["winners"]:
            continue
        kind, edition = result.get("kind"), result.get("edition")
        if not isinstance(edition, str) or not edition:
            continue
        if kind in EVENT_MODES:
            wins.add((kind, edition))
        elif kind == "chat_month":
            try:
                month = date.fromisoformat(edition + "-01")
            except ValueError:
                continue
            if month.strftime("%Y-%m") == edition and month < today.replace(day=1):
                months.add(edition)
    return (True if wins else champion), len(wins), len({mode for mode, _ in wins}), len(months)


def attendance(profile, today):
    """A pending current month keeps the preceding run alive. Retain any completed run."""
    days = defaultdict(set)
    for entries in (profile.get("active_days"), profile.get("presence_days"),
                    profile.get("presence_import"), [profile.get("activity_2026")]):
        if not isinstance(entries, list):
            continue
        for value in entries:
            if not isinstance(value, str):
                continue
            try:
                day = date.fromisoformat(value)
            except ValueError:
                continue
            if day <= today and value == day.isoformat():
                days[day.year * 12 + day.month].add(day.day)
    current = today.year * 12 + today.month
    run = best = last = 0
    for month in sorted(days):
        if len(days[month]) >= 2:
            run = run + 1 if last + 1 == month else 1
            last, best = month, max(best, run)
    if last < current - 1:
        run = 0
    return 12 if best >= 12 else run, min(2, len(days[current]))


def _integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _funding_order(row):
    sequence = row.get("sequence")
    if _integer(sequence) and sequence > 0:
        return (1, sequence, str(row["_id"]))
    when = row.get("created_at")
    if isinstance(when, datetime):
        return (0, (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp(), str(row["_id"]))
    return (0, 0, str(row["_id"]))


def funded_expansions(rows, uid):
    """Replay one team's committed receipts. Donations are spent oldest first."""
    reserve = deque()
    seen = set()
    purchases = 0
    for row in sorted(rows, key=_funding_order):
        if row["_id"] in seen:
            continue
        seen.add(row["_id"])
        amount = row.get("amount")
        if not _integer(amount) or amount <= 0:
            continue
        own = str(row.get("actor_id")) == uid
        if row.get("type") == "slot_donation":
            reserve.append((own, amount))
            continue
        if row.get("type") != "slot_purchase":
            continue
        cost, personal = row.get("from_reserve"), row.get("from_personal")
        if (not _integer(cost) or not _integer(personal) or min(cost, personal) < 0
                or cost + personal != amount):
            reserve.clear()
            continue
        contributed = False
        while cost and reserve:
            donor, balance = reserve.popleft()
            used = min(cost, balance)
            contributed |= donor
            cost -= used
            if balance > used:
                reserve.appendleft((donor, balance - used))
        # An incomplete reserve ledger cannot attribute the donated portion.
        if (own and personal > 0) or (contributed and cost == 0):
            purchases += 1
    return purchases


def treasure(team, live_xp, contributions, receipts, uid, gid):
    xp, history = {}, defaultdict(list)
    for record in contributions:
        if record.get("server_id") != gid or record.get("user_id") != uid:
            continue
        key, value = record.get("team_id"), record.get("xp")
        if key is not None and _integer(value) and value >= 0:
            xp[key] = max(xp.get(key, 0), value)
    if team and team.get("_id") is not None and live_xp is not None:
        xp[team["_id"]] = xp.get(team["_id"], 0) + int(live_xp)
    for row in receipts:
        if (row.get("_id") is not None and row.get("guild_id") in xp
                and str(row.get("server_id", gid)) == gid):
            history[row["guild_id"]].append(row)
    # Show both figures from the same team, prioritizing a completed goal.
    def score(pair):
        ratios = min(1, pair[0] / 10000), min(1, pair[1] / 2)
        return min(ratios), sum(ratios), pair[0], pair[1]
    return max(((amount, funded_expansions(history[key], uid)) for key, amount in xp.items()),
               key=score, default=(0, 0))
