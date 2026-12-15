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


def sample_profile(theme="cafe", case="partial", featured=3):
    now = datetime(2026, 12, 15, tzinfo=timezone.utc)
    empty, full = case == "empty", case == "full"
    facts = dict(
        display_name="PRATI", username="devprati", user_id="42", guild_id=MAIN_GUILD_ID,
        server_name="Animes Café", joined_at=now if empty else datetime(2025, 9, 2, tzinfo=timezone.utc),
        role_ids=[] if empty else [1351596017631494195], owner_id=None if empty else 42,
        server_tag=full,
    )
    return build_profile(
        facts, now=now, data_available=case != "offline",
        chat_doc={"count": 0 if empty else 63880},
        voice_doc={"time": 0 if empty else (1000 if full else 770.5)*3600},
        economy_doc={} if empty else {"eter": 862, "essencia": 85524},
        profile_doc={
            "theme": theme,
            "bio": "" if empty else "Código, café e boas conversas. Criando histórias no Animes Café.",
            "featured": ["criador_da_hatsu", "lenda_do_cafe", "cafeinado"][:featured],
            "active_days": [] if empty else [f"2026-01-0{i}" for i in range(1, 8 if full else 6)],
        },
        guild_doc=None if empty else {"name": "Garotos de Programa", "members": [{"user_id": 42, "xp": 1234}]},
        event_docs=[{"last_event_scores": {"42": 12}}] if full else [],
    )


async def collection_preview(profile):
    """Use the actual serialized labels and attachments. Discord controls final typography and wrapping."""
    view = collection_view(profile, artwork=True)
    icons = {file.filename: Image.open(file.fp).convert("RGBA") for file in _collection_files(profile)}
    canvas = Image.new("RGB", (680, 4800), "#222327")
    draw = ImageDraw.Draw(canvas)
    y = 28
    for component in view.to_components():
        if component["type"] == 14:
            draw.line((28, y+6, 652, y+6), fill="#505158", width=2)
            y += 34
            continue
        width = 624
        if component["type"] == 9:
            name = component["accessory"]["media"]["url"].removeprefix("attachment://")
            icon = icons[name].resize((128, 128), Image.Resampling.LANCZOS)
            canvas.paste(icon, (524, y+6), icon)
            content = component["components"][0]["content"]
            width = 470
        else:
            content = component["content"]
        for line in content.splitlines():
            size = 40 if line.startswith("## ") else 34 if line.startswith("### ") else 28
            status = line.startswith("-# ")
            font = _font(25 if status else size, line.startswith(("#", "**")))
            row = ""
            for word in line.removeprefix("-# ").lstrip("# ").replace("**", "").split() + [""]:
                if not word or font.getlength(row + word) > width:
                    draw.text((28, y), row, font=font, fill="#BFC1C8" if status else "#F3F3F5")
                    y += font.size + 9
                    row = ""
                row += word + " "
        y += 28
    return canvas.crop((0, 0, canvas.width, y))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "scripts/output/profile_preview.png")
    parser.add_argument("--theme", choices=THEMES, default="cafe")
    parser.add_argument("--case", choices=("empty", "partial", "full", "offline"), default="partial")
    parser.add_argument("--featured", type=int, choices=range(4), default=3)
    parser.add_argument("--collection", type=Path, help="Additional local PNG simulating the Discord message")
    args = parser.parse_args()
    profile = sample_profile(args.theme, args.case, args.featured)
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
