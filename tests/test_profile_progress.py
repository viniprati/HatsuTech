"""Permanent profile challenges, historical evidence and compound progress."""
import asyncio
import os
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

os.environ["MONGO_URI"] = ""

from cogs.engagement.commands.perfil_command import badge_status
from cogs.engagement.profile_progress import BARISTA_IDS, funded_expansions
from cogs.engagement.profile_rules import ACHIEVEMENT_IDS, MAIN_GUILD_ID, TRIUMPH_IDS, build_profile
from cogs.ranks import cog as ranks, monthly_chat
from cogs.ranks.event_final import close_event

NOW = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
FACTS = {"user_id": "42", "guild_id": MAIN_GUILD_ID}


def final(kind, edition, uid="42"):
    return {"guild_id": MAIN_GUILD_ID, "kind": kind, "edition": edition, "winners": [uid]}


def badge(aid, now=NOW, **kwargs):
    profile = build_profile(FACTS, now=now, **kwargs)
    return next(b for b in profile["achievements"] + profile["triumphs"] if b["id"] == aid)


def receipt(seq, amount, reserve=None, team="A", actor="42"):
    row = {"_id": f"{team}:{seq}", "sequence": seq, "amount": amount, "guild_id": team,
           "actor_id": actor, "type": "slot_donation"}
    if reserve is not None:
        row.update(type="slot_purchase", from_reserve=reserve, from_personal=amount-reserve)
    return row


class ChallengeTests(unittest.TestCase):
    def test_only_positive_finals_deduplicate_and_require_two_modes(self):
        current = {"_id": "config", "active": True, "edition_id": "open", "current_scores": {"42": 100}}
        past = dict(current, last_event_id="1", last_event_scores={"42": 2, "11": 2})
        events = [current, past, past, {"_id": "config2", "last_event_scores": {"42": 0}},
                  {"_id": "config2", "last_event_guild_id": "other", "last_event_scores": {"42": 80}}]
        results = [final("config", "1"), final("config", "1"), final("config", "2"), final("config2", "2", "99")]
        b = badge("triplice_coroa", event_docs=events, finals=results)
        self.assertEqual((b["current"], b["secondary"]), (2, 1))
        results.append(final("config", "3"))
        b = badge("triplice_coroa", event_docs=events, finals=results)
        self.assertFalse(b["unlocked"])
        status = badge_status(b, [])[1]
        self.assertIn("3 de 3 vitórias", status)
        self.assertIn("1 de 2 modalidades", status)
        # One surviving legacy archive, later copied to permanent storage.
        events.append({"_id": "config2", "last_event_scores": {"42": 10, "23": 10}})
        results.append(final("config2", "legacy"))
        b = badge("triplice_coroa", event_docs=events, finals=results)
        self.assertEqual((b["current"], b["secondary"]), (4, 2))
        self.assertTrue(b["unlocked"])

    def test_interrupted_archive_prevents_overwrite(self):
        col = MagicMock()
        col.find_one.return_value = {"_id": "config", "active": True, "last_event_scores": {"42": 2}}
        with patch("cogs.ranks.event_final.profile_finals_col") as archive:
            archive.update_one.return_value.acknowledged = False
            self.assertIsNone(close_event(col, {"_id": "config", "active": True}, MAIN_GUILD_ID))
        col.find_one_and_update.assert_not_called()

    def test_only_distinct_closed_months_and_no_inference_from_live_rank(self):
        results = [final("chat_month", m) for m in ("2026-01", "2026-01", "2026-05", "2026-12", "invalid")]
        chat = {"stats_monthly": {"key": "2026-12", "value": 99999}}
        b = badge("coroa_do_cafe", chat_doc=chat, finals=results)
        self.assertEqual(b["current"], 2)
        self.assertFalse(b["unlocked"])
        local_midnight = datetime(2027, 1, 1, 3, tzinfo=timezone.utc)
        self.assertFalse(badge("coroa_do_cafe", local_midnight-timedelta(seconds=1), finals=results)["unlocked"])
        self.assertTrue(badge("coroa_do_cafe", local_midnight, finals=results)["unlocked"])

    def test_streak_repeated_days_missing_month_one_day_and_immediate_completion(self):
        days = [f"2026-{m:02d}-0{d}" for m in range(1, 12) for d in (1, 2)]
        stored = {"presence_days": days, "active_days": ["2026-12-01"] * 7, "activity_2026": "2026-12-01"}
        b = badge("casa_sempre_aberta", profile_doc=stored)
        self.assertEqual((b["current"], b["secondary"]), (11, 1))
        self.assertIn("1 de 2 dias neste mês", badge_status(b, [])[1])
        self.assertFalse(b["unlocked"])
        next_year = datetime(2027, 1, 1, 3, tzinfo=timezone.utc)
        self.assertEqual(badge("casa_sempre_aberta", next_year, profile_doc=stored)["current"], 0)
        days.append("2026-12-02")
        for instant in (NOW, next_year+timedelta(days=75)):
            self.assertTrue(badge("casa_sempre_aberta", instant, profile_doc=stored)["unlocked"])
        for missing in ("2026-06-02", "2026-06-01"):
            days.remove(missing)
            b = badge("casa_sempre_aberta", profile_doc=stored)
            self.assertEqual(b["current"], 6)
            self.assertFalse(b["unlocked"])

    def test_funding_consumes_only_completed_purchases_and_counts_each_once(self):
        rows = [receipt(1, 800), receipt(2, 1200)]
        self.assertEqual(funded_expansions(rows, "42"), 0)
        rows.append(receipt(3, 2000, 2000, actor="7"))
        self.assertEqual(funded_expansions(list(reversed(rows))*2, "42"), 1)
        self.assertEqual(funded_expansions(rows, "7"), 0)
        rows.extend([receipt(4, 2500, actor="7"), receipt(5, 500), receipt(6, 2500, 2500, actor="7")])
        self.assertEqual(funded_expansions(rows, "42"), 1)
        rows.append(receipt(7, 3000, 500, actor="7"))
        self.assertEqual(funded_expansions(rows, "42"), 2)
        self.assertEqual(funded_expansions(rows, "7"), 2)

    def test_historic_funding_uses_timestamps_and_carries_reserve(self):
        rows = [receipt(1, 3000), receipt(2, 2000, 2000, actor="7"), receipt(3, 2500, 1000, actor="7")]
        for row in rows:
            row["created_at"] = NOW + timedelta(minutes=row.pop("sequence"))
        self.assertEqual(funded_expansions(rows[::-1], "42"), 2)
        self.assertEqual(funded_expansions(rows[::-1], "7"), 1)
        self.assertEqual(funded_expansions([receipt(1, 1), receipt(2, 2000, 2000)], "42"), 0)

    def test_treasure_never_combines_teams_or_double_counts_archived_xp(self):
        team = {"_id": "A", "members": [{"user_id": 42, "xp": 6000}]}
        old = {"team_id": "B", "xp": 5000, "server_id": MAIN_GUILD_ID, "user_id": "42"}
        rows = [receipt(1, 2000, 0, "B"), receipt(2, 2500, 0, "B"), receipt(1, 2000, 0)]
        contributions = [old, old, dict(old, team_id="A", xp=4000)]
        b = badge("tesouro_da_guilda", guild_doc=team, contributions=contributions, slot_receipts=rows)
        self.assertEqual((b["current"], b["secondary"]), (10000, 1))
        self.assertFalse(b["unlocked"])
        rows.append(receipt(2, 2500, 0))
        self.assertTrue(badge("tesouro_da_guilda", guild_doc=team, contributions=contributions,
                              slot_receipts=rows)["unlocked"])

    def test_master_is_awarded_with_last_goal_and_survives_a_reset(self):
        self.assertEqual(BARISTA_IDS, set(ACHIEVEMENT_IDS) - {"barista_mestre", "criador_da_hatsu"})
        self.assertEqual(len(BARISTA_IDS), 10)
        self.assertTrue(BARISTA_IDS.isdisjoint(TRIUMPH_IDS))
        stored = {"earned": dict.fromkeys(BARISTA_IDS - {"cafeinado"}, NOW)}
        facts = dict(FACTS, server_tag=True, owner_id=999)
        partial = build_profile(dict(facts, owner_id=42), now=NOW, profile_doc=stored, legacy_years={2025, 2026})
        self.assertFalse(partial["achievements"][-1]["unlocked"])
        self.assertEqual(partial["achievements"][-1]["current"], 9)
        result = build_profile(facts, now=NOW, profile_doc=stored, chat_doc={"count": 10000})
        regular = {b["id"]: b for b in result["achievements"]}
        self.assertFalse(regular["criador_da_hatsu"]["unlocked"])
        self.assertEqual(sum(b["unlocked"] for b in regular.values()), 11)
        master = regular["barista_mestre"]
        self.assertEqual((master["current"], master["target"], master["unlocked"]), (10, 10, True))
        self.assertFalse(any(b["unlocked"] for b in result["triumphs"]))
        self.assertEqual(result["newly_unlocked"], ["cafeinado", "barista_mestre"])
        stored["earned"].update(dict.fromkeys(result["newly_unlocked"], NOW))
        stored["featured"] = ["barista_mestre"]
        again = build_profile(FACTS, now=NOW, profile_doc=stored)
        self.assertEqual(again["featured"], stored["featured"])
        self.assertFalse(again["newly_unlocked"])

    def test_promoted_badges_keep_existing_awards_and_featured_order(self):
        old_ids = ["coroa_do_cafe", "casa_sempre_aberta", "triplice_coroa"]
        stored = {"earned": dict.fromkeys(old_ids, NOW), "featured": old_ids}
        profile = build_profile(FACTS, now=NOW, profile_doc=stored)
        self.assertTrue(set(old_ids).isdisjoint(ACHIEVEMENT_IDS))
        self.assertEqual({b["id"] for b in profile["triumphs"] if b["unlocked"]}, set(old_ids))
        self.assertEqual(profile["featured"], old_ids)
        self.assertEqual(profile["achievements"][-1]["current"], 0)
        self.assertFalse(profile["newly_unlocked"])

    def test_unavailable_never_appears_as_zero(self):
        profile = build_profile(FACTS, data_available=False)
        for goal in profile["achievements"][-2:] + profile["triumphs"]:
            self.assertEqual(badge_status(goal, []), ("locked", "Dados indisponíveis"))
        self.assertEqual(profile["newly_unlocked"], [])


class ChatCloseTests(unittest.IsolatedAsyncioTestCase):
    async def test_rollover_waits_for_inflight_points_before_the_first_reset(self):
        guild = SimpleNamespace(id=ranks.MAIN_GUILD_ID, unavailable=False)
        system = ranks.RankSystem(SimpleNamespace(wait_until_ready=AsyncMock()))
        system.chat_month = "2026-12"
        arrived, release = asyncio.Event(), asyncio.Event()
        order = []

        async def score(message, keys):
            if keys["month"] == "2026-12":
                arrived.set()
                await release.wait()
            order.append(keys["month"])

        def close(guild, month):
            order.append("final")
            return True

        def post(uid):
            return SimpleNamespace(guild=guild, channel=SimpleNamespace(id=ranks.CHAT_COUNT_CHANNEL_ID),
                                   author=SimpleNamespace(bot=False, id=uid))

        system._score_chat = score
        with (patch.object(ranks, "close_previous_month", side_effect=close),
              patch.object(ranks, "get_brt_keys", side_effect=[{"month": "2026-12"}, {"month": "2027-01"}])):
            old = asyncio.create_task(system.on_message(post(1)))
            await asyncio.wait_for(arrived.wait(), timeout=2)
            new = asyncio.create_task(system.on_message(post(2)))
            await asyncio.sleep(0)
            release.set()
            await asyncio.wait_for(asyncio.gather(old, new), timeout=2)
        self.assertEqual(order, ["2026-12", "final", "2027-01"])

    async def test_month_reset_blocked_until_archive_confirmed(self):
        bot = SimpleNamespace(wait_until_ready=AsyncMock())
        system = ranks.RankSystem(bot)
        system._score_chat = AsyncMock()
        guild = SimpleNamespace(id=ranks.MAIN_GUILD_ID, unavailable=False)
        message = SimpleNamespace(guild=guild, channel=SimpleNamespace(id=ranks.CHAT_COUNT_CHANNEL_ID),
                                  author=SimpleNamespace(bot=False, id=42))
        with patch.object(ranks, "close_previous_month", side_effect=[False, True]) as close:
            await system.on_message(message)
            system._score_chat.assert_not_awaited()
            await system.on_message(message)
            system._score_chat.assert_awaited_once()
            self.assertEqual(close.call_count, 2)

    async def test_partial_rank_read_never_freezes_a_podium(self):
        guild = SimpleNamespace(id=ranks.MAIN_GUILD_ID)
        with (patch.object(monthly_chat, "msg_col") as counter,
              patch.object(monthly_chat, "profile_finals_col") as archive,
              patch.object(monthly_chat, "is_db_online", return_value=True),
              patch.object(monthly_chat, "get_db_failure_generation", side_effect=[0, 1])):
            counter.find_one.return_value = {"stats_monthly": {"key": "2026-12"}}
            archive.find_one.return_value = None
            self.assertFalse(monthly_chat.close_previous_month(guild, "2027-01"))
            archive.update_one.assert_not_called()
