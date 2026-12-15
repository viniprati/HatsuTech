"""Render fictional profiles and a mobile approximation of the Discord collection offline."""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import os
from pathlib import Path
import sys

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if __name__ == "__main__":
    os.environ["MONGO_URI"] = ""  # Package initialization must not connect to a configured database.

from cogs.engagement.commands.perfil_command import THEMES, _collection_files, collection_view
from cogs.engagement.profile_renderer import _font, render_profile
from cogs.engagement.profile_rules import MAIN_GUILD_ID, build_profile


def sample_profile(theme="cafe", case="partial", featured=3, legacy=False):
    now = datetime(2026, 12, 15, tzinfo=timezone.utc)
    empty, full = case == "empty", case == "full"
    facts = dict(
        display_name="PRATI", username="devprati", user_id="42", guild_id=MAIN_GUILD_ID,
        server_name="Animes Café", joined_at=now if empty else datetime(2025, 9, 2, tzinfo=timezone.utc),
        role_ids=[] if empty else [1351596017631494195], owner_id=None if empty else 42,
        server_tag=full,
    )
    pins = ["criador_da_hatsu", "lenda_do_cafe", "cafeinado"]
    if legacy:
        pins = ["legado_do_cafe_2025", "legado_do_cafe_2026", "cafeinado"]
    month = "2026-01" if legacy else "2025-12"
    return build_profile(
        facts, now=now, data_available=case != "offline",
        legacy_years={2025} if legacy else set(),
        chat_doc={"count": 0 if empty else 63880},
        voice_doc={"time": 0 if empty else (1000 if full else 770.5)*3600},
        economy_doc={} if empty else {"eter": 862, "essencia": 85524},
        profile_doc={
            "theme": theme,
            "bio": "" if empty else "Código, café e boas conversas. Criando histórias no Animes Café.",
            "featured": pins[:featured],
            "active_days": [] if empty else [f"{month}-0{i}" for i in range(1, 8 if full else 6)],
        },
        guild_doc=None if empty else {"name": "Garotos de Programa", "members": [{"user_id": 42, "xp": 1234}]},
        event_docs=[{"last_event_scores": {"42": 12}}] if full else [],
    )


async def collection_preview(profile):
    """Use the actual serialized labels and attachments. Discord controls final typography and wrapping."""
    components, icons = [], {}
    for legacy in ([False, True] if profile.get("legacy") else [False]):
        if legacy:
            components.append({"type": 14})
        components.extend(collection_view(profile, artwork=True, legacy=legacy).to_components())
        for file in _collection_files(profile, legacy=legacy):
            icons[file.filename] = Image.open(file.fp).convert("RGBA")
    canvas = Image.new("RGB", (720, 4800), "#222327")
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "scripts/output/profile_preview.png")
    parser.add_argument("--theme", choices=THEMES, default="cafe")
    parser.add_argument("--case", choices=("empty", "partial", "full", "offline"), default="partial")
    parser.add_argument("--featured", type=int, choices=range(4), default=3)
    parser.add_argument("--legacy", action="store_true", help="Simulate 2025 membership and dated 2026 activity")
    parser.add_argument("--collection", type=Path, help="Additional local PNG simulating the Discord message")
    args = parser.parse_args()
    profile = sample_profile(args.theme, args.case, args.featured, args.legacy)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(render_profile(profile))
    print(args.output)
    if args.collection:
        args.collection.parent.mkdir(parents=True, exist_ok=True)
        asyncio.run(collection_preview(profile)).save(args.collection)
        print(args.collection)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
