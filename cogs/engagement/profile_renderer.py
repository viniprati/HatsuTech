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

from .profile_exclusive import EXCLUSIVE_NAMES
from .profile_legacy import GUARDIAN, GUARDIAN_ART, LEGACY
from .profile_rules import ACHIEVEMENTS, TRIUMPHS
from .profile_special import SPECIAL_ART

log = logging.getLogger(__name__)
ASSETS = Path(__file__).resolve().parents[2] / "assets/profile"
BADGE_DIR = ASSETS / "badges"
FONT_DIR = ASSETS / "fonts"
BADGE_SPECS = {aid: (name, kind, description) for aid, name, description, _, kind in ACHIEVEMENTS}
TRIUMPH_SPECS = {aid: (name, kind, description) for aid, name, description, _, kind in TRIUMPHS}
LEGACY_NAMES = {aid: name for aid, name, _ in LEGACY.values()}
PIN_NAMES = {**{aid: spec[0] for aid, spec in (BADGE_SPECS | TRIUMPH_SPECS).items()}, **LEGACY_NAMES, **SPECIAL_ART}
PIN_NAMES.update(EXCLUSIVE_NAMES)
PIN_NAMES.update({art: f"Guardião do Legado · Nível {i}" for i, art in enumerate(GUARDIAN_ART, 1)})
PALETTE = {
    "cafe": dict(bg="#103331", panel="#204B46", rule="#47716B", muted="#BEE1D3", accent="#FFD18B"),
    "sakura": dict(bg="#402139", panel="#60344F", rule="#91617D", muted="#F1D0E1", accent="#FFB4CD"),
    "midnight": dict(bg="#101D3B", panel="#20345A", rule="#465E86", muted="#CCD9F5", accent="#9BD9FF"),
}
TEXT = "#FFF9EF"
STATS_HEIGHT = 298
HIGHLIGHTS_HEIGHT = 350
SIZE = (1000, 563 + STATS_HEIGHT + HIGHLIGHTS_HEIGHT)
BIO_SIZE = 39
BIO_LINE = 53
AVATAR_SIZE = (324, 324)
MAX_AVATAR_BYTES = 2_000_000
MAX_AVATAR_PIXELS = 4_000_000


@lru_cache(maxsize=96)
def _font(size: int, bold: bool = False):
    name = "Montserrat-SemiBold.otf" if bold else "Montserrat-Regular.otf"
    return ImageFont.truetype(str(FONT_DIR / name), size)


def _safe(value, limit=100):
    return "".join(c for c in str(value or "") if unicodedata.category(c) not in {"Cc", "Cf", "Cs"})[:limit].strip()


def _fit(text, size, width, bold=False, *, min_size=32):
    text = _safe(text, 200)
    font = _font(size, bold)
    # Keep long display names legible instead of shrinking a whole line to a few pixels.
    while size > min_size and font.getlength(text) > width:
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


def _wrap(text, width, size=BIO_SIZE):
    font = _font(size)
    remaining = bio = " ".join(_safe(text).split())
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
    # Balance the last two lines when a short closing phrase would be isolated.
    if len(lines) >= 2 and bio.endswith(" ".join(lines[-2:])):
        words = lines[-2].split() + lines[-1].split()
        best = abs(font.getlength(lines[-2]) - font.getlength(lines[-1]))
        for split in range(1, len(words)):
            left, right = " ".join(words[:split]), " ".join(words[split:])
            a, b = font.getlength(left), font.getlength(right)
            if max(a, b) <= width and abs(a - b) < best:
                lines[-2:] = [left, right]
                best = abs(a - b)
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


@lru_cache(maxsize=1)
def _brass_frame():
    """An outer enamel setting shared by the card and Discord thumbnails."""
    frame = Image.new("RGBA", (256, 256))
    draw = ImageDraw.Draw(frame)
    draw.ellipse((2, 2, 253, 253), fill="#A66332", outline="#FFE299", width=3)
    draw.ellipse((6, 6, 249, 249), fill="#F6BA5E")
    for start in (112, 292):
        draw.arc((6, 6, 249, 249), start, start+50, fill="#FFE498", width=11)
        draw.arc((6, 6, 249, 249), start+21, start+31, fill="#FFF9CB", width=11)
    draw.ellipse((16, 16, 239, 239), fill="#302537", outline="#75432F", width=4)
    draw.ellipse((22, 22, 233, 233), outline="#F9C973", width=2)
    return frame


@lru_cache(maxsize=3 * len(PIN_NAMES))
def _badge_image(aid, state):
    if aid not in PIN_NAMES:
        raise ValueError("unknown profile badge")
    with Image.open(BADGE_DIR / f"{aid}.png") as source:
        icon = source.convert("RGBA")
    if state == "locked":
        alpha = icon.getchannel("A")
        icon = ImageOps.colorize(ImageOps.grayscale(icon), "#253143", "#C9D3E1").convert("RGBA")
        icon.putalpha(alpha)
        pin = icon.resize((224, 224), Image.Resampling.LANCZOS)
        icon = Image.new("RGBA", (256, 256))
        icon.alpha_composite(pin)
        draw = ImageDraw.Draw(icon)
        draw.ellipse((152, 152, 252, 252), fill="#202838", outline="#B8C8DD", width=5)
        draw.rounded_rectangle((183, 171, 221, 219), 18, outline=TEXT, width=9)
        draw.rounded_rectangle((174, 195, 230, 233), 8, fill=TEXT)
        draw.ellipse((195, 204, 209, 218), fill="#202838")
        draw.line((202, 213, 202, 224), fill="#202838", width=6)
    elif state == "featured":
        # Wide bases and square corners need extra clearance inside a round rim.
        side = {
            "lenda_do_cafe": 170, "maratonista": 172, "primeiro_gole": 172,
            "presenca_marcante": 176, "criador_da_hatsu": 186, "campeao_de_eventos": 184,
            "triplice_coroa": 184, "casa_sempre_aberta": 162, **dict.fromkeys(GUARDIAN_ART, 172),
            "tesouro_da_guilda": 172, "barista_mestre": 172,
            **{key: 172 if key.startswith("beta_tester") else 180 for key in SPECIAL_ART},
        }.get(aid, 178 if aid in LEGACY_NAMES else 196)
        pin = icon.resize((side, side), Image.Resampling.LANCZOS)
        icon = _brass_frame().copy()
        icon.alpha_composite(pin, ((256-side)//2, (256-side)//2))
    return icon


def _png(image):
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


@lru_cache(maxsize=3 * len(PIN_NAMES))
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
    triumphs = {a["id"]: a["art"] if a.get("id") == GUARDIAN and a.get("art") in GUARDIAN_ART else a["id"]
                for a in profile.get("triumphs", []) if isinstance(a, dict)
                and a.get("id") in TRIUMPH_SPECS and a.get("unlocked")}
    legacy = {a["id"] for a in profile.get("legacy", []) if isinstance(a, dict)
              and a.get("id") in LEGACY_NAMES and a.get("unlocked")}
    special = {b["id"]: b["art"] for b in profile.get("special", [])
               if b.get("unlocked") and b.get("art") in SPECIAL_ART}
    exclusive = {b["id"] for b in profile.get("exclusive", [])
                 if b.get("unlocked") and b.get("id") in EXCLUSIVE_NAMES}
    variants = triumphs | special
    eligible = unlocked | legacy | exclusive | variants.keys()
    featured = list(dict.fromkeys(variants.get(aid, aid) for aid in profile.get("featured", []) if aid in eligible))[:3]
    return len(unlocked), featured


def profile_description(profile):
    """Plain attachment description, with the same visibility and fields as the card."""
    count, featured = _awards(profile)
    names = ", ".join(PIN_NAMES[aid] for aid in featured)
    if not names:
        names = "nenhuma insígnia" if profile.get("data_available", True) else "dados parciais"
    stats = ". ".join(f"{label} {value}" for label, value in _stats(profile))
    return _safe(
        f"{profile.get('display_name', 'Membro')} (@{profile.get('username', '')}). "
        f"{profile.get('server_name', 'Animes Café')} desde {profile.get('joined_label', '')}. "
        f"{profile.get('guild_name', '')}. {profile.get('vip_label', '')}. {profile.get('bio', '')} "
        f"{stats}. {count} de {len(BADGE_SPECS)} conquistas regulares confirmadas. Em destaque, {names}.", 1000,
    )


@lru_cache(maxsize=3)
def _circle_mask(diameter):
    size = diameter * 4
    mask = Image.new("L", (size, size))
    ImageDraw.Draw(mask).ellipse((0, 0, size-1, size-1), fill=255)
    return mask.resize((diameter, diameter), Image.Resampling.LANCZOS)


@lru_cache(maxsize=1)
def _affiliation_masks():
    """Small marks need smooth edges both in chat and at full resolution."""
    shield = Image.new("L", (176, 168))
    draw = ImageDraw.Draw(shield)
    draw.polygon([(20, 32), (88, 8), (156, 32), (148, 104), (88, 156), (28, 104)], fill=255)
    draw.line([(56, 64), (88, 96), (120, 64)], fill=0, width=16, joint="curve")
    crown = Image.new("L", shield.size)
    draw = ImageDraw.Draw(crown)
    draw.polygon([(8, 40), (52, 72), (88, 20), (124, 72), (168, 40), (152, 120), (24, 120)], fill=255)
    draw.line((28, 144, 148, 144), fill=255, width=16)
    return tuple(mark.resize((44, 42), Image.Resampling.LANCZOS) for mark in (shield, crown))


def _identity(image, draw, profile, avatar_bytes, colors, lines):
    bg, accent, muted = colors["bg"], colors["accent"], colors["muted"]
    # The ribbon ends before the hanging coffee sign on all three shopfronts.
    server, font = _fit(profile.get("server_name") or "Animes Café", 37, 522, True)
    end = round(font.getlength(server)) + 96
    draw.polygon([(0, 32), (end, 32), (end-21, 70), (end, 108), (0, 108)], fill=bg)
    draw.text((44, 69), server, font=font, fill=TEXT, anchor="lm")

    image.paste(bg, (32, 169, 392, 529), _circle_mask(360))
    image.paste(accent, (42, 179, 382, 519), _circle_mask(340))
    image.paste(_avatar(avatar_bytes, accent), (50, 187), _circle_mask(AVATAR_SIZE[0]))

    name, font = _fit(profile.get("display_name") or "Membro", 100, 535, True, min_size=52)
    draw.text((419, 317), name, fill=TEXT, font=font, anchor="lm")
    username = _safe(profile.get("username"), 64).lstrip("@")
    if username:
        _text(draw, (422, 393), "@" + username, 38, muted, 528)

    team = _safe(profile.get("guild_name")) or "Sem guilda"
    vip = profile.get("vip_label") or "Sem VIP"
    has_team = team not in {"Sem guilda", "Guilda indisponível"}
    vip_color = muted if vip == "Sem VIP" else accent
    shield, crown = _affiliation_masks()
    image.paste(accent if has_team else muted, (419, 435, 463, 477), shield)
    image.paste(vip_color, (419, 487, 463, 529), crown)
    _text(draw, (476, 454), team, 38, TEXT if has_team else muted, 478, True)
    _text(draw, (476, 508), vip, 36, vip_color, 478, True)

    for index, line in enumerate(lines):
        _text(draw, (52, 588 + BIO_LINE*index), line, BIO_SIZE, width=896)


def _statistics(draw, y, colors, profile):
    draw.rounded_rectangle((42, y, 958, y+STATS_HEIGHT), radius=32, fill=colors["panel"])
    draw.line((500, y+28, 500, y+STATS_HEIGHT-28), fill=colors["rule"], width=2)
    middle = y + STATS_HEIGHT // 2
    for start, end in ((84, 459), (541, 916)):
        draw.line((start, middle, end, middle), fill=colors["rule"], width=2)
    for index, (label, value) in enumerate(_stats(profile)):
        x, top = 271 + (index % 2)*458, y + (index // 2)*STATS_HEIGHT//2
        _text(draw, (x, top+44), label, 36, colors["muted"], 409, True, "mm")
        _text(draw, (x, top+103), value, 55, TEXT, 414, True, "mm")


def _highlights(image, draw, profile, colors):
    count, featured = _awards(profile)
    accent, muted = colors["accent"], colors["muted"]
    y = image.height - HIGHLIGHTS_HEIGHT
    title = "Conquistas" if profile.get("data_available", True) else "Confirmadas"
    _text(draw, (206, y+63), title, 36, muted, 327, True, "mm")
    _text(draw, (206, y+147), f"{count} de {len(BADGE_SPECS)}", 62, accent, 330, True, "mm")
    _text(draw, (206, y+211), "regulares", 34, muted, 330, anchor="mm")
    _text(draw, (684, y+63), "Em destaque", 36, muted, 460, True, "mm")
    if featured:
        for i, aid in enumerate(featured):
            pin = _badge_image(aid, "featured").resize((164, 164), Image.Resampling.LANCZOS)
            x = 684 + (2*i - len(featured) + 1)*92
            image.paste(pin, (x-82, y+93), pin)
    else:
        label = "Nenhuma insígnia" if profile.get("data_available", True) else "Dados parciais"
        _text(draw, (684, y+170), label, 40, muted, 510, True, "mm")

    joined = profile.get("joined_label")
    date = f"Membro desde {joined}" if joined and joined != "Data indisponível" else "Ingresso indisponível"
    _text(draw, (500, y+298), date, 34, muted, 574, anchor="mm")
    for start, end in ((52, 218), (782, 948)):
        draw.line((start, y+298, end, y+298), fill=colors["rule"], width=2)


def render_profile(profile: dict, avatar_bytes: bytes | None = None) -> bytes:
    """Render a card using only known assets and validated Discord avatar bytes."""
    theme = profile.get("theme")
    if theme not in PALETTE:
        theme = "cafe"
    colors = PALETTE[theme]
    lines = _wrap(profile.get("bio"), 896)
    bio_height = BIO_LINE * len(lines) + 32 if lines else 0
    image = Image.new("RGB", (SIZE[0], SIZE[1] + bio_height), colors["bg"])
    draw = ImageDraw.Draw(image)
    image.paste(_banner(theme))
    _identity(image, draw, profile, avatar_bytes, colors, lines)
    _statistics(draw, image.height - HIGHLIGHTS_HEIGHT - STATS_HEIGHT, colors, profile)
    _highlights(image, draw, profile, colors)
    return _png(image)
