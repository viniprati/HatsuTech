"""Read-only inventory of annual evidence. Print periods only, never IDs or message data."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import os
from pathlib import Path
import sys

import certifi
from pymongo import MongoClient
from pymongo.errors import PyMongoError

ROOT = Path(__file__).resolve().parents[1]
# Import the pure date helpers without starting the bot or its automatic index creation.
sys.path[:0] = [str(ROOT), str(ROOT / "cogs/engagement")]
from config import MAIN_GUILD_ID
from profile_legacy import ACTIVITY_YEARS, SAO_PAULO, VIP_DATES, presence_days, ranking_periods, receipt_query, vip_days


def periods(db, gid, now, year=2026):
    today = now.astimezone(SAO_PAULO).date()
    result = defaultdict(set)
    scope = {"$in": [gid, int(gid)]}
    projection = {"user_id": 1, "guild_id": 1, "active_days": 1, f"activity_{year}": 1}
    for doc in db.member_profiles.find({"_id": {"$regex": f"^{gid}:[0-9]+$"}}, projection):
        uid = doc["_id"].split(":")[1]
        if str(doc.get("guild_id", gid)) == gid and str(doc.get("user_id", uid)) == uid:
            result["Presença"].update(presence_days(doc, today, year))
    fields = {"stats_daily": 1, "stats_weekly": 1, "stats_monthly": 1, "user_id": 1}
    labels = {"daily": "dias", "weekly": "semanas (%W)", "monthly": "meses"}
    for collection, name in ((db.contador, "Chat"), (db.voice_data, "Voz")):
        query = {"guild_id": scope if name == "Voz" else {"$in": [gid, int(gid), None]}}
        for doc in collection.find(query, fields):
            uid = str(doc["_id"])
            if not uid.isdecimal() or str(doc.get("user_id", uid)) != uid:
                continue
            for kind, key in ranking_periods(doc, today, year):
                result[f"{name} · {labels[kind]}"].add(key)
    for doc in db.vip_roles.find({"guild_id": scope}, {**VIP_DATES, "user_id": 1}):
        uid = str(doc.get("user_id") or str(doc["_id"]).split(":")[-1])
        if uid.isdecimal() and doc["_id"] in (uid, f"{gid}:{uid}"):
            result["Atividade VIP"].update(vip_days(doc, now, year))
    for doc in db.guild_reward_receipts.find(receipt_query(gid, now, year), {"created_at": 1, "_id": 0}):
        result["Recibos"].add(doc["created_at"].astimezone(SAO_PAULO).date().isoformat())
    return {key: sorted(values) for key, values in result.items() if values}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, choices=ACTIVITY_YEARS, default=2026)
    year = parser.parse_args().year
    uri = os.getenv("MONGO_URI", "").strip()
    if not uri:
        print("Sem MONGO_URI. Não foi possível medir a cobertura real.", file=sys.stderr)
        return 1
    try:
        # Same standalone audit pattern as audit_vip_activity. The bot's database
        # module bootstraps indexes on import, which would violate read-only access.
        tls = {"tlsCAFile": certifi.where()} if uri.startswith("mongodb+srv://") else {}
        with MongoClient(uri, tz_aware=True, **tls, retryWrites=False,
                         serverSelectionTimeoutMS=8000, socketTimeoutMS=15000) as client:
            found = periods(client["DiscordBotDB"], str(MAIN_GUILD_ID), datetime.now(timezone.utc), year)
    except (PyMongoError, ValueError, OSError):
        print("Falha ao ler os registros. Cobertura desconhecida.", file=sys.stderr)
        return 1
    print(f"Legado {year} · America/Sao_Paulo · períodos com evidência, sem garantia de cobertura integral")
    for source, dates in sorted(found.items()):
        print(source, "·", ", ".join(dates))
    if not found:
        print("Nenhum período com evidência disponível.")
    else:
        days = {key for values in found.values() for key in values if len(key) == 10}
        by_month = [sum(day.startswith(f"{year}-{month:02d}-") for day in days) for month in range(1, 13)]
        print("Dias distintos com data exata, de janeiro a dezembro ·", " | ".join(map(str, by_month)))
        print("Zero indica ausência de datas exatas. As janelas semanais e mensais aparecem separadamente.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
