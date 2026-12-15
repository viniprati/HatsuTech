"""Stable identities and positive co-winners shared by event close and profile reads."""
import math

EVENT_MODES = ("config", "config2")


def winners(scores):
    valid = {}
    if isinstance(scores, dict):
        for raw_id, raw_score in scores.items():
            try:
                uid, score = int(raw_id), float(raw_score)
            except (ValueError, TypeError, OverflowError):
                continue
            if (0 < uid < 2**64 and not isinstance(raw_score, bool)
                    and math.isfinite(score) and score > 0):
                valid[str(uid)] = score
    best = max(valid.values(), default=0)
    return [uid for uid, value in valid.items() if value == best]


def last_final(doc, gid):
    """Never use the active edition's ID or scores to identify the prior final."""
    if not isinstance(doc, dict):
        return None
    scope = doc.get("last_event_guild_id", doc.get("guild_id"))
    if scope is not None and str(scope) != gid:
        return None
    ids = winners(doc.get("last_event_scores"))
    if not ids:
        return None
    return {"guild_id": gid, "kind": doc.get("_id"), "edition": str(doc.get("last_event_id") or "legacy"),
            "winners": ids}
