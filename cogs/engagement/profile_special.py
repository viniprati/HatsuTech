"""Special recognitions are separate from regular goals and commemorative editions."""
from dataclasses import dataclass

IDEALIZADOR = "idealizador_da_hatsu"
BETA = "beta_tester"
LEVELS = ((1, "Bronze"), (3, "Prata"), (5, "Ouro"), (10, "Diamante"))
BETA_LEVELS = ((7, "Bronze"), (30, "Prata"), (90, "Ouro"), (180, "Diamante"))


@dataclass(frozen=True)
class BetaState:
    """Days are a snapshot. Do not promote anyone during a Discord outage."""
    present: bool | None
    joined_at: str | None = None
    days: int | None = None
    stale: bool = False

    @property
    def eligible(self):
        return self.present is True and self.days is not None and self.days >= BETA_LEVELS[0][0]


def level_art(badge_id, level):
    # Only the asset changes. Settings and attachment names use the base ID.
    return badge_id if level in (None, "Bronze") else f"{badge_id}_{level.lower()}"


SPECIAL_ART = {
    level_art(badge_id, level): f"{name} · {level}"
    for badge_id, name, levels in ((IDEALIZADOR, "Idealizador da Hatsu", LEVELS), (BETA, "Beta Tester", BETA_LEVELS))
    for _, level in levels
}


def _progress(count, levels, unit):
    level = next((name for target, name in reversed(levels) if count >= target), None)
    for target, name in levels:
        if count < target:
            left = target - count
            gap = f"Falta 1 {unit}" if left == 1 else f"Faltam {left} {unit}s"
            return level, f"{gap} para {name}."
    return level, "Nível máximo."


def idea_badge(count):
    known = type(count) is int and count >= 0
    level, progress = _progress(count, LEVELS, "ideia") if known else (None, "")
    art = level_art(IDEALIZADOR, level)
    description = "Tenha uma ideia aprovada pela equipe e implementada no bot."
    if known and count:
        description = "1 ideia aprovada e implementada." if count == 1 else f"{count} ideias aprovadas e implementadas."
    return {
        "id": IDEALIZADOR, "art": art, "level": level, "current": count if known else None,
        "name": SPECIAL_ART[art] if level else "Idealizador da Hatsu",
        "description": description,
        "detail": progress, "available": known, "unlocked": bool(level),
    }


def beta_badge(state: BetaState | None):
    state = state or BetaState(None, stale=True)
    days = state.days if state.present else None
    level, detail = None, ""
    description = "Permaneça 7 dias no servidor de testes da HatsuTech."
    if days is not None:
        level, detail = _progress(days, BETA_LEVELS, "dia")
        description = "1 dia completo no beta." if days == 1 else f"{days} dias completos no beta."
    if state.stale or state.present is None:
        warning = "Verificação indisponível."
        if state.present is not None:
            warning += " Vale a última confirmação."
        detail = f"{detail}\n{warning}".strip()
    art = level_art(BETA, level)
    return {
        "id": BETA, "art": art, "level": level, "current": days, "joined_at": state.joined_at,
        "name": SPECIAL_ART[art] if level else "Beta Tester",
        "description": description, "detail": detail,
        "available": state.present is not None, "unlocked": state.eligible,
    }
