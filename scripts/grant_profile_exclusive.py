"""Grant one catalogued exclusive pin to an existing Animes Café profile."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import sys

import certifi
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, PyMongoError
from pymongo.write_concern import WriteConcern

ROOT = Path(__file__).resolve().parents[1]
# Keep maintenance isolated from bot startup and unrelated index creation.
sys.path[:0] = [str(ROOT), str(ROOT / "cogs/engagement")]
from config import MAIN_GUILD_ID
from profile_exclusive import EXCLUSIVE_NAMES


def grant(profiles, member_id, badge):
    """Never replace an assignment or create a profile from a mistyped ID."""
    if type(member_id) is not int or not 0 < member_id < 2**64:
        raise ValueError("ID de membro inválido.")
    if badge not in EXCLUSIVE_NAMES or not (ROOT / "assets/profile/badges" / f"{badge}.png").is_file():
        raise ValueError("Insígnia ou arte indisponível.")
    gid, uid = str(MAIN_GUILD_ID), str(member_id)
    target = {"_id": f"{gid}:{uid}", "guild_id": gid, "user_id": uid}
    profiles.create_index(
        "exclusive_badge", name="unique_profile_exclusive", unique=True,
        partialFilterExpression={"exclusive_badge": {"$type": "string"}},
    )
    result = profiles.update_one(
        {**target, "exclusive_badge": {"$exists": False}},
        {"$set": {"exclusive_badge": badge}, "$min": {f"earned.{badge}": datetime.now(timezone.utc)}},
    )
    if not profiles.find_one({**target, "exclusive_badge": badge}, {"_id": 1}):
        raise ValueError("Perfil não encontrado ou já vinculado a outra insígnia exclusiva.")
    return result.modified_count == 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("badge", choices=EXCLUSIVE_NAMES)
    parser.add_argument("member_id", type=int)
    args = parser.parse_args()
    uri = os.getenv("MONGO_URI", "").strip()
    if not uri:
        parser.error("Configure MONGO_URI para registrar a concessão.")
    tls = {"tlsCAFile": certifi.where()} if uri.startswith("mongodb+srv://") else {}
    try:
        with MongoClient(uri, **tls, serverSelectionTimeoutMS=8000, socketTimeoutMS=15000) as client:
            profiles = client["DiscordBotDB"].get_collection(
                "member_profiles", write_concern=WriteConcern(w="majority", wtimeout=10000),
            )
            added = grant(profiles, args.member_id, args.badge)
    except DuplicateKeyError:
        parser.error("Esta insígnia já pertence a outro membro.")
    except (PyMongoError, OSError, ValueError):
        parser.error("Concessão não confirmada. Confira o banco, o perfil e a atribuição existente.")
    print("Insígnia concedida." if added else "Esta conta já possui a insígnia.")


if __name__ == "__main__":
    main()
