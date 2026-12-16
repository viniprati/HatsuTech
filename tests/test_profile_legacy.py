import os
import re
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

os.environ["MONGO_URI"] = ""

from cogs.engagement import profile_legacy as legacy, profile_service as service
from cogs.engagement.profile_renderer import profile_description, render_profile
from cogs.engagement.profile_rules import build_profile
from scripts.preview_profile import sample_profile


GID = str(service.MAIN_GUILD_ID)
FACTS = {"guild_id": GID, "data_guild_id": GID, "main_guild_id": GID, "user_id": "42"}
NOW = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
START, END = legacy.year_bounds(2026)
Y25, Y26, Y27 = (entry[0] for entry in legacy.LEGACY.values())
GUARDIAN = "guardiao_do_legado"


def editions(facts=FACTS, now=NOW, **kwargs):
    return [b["id"] for b in build_profile(facts, now=now, **kwargs)["legacy"]]


class LegacyRulesTests(unittest.TestCase):
    def test_years_are_independent_and_do_not_change_regular_progress(self):
        for listed in (False, True):
            for active in (False, True):
                with self.subTest(listed=listed, active=active):
                    profile = build_profile(
                        FACTS, now=NOW, legacy_years={2025} if listed else set(),
                        profile_doc={"active_days": ["2026-01-01"] if active else ["2025-12-31"],
                                     "featured": [Y26, Y25, Y25, "unknown"]},
                    )
                    expected = ([Y25] if listed else []) + ([Y26] if active else [])
                    self.assertEqual([a["id"] for a in profile["legacy"]], expected)
                    guardian = next(b for b in profile["triumphs"] if b["id"] == GUARDIAN)
                    self.assertEqual(guardian["current"], len(expected))
                    self.assertEqual(guardian["unlocked"], listed and active)
                    self.assertEqual(profile["newly_unlocked"], expected + ([GUARDIAN] if listed and active else []))
                    self.assertEqual(profile["featured"], expected[::-1])
                    self.assertIn("0 de 12", profile_description(profile))

    def test_guardian_requires_two_distinct_confirmed_editions_and_is_permanent(self):
        stored = {"earned": {Y26: NOW, Y25: "invalid"}, "featured": [GUARDIAN]}
        first = build_profile(FACTS, now=NOW, profile_doc=stored, legacy_years=[2026, 2026, 2027])
        self.assertEqual(first["featured"], [])
        self.assertEqual(first["newly_unlocked"], [])
        second = build_profile(FACTS, now=NOW, profile_doc=stored, legacy_years=[2025])
        self.assertEqual(second["newly_unlocked"], [Y25, GUARDIAN])
        self.assertEqual(second["featured"], [GUARDIAN])
        stored["earned"].update({Y25: NOW, GUARDIAN: NOW})
        for online in (True, False):
            again = build_profile(FACTS, now=NOW, profile_doc=stored, data_available=online)
            self.assertEqual(again["newly_unlocked"], [])
            self.assertEqual(again["featured"], [GUARDIAN])
        other = build_profile(dict(FACTS, guild_id="123"), now=NOW, profile_doc=stored)
        self.assertEqual(other["featured"], [])
        self.assertNotIn(GUARDIAN, [b["id"] for b in other["triumphs"]])

    def test_any_two_editions_start_at_level_one_and_the_third_keeps_the_selection(self):
        for pair in ((2025, 2026), (2026, 2027), (2025, 2027)):
            with self.subTest(pair=pair):
                stored = {"featured": [GUARDIAN]}
                first = build_profile(FACTS, now=END, profile_doc=stored, legacy_years=pair)
                pin = next(b for b in first["triumphs"] if b["id"] == GUARDIAN)
                self.assertEqual((pin["level"], pin["art"]), (1, GUARDIAN))
                self.assertIn("Falta 1 para o nível 2", pin["detail"])
                stored["earned"] = dict.fromkeys(first["newly_unlocked"], END)
                second = build_profile(FACTS, now=END, profile_doc=stored, legacy_years=[2025, 2026, 2027, 2027])
                pin = next(b for b in second["triumphs"] if b["id"] == GUARDIAN)
                self.assertEqual((pin["level"], pin["art"]), (2, "guardiao_do_legado_2"))
                self.assertEqual(second["featured"], [GUARDIAN])
                self.assertEqual(len(second["newly_unlocked"]), 1)
                self.assertNotIn(GUARDIAN, second["newly_unlocked"])
                self.assertEqual(first["achievements"], second["achievements"])
                self.assertIn("Guardião do Legado · Nível 2", profile_description(second))
                self.assertNotEqual(render_profile(first), render_profile(second))

    def test_next_edition_obeys_local_midnight_and_uses_only_its_own_activity(self):
        before = END - timedelta(microseconds=1)
        proof = {"activity_2027": "2027-01-01", "active_days": ["2025-01-01"] * 7}
        self.assertEqual(editions(now=before, profile_doc=proof, legacy_years=[2027]), [])
        self.assertEqual(editions(now=END, profile_doc=proof), [Y27])
        self.assertEqual(editions(now=END), [])
        self.assertEqual(editions(now=END, profile_doc={"activity_2026": "2026-12-31"}), [Y26])
        self.assertEqual(editions(now=END, profile_doc=proof, data_available=False), [])
        for period, key in (("daily", "2027-01-01"), ("weekly", "2027-00"), ("monthly", "2027-01")):
            doc = {f"stats_{period}": {"key": key, "value": 1}}
            self.assertEqual(editions(now=before, chat_doc=doc), [])
            self.assertEqual(editions(now=END, chat_doc=doc), [Y27])
            self.assertEqual(editions(now=END, voice_doc=doc), [])
            self.assertEqual(editions(now=END, voice_doc=dict(doc, guild_id=GID)), [Y27])
        self.assertEqual(editions(now=END, chat_doc={"stats_daily": {"key": "2027-01-02", "value": 1}}), [])
        self.assertEqual(editions(now=END, profile_doc={"earned": {Y25: NOW, Y26: NOW}}), [Y25, Y26])
        self.assertEqual(legacy.receipt_query(GID, END, 2027)["created_at"],
                         {"$gte": END, "$lt": datetime(2028, 1, 1, 3, tzinfo=timezone.utc), "$lte": END})

    def test_valid_activity_keys_and_only_scoped_voice(self):
        for kind, key in (("daily", "2026-12-15"), ("weekly", "2026-00"), ("monthly", "2026-01")):
            doc = {"_id": "42", f"stats_{kind}": {"key": key, "value": 1}}
            self.assertEqual(editions(chat_doc=doc), [Y26])
            self.assertEqual(editions(voice_doc={**doc, "guild_id": GID}), [Y26])
            self.assertEqual(editions(voice_doc=doc), [])
            self.assertEqual(editions(chat_doc={**doc, "_id": "54"}), [])
            self.assertEqual(editions(chat_doc={**doc, "guild_id": "123"}), [])
            self.assertEqual(editions(chat_doc=doc, data_available=False), [])

    def test_invalid_future_or_undated_signals_are_not_activity(self):
        facts = dict(FACTS, joined_at=NOW)
        self.assertEqual(editions(facts, chat_doc={"count": 100}, voice_doc={"time": 19000},
                                  economy_doc={"updated_at": NOW}, profile_doc={"updated_at": NOW}), [])
        for kind, key, value in (("daily", "2025-12-31", 1), ("daily", "2026-02-29", 1),
                                 ("daily", "2026-12-16", 1), ("weekly", "2026-53", 1),
                                 ("monthly", "2026-13", 1), ("monthly", "2026-06", 0),
                                 ("monthly", "2026-06", True), ("monthly", "2026-06", float("nan"))):
            doc = {f"stats_{kind}": {"key": key, "value": value}}
            self.assertEqual(editions(facts, chat_doc=doc), [])
        self.assertEqual(editions(profile_doc={"active_days": ["2025-12-31", "2026-12-16", "2027-01-01"]}), [])

    def test_both_local_midnights_and_saturated_presence(self):
        self.assertEqual(START, datetime(2026, 1, 1, 3, tzinfo=timezone.utc))
        self.assertEqual(END, datetime(2027, 1, 1, 3, tzinfo=timezone.utc))
        doc = {"active_days": ["2026-01-01"]}
        self.assertEqual(editions(now=START - timedelta(seconds=1), profile_doc=doc), [])
        self.assertEqual(editions(now=START, profile_doc=doc), [Y26])
        saturated = {"active_days": [f"2025-11-0{i}" for i in range(1, 8)], "activity_2026": "2026-12-31"}
        self.assertEqual(editions(now=END, profile_doc=saturated), [Y26])
        self.assertEqual(editions(now=END, profile_doc={"activity_2026": "2027-01-01"}), [])

    def test_vip_initialization_and_future_timestamps_are_excluded(self):
        first = START - timedelta(days=1)
        for when, eligible in ((first, False), (START, True), (END - timedelta(seconds=1), True),
                               (END, False), (END + timedelta(days=1), False)):
            vip = {"inactivity_observed_at": first, "last_activity_at": when.replace(tzinfo=None)}
            self.assertEqual(bool(list(legacy.vip_days(vip, END, 2026))), eligible)
        self.assertFalse(list(legacy.vip_days({"inactivity_observed_at": NOW, "last_activity_at": NOW}, NOW, 2026)))

    def test_receipts_require_the_real_voice_guild_and_correct_member(self):
        for uid in ("42", None):
            query = legacy.receipt_query(GID, NOW, 2026, uid)
            self.assertEqual(query["created_at"], {"$gte": START, "$lt": END, "$lte": NOW})
            patterns = [item["_id"]["$regex"] for item in query["$or"]]
            for suffix, eligible in (("message:message:123", True), (f"voice:voice:{GID}:42:123.25", True),
                                     ("voice:voice:123:42:100", False), (f"voice:voice:{GID}:77:123", False)):
                self.assertEqual(any(re.fullmatch(p, f"{GID}:42:{suffix}") for p in patterns), eligible)

    def test_foreign_server_saved_preferences_and_failure(self):
        stored = {"earned": {Y25: NOW, Y26: NOW}, "featured": []}
        self.assertEqual(editions(dict(FACTS, guild_id="123"), legacy_years={2025, 2026}, profile_doc=stored), [])
        self.assertEqual(editions(profile_doc=dict(stored, user_id="77")), [])
        self.assertEqual(editions(legacy_years={2025, 2026}, data_available=False), [])
        offline = build_profile(FACTS, now=NOW, data_available=False, profile_doc=stored)
        self.assertEqual([a["id"] for a in offline["legacy"]], [Y25, Y26])
        self.assertEqual(offline["featured"], [])
        self.assertEqual(offline["newly_unlocked"], [])

    def test_hidden_editions_do_not_leak_on_a_shared_card(self):
        profile = sample_profile(legacy=True, featured=0)
        regular = dict(profile, legacy=[], triumphs=[])
        self.assertEqual(profile_description(profile), profile_description(regular))
        self.assertEqual(render_profile(profile), render_profile(regular))
        full = sample_profile(case="full", legacy=True)
        self.assertIn("12 de 12", profile_description(full))
        self.assertIn("Guardião do Legado", profile_description(full))
        self.assertEqual(full["featured"], [Y25, GUARDIAN, Y26])


class LegacyServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.private = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(legacy, "PRIVATE", self.private))
        self.enterContext(patch.object(service, "is_db_online", return_value=True))
        self.enterContext(patch.object(service, "datetime")).now.return_value = NOW
        for name in ("msg_col", "voice_col", "eco_users_col", "guilds_col", "event_col", "profiles_col",
                     "profile_finals_col", "guild_contributions_col", "guild_history_col", "profile_ideas_col",
                     "guild_reward_receipts_col", "vip_col"):
            col = MagicMock()
            col.find_one.return_value = None
            col.count_documents.return_value = 0
            col.update_one.return_value = SimpleNamespace(acknowledged=True)
            self.enterContext(patch.object(service, name, col))

    def test_late_addition_rereads_private_files_and_grants_once(self):
        path = self.private / "legado-2025.txt"
        path.write_text("142\n<@42>\n42oops\n", encoding="utf8")
        read = service.ProfileService.read_profile
        self.assertFalse(read(FACTS, "before")["legacy"])
        service.profiles_col.update_one.assert_not_called()
        path.write_text("42\n42\n", encoding="utf-8-sig")
        self.assertEqual(read(FACTS, "late")["newly_unlocked"], [Y25])
        writes = service.profiles_col.update_one
        self.assertEqual(writes.call_args.args[1]["$min"], {f"earned.{Y25}": NOW})
        service.profiles_col.find_one.return_value = {"earned": {Y25: NOW}}
        self.assertFalse(read(FACTS, "again")["newly_unlocked"])
        path.write_text("", encoding="utf8")
        self.assertEqual(read(FACTS, "removed")["legacy"][0]["id"], Y25)
        writes.assert_called_once()
        (self.private / "legado-2026.txt").write_text("42\n", encoding="utf8")
        self.assertEqual(read(FACTS, "supplement")["newly_unlocked"], [Y26, GUARDIAN])
        self.assertEqual(writes.call_args.args[1]["$min"], {f"earned.{Y26}": NOW, f"earned.{GUARDIAN}": NOW})

    def test_alternative_evidence_is_scoped_and_skipped_after_confirmation(self):
        read = service.ProfileService.read_profile
        service.guild_reward_receipts_col.find_one.return_value = {"_id": f"{GID}:42:message:message:123"}
        self.assertEqual(read(FACTS, "receipt")["newly_unlocked"], [Y26])
        service.vip_col.find.assert_not_called()
        service.guild_reward_receipts_col.find_one.return_value = None
        service.vip_col.find.return_value = [{"highlight_inactivity_observed_at": START,
                                              "highlight_last_activity_at": NOW}]
        self.assertEqual(read(FACTS, "vip")["newly_unlocked"], [Y26])
        service.profiles_col.find_one.return_value = {"earned": {Y26: NOW}}
        self.assertFalse(read(FACTS, "saved")["newly_unlocked"])
        self.assertEqual(service.guild_reward_receipts_col.find_one.call_count, 2)
        service.vip_col.find.assert_called_once()

    def test_supplement_and_vip_evidence_in_2027_do_not_grant_another_year(self):
        service.datetime.now.return_value = END
        service.vip_col.find.return_value = [{"inactivity_observed_at": NOW, "last_activity_at": END}]
        read = service.ProfileService.read_profile
        self.assertEqual(read(FACTS, "vip-2027")["newly_unlocked"], [Y27])
        service.vip_col.find.assert_called_once()
        service.vip_col.find.return_value = []
        (self.private / "legado-2027.txt").write_text("42\n42\n", encoding="utf8")
        self.assertEqual(read(FACTS, "listed")["newly_unlocked"], [Y27])
        service.datetime.now.return_value = END - timedelta(seconds=1)
        self.assertEqual(read(FACTS, "early")["newly_unlocked"], [])

    async def test_activity_marker_follows_local_year_and_never_grants_on_its_own(self):
        for gid, instant, expected in ((GID, START - timedelta(seconds=1), False),
                                       (GID, START, True), (GID, END, False), ("123", NOW, False)):
            member = SimpleNamespace(id=42, guild=SimpleNamespace(id=int(gid)))
            await service.ProfileService().record_activity(member, instant)
            fields = service.profiles_col.update_one.call_args.args[1][0]["$set"]
            self.assertEqual("activity_2026" in fields, expected)
            self.assertEqual("activity_2027" in fields, instant == END and gid == GID)
            self.assertNotIn("earned", fields)
