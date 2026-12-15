"""The monthly /rank and the final podium must use exactly the same ordering."""
import math

from database import get_db_failure_generation, is_db_online, msg_col, profile_finals_col


def monthly_leaders(guild, month):
    rows = msg_col.find({"stats_monthly.key": month}, {"stats_monthly.value": 1}).sort(
        [("stats_monthly.value", -1), ("_id", 1)]
    ).limit(50)
    leaders = []
    for row in rows:
        try:
            member = guild.get_member(int(row["_id"]))
            score = row["stats_monthly"]["value"]
            if member is None or member.bot or isinstance(score, bool) or not math.isfinite(score) or score <= 0:
                continue
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        leaders.append((member, score))
        if len(leaders) == 10:
            break
    return leaders


def close_previous_month(guild, current_month):
    """Freeze the last *complete* bucket before any write for current_month."""
    generation = get_db_failure_generation()

    def healthy():
        return is_db_online() and generation == get_db_failure_generation()

    # Only the newest bucket is intact. This also recovers after missed
    # calendar months without inferring a podium from inactive members.
    latest = msg_col.find_one({"stats_monthly.key": {"$lte": current_month,
                                                    "$regex": r"^[0-9]{4}-(0[1-9]|1[0-2])$"}},
                              {"stats_monthly.key": 1}, sort=[("stats_monthly.key", -1)])
    if not latest:
        return healthy()
    previous = latest["stats_monthly"]["key"]
    if previous == current_month:
        return healthy()
    key = f"{guild.id}:chat_month:{previous}"
    if profile_finals_col.find_one({"_id": key}, {"_id": 1}):
        return healthy()
    leaders = monthly_leaders(guild, previous)
    if not healthy():
        return False
    result = profile_finals_col.update_one(
        {"_id": key},
        {"$setOnInsert": {"guild_id": str(guild.id), "kind": "chat_month", "edition": previous,
                          "winners": [str(member.id) for member, _ in leaders[:3]]}},
        upsert=True,
    )
    return result.acknowledged
