"""Render fictional profiles and a mobile approximation of the Discord collection offline."""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if __name__ == "__main__":
    os.environ["MONGO_URI"] = ""  # Package initialization must not connect to a configured database.

from cogs.engagement.commands.perfil_command import THEMES, _collection_files, collection_pages, collection_view
from cogs.engagement.profile_exclusive import EXCLUSIVE_NAMES
from cogs.engagement.profile_renderer import BADGE_SPECS, TRIUMPH_SPECS, PALETTE, _badge_image, _font, render_profile
from cogs.engagement.profile_rules import MAIN_GUILD_ID, build_profile
from cogs.engagement.profile_beta import confirmed_stay
from cogs.engagement.profile_legacy import GUARDIAN_ART, LEGACY
from cogs.engagement.profile_special import BETA, BETA_LEVELS, IDEALIZADOR, LEVELS, BetaState, level_art


def sample_profile(theme="cafe", case="partial", featured=3, legacy=False, ideas=0, beta_days=None, legacy_2027=False,
                   exclusive=None):
    year = 2027 if legacy_2027 else 2026
    legacy = legacy or legacy_2027
    now = datetime(year, 12, 15, tzinfo=timezone.utc)
    beta = BetaState(False) if beta_days is None else confirmed_stay(now - timedelta(days=beta_days), now=now)
    empty, full = case == "empty", case == "full"
    facts = dict(
        display_name="PRATI", username="devprati", user_id="42", guild_id=MAIN_GUILD_ID,
        server_name="Animes Café", joined_at=now if empty else datetime(2025, 9, 2, tzinfo=timezone.utc),
        role_ids=[] if empty else [1351596017631494195], owner_id=None if empty else 42,
        server_tag=full, beta=beta if case != "offline" else None,
    )
    pins = ["criador_da_hatsu", "lenda_do_cafe", "cafeinado"]
    if legacy:
        pins = [LEGACY[year-1][0], "guardiao_do_legado", LEGACY[year][0]]
    pins = ([IDEALIZADOR] if ideas else []) + ([BETA] if beta and beta.eligible else []) + pins
    if exclusive:
        pins.insert(0, exclusive)
    month = f"{year}-01" if legacy else "2025-12"
    progress = case == "progress"
    finals, slots, days = [], [], []
    if full or progress:
        modes = ["config", "config", "config2"] if full else ["config"]
        editions = [(mode, str(i)) for i, mode in enumerate(modes)]
        if full:
            editions.extend(("chat_month", m) for m in ("2026-01", "2026-03", "2026-07"))
        finals = [dict(kind=kind, edition=edition, winners=["42"], guild_id=MAIN_GUILD_ID)
                  for kind, edition in editions]
        slots = [dict(_id=i, guild_id="demo", type="slot_purchase", actor_id="42",
                      amount=1500, from_personal=1500, from_reserve=0) for i in range(2 if full else 1)]
        days = [f"{year}-{m:02}-0{d}" for m in range(1 if full else 11, 13) for d in (1, 2)]
    return build_profile(
        facts, now=now, data_available=case != "offline", idea_count=ideas,
        legacy_years=set(range(2025, year)) if legacy else set(),
        chat_doc={"count": 0 if empty else 63880},
        voice_doc={"time": 0 if empty else (1000 if full else 770.5)*3600},
        economy_doc={} if empty else {"eter": 862, "essencia": 85524},
        profile_doc={
            "_id": f"{MAIN_GUILD_ID}:42", "guild_id": MAIN_GUILD_ID, "user_id": "42", "exclusive_badge": exclusive,
            "theme": theme,
            "bio": "" if empty else "Código, café e boas conversas. Criando histórias no Animes Café.",
            "featured": pins[:featured],
            "presence_days": days,
            "active_days": [] if empty else [f"{month}-0{i}" for i in range(1, 8 if full else 6)],
        },
        guild_doc=None if empty else {"_id": "demo", "name": "Garotos de Programa",
                                     "members": [{"user_id": 42, "xp": 10000 if full else 1234}]},
        finals=finals, slot_receipts=slots,
    )


async def collection_preview(profile, *, section=None):
    """Use the actual serialized labels and attachments. Discord controls final typography and wrapping."""
    components, icons = [], {}
    for page in range(len(collection_pages(profile))):
        if page:
            components.append({"type": 14})
        components.extend(collection_view(profile, artwork=True, page=page).to_components())
        for file in _collection_files(profile, page=page):
            icons[file.filename] = Image.open(file.fp).convert("RGBA")
    if section:
        heading = {"special": "## Reconhecimentos", "triumphs": "## Conquistas triunfantes",
                   "exclusive": "## Insígnia Exclusiva"}[section]
        start = next(i for i, c in enumerate(components) if c.get("content", "").startswith(heading))
        components = components[start:start + 1 + len(profile[section])]
    canvas = Image.new("RGB", (720, 6200), "#222327")
    draw = ImageDraw.Draw(canvas)
    y = 28
    for component in components:
        if component["type"] == 14:
            draw.line((28, y+6, 692, y+6), fill="#505158", width=2)
            y += 34
            continue
        right = 692
        if component["type"] == 9:
            name = component["accessory"]["media"]["url"].removeprefix("attachment://")
            icon = icons[name].resize((132, 132), Image.Resampling.LANCZOS)
            canvas.paste(icon, (560, y+6), icon)
            content = component["components"][0]["content"]
            right = 536
        else:
            content = component["content"]
        for line in content.splitlines():
            size = 40 if line.startswith("## ") else 34 if line.startswith("### ") else 28
            x = 28
            for index, run in enumerate(line.lstrip("# ").split("**")):
                font = _font(size, line.startswith("#") or index % 2 == 1)
                for word in run.split():
                    if x + font.getlength(word) > right:
                        x = 28
                        y += size + 9
                    draw.text((x, y), word, font=font, fill="#F3F3F5")
                    x += font.getlength(word + " ")
            y += size + 9
        y += 34
    return canvas.crop((0, 0, canvas.width, y))


def challenge_preview():
    pins = {aid: spec for aid, spec in BADGE_SPECS.items() if spec[1] in {"team_xp", "master"}}
    pins.update(TRIUMPH_SPECS)
    width = 250 * len(pins)
    canvas = Image.new("RGB", (width, 650), "#222327")
    draw = ImageDraw.Draw(canvas)
    for i, (theme, title) in enumerate(THEMES.items()):
        y = 332 + i * 106
        palette = PALETTE[theme]
        draw.rectangle((0, y, width, y+106), fill=palette["bg"])
        draw.text((30, y+53), title, font=_font(22, True), fill=palette["accent"], anchor="lm")
    for i, aid in enumerate(pins):
        x = 125 + i * 250
        draw.text((x, 225), pins[aid][0], font=_font(20, True), fill="#FFF9EF", anchor="mm")
        for state, size, cx, cy in [
            ("unlocked", 182, x, 110), ("locked", 52, x-35, 282), ("unlocked", 52, x+35, 282),
            *(("featured", 66, 250 + 225*i, 385 + 106*j) for j in range(len(THEMES))),
        ]:
            icon = _badge_image(aid, state).resize((size, size), Image.Resampling.LANCZOS)
            canvas.paste(icon, (cx-size//2, cy-size//2), icon)
    return canvas


def legacy_preview():
    canvas = Image.new("RGB", (1120, 580), "#222327")
    draw = ImageDraw.Draw(canvas)
    draw.text((315, 44), "Legado do Café", font=_font(32, True), fill="#FFF9EF", anchor="mm")
    draw.text((870, 44), "Guardião do Legado", font=_font(32, True), fill="#FFF9EF", anchor="mm")
    draw.line((625, 22, 625, 307), fill="#52545E", width=2)
    for j, (key, title) in enumerate(THEMES.items()):
        y = 325 + 85*j
        colors = PALETTE[key]
        draw.rectangle((0, y, canvas.width, y+85), fill=colors["bg"])
        draw.text((20, y+42), title, font=_font(19, True), anchor="lm", fill=colors["accent"])
    assets = [(spec[0], str(year)) for year, spec in LEGACY.items()]
    assets.extend((aid, f"Nível {level} · {level+1} edições") for level, aid in enumerate(GUARDIAN_ART, 1))
    for x, (aid, label) in zip((115, 315, 515, 750, 990), assets, strict=True):
        icon = _badge_image(aid, "unlocked").resize((176, 176), Image.Resampling.LANCZOS)
        canvas.paste(icon, (x-88, 80), icon)
        draw.text((x, 285), label, font=_font(21, True), fill="#FFF9EF", anchor="mm")
        for j in range(len(THEMES)):
            pin = _badge_image(aid, "featured").resize((60, 60), Image.Resampling.LANCZOS)
            canvas.paste(pin, (int(x*.86)+108, 337+85*j), pin)
    return canvas


def special_preview():
    canvas = Image.new("RGB", (1510, 610), "#222327")
    draw = ImageDraw.Draw(canvas)
    draw.text((480, 45), "Idealizador da Hatsu", font=_font(32, True), anchor="mm", fill="#FFF9EF")
    draw.text((1160, 45), "Beta Tester", font=_font(32, True), anchor="mm", fill="#FFF9EF")
    draw.line((820, 24, 820, 304), fill="#53545E", width=2)
    for i, (theme, title) in enumerate(THEMES.items()):
        y = 325 + i * 95
        colors = PALETTE[theme]
        draw.rectangle((0, y, 1510, y+95), fill=colors["bg"])
        draw.text((22, y+47), title, font=_font(20, True), fill=colors["accent"], anchor="lm")
    pins = [(level_art(IDEALIZADOR, level), level, f"{n} ideia" if n == 1 else f"{n} ideias") for n, level in LEVELS]
    pins.extend((level_art(BETA, level), level, f"{n} dias") for n, level in BETA_LEVELS)
    for i, (asset, title, label) in enumerate(pins):
        x = 225 + 170*i
        icon = _badge_image(asset, "unlocked").resize((148, 148), Image.Resampling.LANCZOS)
        canvas.paste(icon, (x-74, 82), icon)
        draw.text((x, 259), title, font=_font(25, True), anchor="mm", fill="#FFF9EF")
        draw.text((x, 291), label, font=_font(19), anchor="mm", fill="#D5D6DD")
        for j in range(len(THEMES)):
            pin = _badge_image(asset, "featured").resize((62, 62), Image.Resampling.LANCZOS)
            canvas.paste(pin, (x-31, 341+j*95), pin)
    return canvas


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "scripts/output/profile_preview.png")
    parser.add_argument("--theme", choices=THEMES, default="cafe")
    parser.add_argument("--case", choices=("empty", "partial", "full", "progress", "offline"), default="partial")
    parser.add_argument("--challenges", type=Path, help="Enamel pin artwork across all three themes")
    parser.add_argument("--special", type=Path, help="Both recognitions at all four levels on all themes")
    parser.add_argument("--exclusive", choices=EXCLUSIVE_NAMES, help="Simulate one personal badge")
    parser.add_argument("--recognitions", type=Path, help="Only the special recognition section of the collection")
    parser.add_argument("--triumphs", type=Path, help="Only the triumphant achievements section of the collection")
    parser.add_argument("--ideas", type=int, default=0, help="Fictional count of confirmed ideas")
    parser.add_argument("--beta", "--beta-days", type=int, nargs="?", const=42, help="Full days in the test server")
    parser.add_argument("--featured", type=int, choices=range(4), default=3)
    parser.add_argument("--legacy", action="store_true", help="Simulate 2025 membership and dated 2026 activity")
    parser.add_argument("--legacy-2027", action="store_true", help="Simulate all three editions in 2027")
    parser.add_argument("--legacy-art", type=Path, help="Compare the editions and both Guardian levels")
    parser.add_argument("--collection", type=Path, help="Additional local PNG simulating the Discord message")
    args = parser.parse_args()
    profile = sample_profile(args.theme, args.case, args.featured, args.legacy, args.ideas, args.beta, args.legacy_2027,
                             args.exclusive)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(render_profile(profile))
    print(args.output)
    if args.legacy_art:
        args.legacy_art.parent.mkdir(parents=True, exist_ok=True)
        legacy_preview().save(args.legacy_art)
    if args.special:
        args.special.parent.mkdir(parents=True, exist_ok=True)
        special_preview().save(args.special)
    for section, path in (("special", args.recognitions), ("triumphs", args.triumphs)):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            asyncio.run(collection_preview(profile, section=section)).save(path)
    if args.challenges:
        args.challenges.parent.mkdir(parents=True, exist_ok=True)
        challenge_preview().save(args.challenges)
    if args.collection:
        args.collection.parent.mkdir(parents=True, exist_ok=True)
        asyncio.run(collection_preview(profile)).save(args.collection)
        print(args.collection)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
