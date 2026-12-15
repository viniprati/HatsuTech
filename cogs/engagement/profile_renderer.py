"""Offline Pillow renderer for the Animes Café membership card and collection pins."""
from __future__ import annotations

from functools import lru_cache
import io
import logging
import math
from pathlib import Path
import unicodedata
import warnings

from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

from .profile_rules import ACHIEVEMENTS

log = logging.getLogger(__name__)
ASSETS = Path(__file__).resolve().parents[2] / "assets/profile"
BADGE_DIR = ASSETS / "badges"
FONT_DIR = ASSETS / "fonts"
BADGE_SPECS = {aid: (name, kind, description) for aid, name, description, _, kind in ACHIEVEMENTS}
PALETTE = {
    "cafe": dict(bg="#133634", paper="#FFF0D6", ink="#193936", muted="#C8DECF", accent="#FFCF83", tint="#37665B"),
    "sakura": dict(bg="#46273F", paper="#FFEAF1", ink="#48253A", muted="#EACFDC", accent="#FFB5C9", tint="#904468"),
    "midnight": dict(bg="#111E42", paper="#E6EEFF", ink="#172750", muted="#C4D2F0", accent="#99D9FF", tint="#455C99"),
}
TEXT = "#FFF9EF"
STATS_HEIGHT = 260
HIGHLIGHTS_HEIGHT = 246
SIZE = (1000, 574 + STATS_HEIGHT + HIGHLIGHTS_HEIGHT)
BIO_LINE = 43
AVATAR_SIZE = (260, 260)
MAX_AVATAR_BYTES = 2_000_000
MAX_AVATAR_PIXELS = 4_000_000


@lru_cache(maxsize=96)
def _font(size: int, bold: bool = False):
    name = "Montserrat-SemiBold.otf" if bold else "Montserrat-Regular.otf"
    return ImageFont.truetype(str(FONT_DIR / name), size)


def _safe(value, limit=100):
    return "".join(c for c in str(value or "") if unicodedata.category(c) not in {"Cc", "Cf", "Cs"})[:limit].strip()


def _fit(text, size, width, bold=False):
    text = _safe(text, 200)
    font = _font(size, bold)
    # Keep long display names legible instead of shrinking a whole line to a few pixels.
    minimum = min(size, 32)
    while size > minimum and font.getlength(text) > width:
        size -= 1
        font = _font(size, bold)
    if font.getlength(text) > width:
        while text and font.getlength(text + "…") > width:
            text = text[:-1]
        text = text.rstrip() + "…"
    return text, font


def _text(draw, xy, text, size, fill=TEXT, width=900, bold=False, anchor="lm"):
    text, font = _fit(text, size, width, bold)
    draw.text(xy, text, fill=fill, font=font, anchor=anchor)


def _wrap(text, width, size=34):
    font = _font(size)
    remaining = " ".join(_safe(text).split())
    lines = []
    while remaining:
        end = len(remaining)
        while end > 1 and font.getlength(remaining[:end]) > width:
            end -= 1
        if end < len(remaining):
            space = remaining.rfind(" ", 0, end + 1)
            if space > 0:
                end = space
        lines.append(remaining[:end].rstrip())
        remaining = remaining[end:].lstrip()
    return lines


def _number(value, suffix="", decimals=0):
    if value is None or isinstance(value, bool):
        return "Indisponível"
    try:
        value = float(value)
        if not math.isfinite(value) or value < 0:
            return "Indisponível"
        result = f"{value:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")
        return result + suffix
    except (ValueError, TypeError, OverflowError):
        return "Indisponível"


def _progress(value):
    try:
        value = float(value)
        return min(1, max(0, value)) if math.isfinite(value) else 0
    except (ValueError, TypeError, OverflowError):
        return 0


def format_hours(hours):
    """Never round a partial hour up to an unearned ranking milestone."""
    if hours is None or not math.isfinite(hours) or hours < 0:
        return "Indisponível"
    if 0 < hours < 0.1:
        return "menos de 0,1"
    return _number(math.floor(hours * 10) / 10, decimals=1).removesuffix(",0")


@lru_cache(maxsize=30)
def _badge_image(aid, state):
    if aid not in BADGE_SPECS:
        raise ValueError("unknown profile badge")
    with Image.open(BADGE_DIR / f"{aid}.png") as source:
        icon = source.convert("RGBA")
    if state == "locked":
        alpha = icon.getchannel("A")
        icon = ImageOps.colorize(ImageOps.grayscale(icon), "#243040", "#B6C2CE").convert("RGBA")
        icon.putalpha(alpha)
        draw = ImageDraw.Draw(icon)
        draw.rounded_rectangle((175, 152, 225, 221), 24, outline="#192332", width=23)
        draw.rounded_rectangle((175, 152, 225, 221), 24, outline=TEXT, width=11)
        draw.rounded_rectangle((155, 182, 245, 250), 14, fill=TEXT, outline="#192332", width=9)
        draw.ellipse((191, 205, 209, 223), fill="#192332")
        draw.line((200, 211, 200, 230), fill="#192332", width=9)
    elif state == "featured":
        draw = ImageDraw.Draw(icon)
        points = [(201 + math.sin(i * math.pi / 5) * (51 if i % 2 == 0 else 26),
                   201 - math.cos(i * math.pi / 5) * (51 if i % 2 == 0 else 26)) for i in range(10)]
        draw.polygon(points, fill="#FFD450")
        draw.line(points + [points[0]], fill="#352536", width=10, joint="curve")
    return icon


def _png(image):
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


@lru_cache(maxsize=30)
def badge_png(aid, state):
    return _png(_badge_image(aid, state).resize((144, 144), Image.Resampling.LANCZOS))


@lru_cache(maxsize=3)
def _banner(theme):
    with Image.open(ASSETS / "themes" / f"{theme}.jpg") as source:
        return ImageOps.fit(source.convert("RGB"), (SIZE[0], 250), method=Image.Resampling.LANCZOS)


@lru_cache(maxsize=1)
def _guest():
    with Image.open(ASSETS / "guest.jpg") as source:
        return source.convert("RGB").resize(AVATAR_SIZE, Image.Resampling.LANCZOS)


def _avatar(data, accent):
    if data and len(data) <= MAX_AVATAR_BYTES:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(data)) as source:
                    if source.width * source.height > MAX_AVATAR_PIXELS:
                        raise ValueError("avatar_dimensions")
                    fitted = ImageOps.fit(source.convert("RGBA"), AVATAR_SIZE, method=Image.Resampling.LANCZOS)
                    avatar = Image.new("RGB", AVATAR_SIZE, accent)
                    avatar.paste(fitted, mask=fitted.getchannel("A"))
                    return avatar
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            log.debug("profile_avatar_fallback source=image_validation")
    return _guest()


def _stats(profile):
    voice = profile.get("voice_seconds")
    try:
        hours = float(voice) / 3600 if voice is not None and not isinstance(voice, bool) else None
    except (ValueError, TypeError, OverflowError):
        hours = None
    voice_label = format_hours(hours)
    if voice_label != "Indisponível":
        voice_label += " h"
    return (("Pontos de chat", _number(profile.get("chat_points"))),
            ("Ranking de voz", voice_label),
            ("Éter", _number(profile.get("eter"))), ("Essência", _number(profile.get("essencia"))))


def _awards(profile):
    unlocked = {a["id"] for a in profile.get("achievements", []) if isinstance(a, dict)
                and a.get("id") in BADGE_SPECS and a.get("unlocked")}
    featured = list(dict.fromkeys(aid for aid in profile.get("featured", []) if aid in unlocked))[:3]
    return len(unlocked), featured


def profile_description(profile):
    """Plain attachment description, with the same visibility and fields as the card."""
    count, featured = _awards(profile)
    names = ", ".join(BADGE_SPECS[aid][0] for aid in featured) or "nenhum"
    stats = ". ".join(f"{label} {value}" for label, value in _stats(profile))
    return _safe(
        f"{profile.get('display_name', 'Membro')} (@{profile.get('username', '')}). "
        f"{profile.get('server_name', 'Animes Café')} desde {profile.get('joined_label', '')}. "
        f"{profile.get('guild_name', '')}. {profile.get('vip_label', '')}. {profile.get('bio', '')} "
        f"{stats}. {count} de {len(BADGE_SPECS)} conquistas confirmadas. Em destaque, {names}.", 1000,
    )


def _identity(image, draw, profile, avatar_bytes, colors, lines):
    bg, accent, muted = colors["bg"], colors["accent"], colors["muted"]
    # Ribbon on the illustrated shopfront. Keep the coffee sign on the right unobstructed.
    server, font = _fit(profile.get("server_name") or "Animes Café", 39, 522, True)
    end = round(font.getlength(server)) + 104
    draw.polygon([(0, 34), (end, 34), (end-23, 76), (end, 118), (0, 118)], fill=bg)
    draw.text((46, 75), server, font=font, fill=TEXT, anchor="lm")
    avatar = _avatar(avatar_bytes, accent)
    mask = Image.new("L", (1040, 1040))
    ImageDraw.Draw(mask).ellipse((0, 0, 1039, 1039), fill=255)
    draw.ellipse((40, 145, 328, 433), fill=bg)
    draw.ellipse((49, 154, 319, 424), fill=accent)
    image.paste(avatar, (54, 159), mask.resize(AVATAR_SIZE, Image.Resampling.LANCZOS))

    _text(draw, (360, 312), profile.get("display_name") or "Membro", 78, width=590, bold=True)
    username = _safe(profile.get("username"), 64).lstrip("@")
    if username:
        _text(draw, (362, 380), "@" + username, 36, muted, 580)
    team = _safe(profile.get("guild_name")) or "Sem guilda"
    draw.polygon([(363, 424), (381, 419), (399, 424), (397, 443),
                  (381, 456), (365, 443)], fill=accent)
    draw.line([(373, 433), (381, 441), (389, 433)], fill=bg, width=4)
    _text(draw, (411, 436), team, 40, accent, 538, True)

    joined = profile.get("joined_label")
    date = f"Membro desde {joined}" if joined and joined != "Data indisponível" else "Ingresso indisponível"
    _text(draw, (54, 513), date, 34, muted, 570)
    _text(draw, (946, 513), profile.get("vip_label") or "Sem VIP", 34, accent, 312, True, "rm")
    for index, line in enumerate(lines):
        _text(draw, (54, 574 + BIO_LINE*index), line, 34, width=892)


def _statistics(draw, y, colors, profile):
    draw.rectangle((0, y, SIZE[0]-1, y+STATS_HEIGHT-1), fill=colors["paper"])
    draw.line((500, y+35, 500, y+225), fill=colors["tint"], width=2)
    for index, (label, value) in enumerate(_stats(profile)):
        x, top = 250 + (index % 2)*500, y + (index // 2)*120
        _text(draw, (x, top+46), label, 34, colors["tint"], 424, True, "mm")
        _text(draw, (x, top+99), value, 52, colors["ink"], 436, True, "mm")


def _highlights(image, draw, profile, colors):
    count, featured = _awards(profile)
    accent, muted = colors["accent"], colors["muted"]
    y = image.height - HIGHLIGHTS_HEIGHT
    title = "Conquistas" if profile.get("data_available", True) else "Confirmadas"
    _text(draw, (217, y+57), title, 36, muted, 350, True, "mm")
    _text(draw, (217, y+149), f"{count} de {len(BADGE_SPECS)}", 62, accent, 355, True, "mm")
    draw.line((432, y+47, 432, y+200), width=2, fill=colors["tint"])
    if featured:
        _text(draw, (715, y+57), "Em destaque", 36, muted, 440, True, "mm")
        for i, aid in enumerate(featured):
            icon = _badge_image(aid, "featured").resize((140, 140), Image.Resampling.LANCZOS)
            image.paste(icon, (645 + (2*i - len(featured) + 1)*82, y+85), icon)
    else:
        label = "Sem destaques" if count else "Nenhuma insígnia"
        if not profile.get("data_available", True):
            label = "Dados parciais"
        _text(draw, (715, y+123), label, 36, muted, 480, True, "mm")


def render_profile(profile: dict, avatar_bytes: bytes | None = None) -> bytes:
    """Render a card using only known assets and validated Discord avatar bytes."""
    theme = profile.get("theme")
    if theme not in PALETTE:
        theme = "cafe"
    colors = PALETTE[theme]
    lines = _wrap(profile.get("bio"), 892)
    image = Image.new("RGB", (SIZE[0], SIZE[1] + BIO_LINE*len(lines)), colors["bg"])
    draw = ImageDraw.Draw(image)
    image.paste(_banner(theme))
    _identity(image, draw, profile, avatar_bytes, colors, lines)
    _statistics(draw, image.height - HIGHLIGHTS_HEIGHT - STATS_HEIGHT, colors, profile)
    _highlights(image, draw, profile, colors)
    return _png(image)
