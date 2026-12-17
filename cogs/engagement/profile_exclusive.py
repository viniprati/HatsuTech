"""Personal artwork is packaged with the bot. Ownership stays in member_profiles."""

EXCLUSIVE_NAMES = {"trololo": "Trololo"}


def exclusive_badges(profile, guild_id, user_id):
    """Only an explicit grant on the exact main-server profile can unlock a pin."""
    aid = profile.get("exclusive_badge")
    if (not isinstance(aid, str) or aid not in EXCLUSIVE_NAMES
            or profile.get("_id") != f"{guild_id}:{user_id}"
            or profile.get("guild_id") != guild_id or profile.get("user_id") != user_id):
        return []
    return [{
        "id": aid, "name": EXCLUSIVE_NAMES[aid], "unlocked": True,
        "description": "Criada para você em reconhecimento à sua extensa contribuição para a HatsuTech.",
    }]
