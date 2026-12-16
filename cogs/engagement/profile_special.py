"""Special recognitions are separate from regular goals and commemorative editions."""

IDEALIZADOR = "idealizador_da_hatsu"
BETA = "beta_tester"
LEVELS = ((1, "Bronze"), (3, "Prata"), (5, "Ouro"), (10, "Diamante"))


def idea_art(level):
    # Only the asset changes. Settings and attachment names always use IDEALIZADOR.
    return IDEALIZADOR if level == "Bronze" else f"{IDEALIZADOR}_{level.lower()}"


SPECIAL_ART = {idea_art(level): f"Idealizador da Hatsu · {level}" for _, level in LEVELS}
SPECIAL_ART[BETA] = "Beta Tester"


def idea_badge(count):
    known = type(count) is int and count >= 0
    total = count if known else 0
    level = next((name for target, name in reversed(LEVELS) if total >= target), None)
    art = idea_art(level or "Bronze")
    progress = ""
    description = "Tenha uma ideia aprovada pela equipe e implementada no bot."
    if total:
        description = "1 ideia aprovada e implementada." if total == 1 else f"{total} ideias aprovadas e implementadas."
    if known:
        following = next(((n - total, name) for n, name in LEVELS if n > total), None)
        if following:
            left, name = following
            gap = "Falta 1 ideia" if left == 1 else f"Faltam {left} ideias"
            progress = f"{gap} para {name}."
        else:
            progress = "Nível máximo."
    return {
        "id": IDEALIZADOR, "art": art, "level": level, "current": count if known else None,
        "name": SPECIAL_ART[art] if level else "Idealizador da Hatsu",
        "description": description,
        "detail": progress, "available": known, "unlocked": bool(level),
    }


def beta_badge(member, stale=False):
    return {
        "id": BETA, "art": BETA, "name": SPECIAL_ART[BETA],
        "description": "Faça parte do servidor de testes da HatsuTech.",
        "detail": "Consulta indisponível. Vale a última confirmação." if stale and type(member) is bool else "",
        "available": type(member) is bool, "unlocked": member is True,
    }
