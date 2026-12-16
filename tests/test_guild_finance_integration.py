"""Opt-in finance and profile tests against a disposable LOCAL MongoDB replica set.

HATSUTECH_TEST_MONGO_URI must point to loopback. A random test database is
created and dropped; the configured bot database and credentials are not used.
"""
import asyncio
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from types import SimpleNamespace
from urllib.parse import urlparse
from uuid import uuid4
from unittest.mock import AsyncMock, patch

os.environ["MONGO_URI"] = ""

from bson import ObjectId
from pymongo import MongoClient
from pymongo.errors import OperationFailure

import database
from cogs.economia import slot_upgrades
from cogs.guilda import finance, membership
from cogs.guilda.cog import GuildSystem
from cogs.engagement import profile_service
from cogs.engagement import profile_legacy_sync as legacy_sync
from cogs.engagement.profile_beta import BETA_GUILD_ID, BetaMembership
from cogs.engagement.profile_ideas import register_idea
from cogs.engagement.profile_special import BETA, IDEALIZADOR
from cogs.engagement.profile_progress import BARISTA_IDS
from cogs.ranks.event_final import close_event, register_manual_win
from cogs.ranks.monthly_chat import close_previous_month, monthly_leaders
from utils import build_update_pipeline, get_brt_keys

TEST_URI = os.getenv("HATSUTECH_TEST_MONGO_URI", "")
if not TEST_URI and os.getenv("HATSUTECH_TEST_MONGO_PORT"):
    port = int(os.environ["HATSUTECH_TEST_MONGO_PORT"])
    if not 1 <= port <= 65535:
        raise ValueError("Invalid local MongoDB test port")
    TEST_URI = f"mongodb://127.0.0.1:{port}/?replicaSet=hatsutech-test"


@unittest.skipUnless(TEST_URI, "Requires an explicit local MongoDB replica set")
class LocalMongoTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if urlparse(TEST_URI).hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise RuntimeError("Financial integration tests only accept loopback MongoDB")
        cls.client = MongoClient(TEST_URI, serverSelectionTimeoutMS=3000)
        cls.client.admin.command("ping")
        cls.name = "hatsutech_guild_tests_" + uuid4().hex

    @classmethod
    def tearDownClass(cls):
        cls.client.drop_database(cls.name)
        cls.client.close()

    def setUp(self):
        self.client.drop_database(self.name)
        self.db = self.client[self.name]
        self.patches = [patch.object(database, "MONGO_DB_NAME", self.name),
                        patch.object(database, "client", self.client), patch.object(database, "db", self.db),
                        patch.object(database, "_db_online", True)]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)
        self.server = finance.MAIN_GUILD_ID
        self.cog = GuildSystem.__new__(GuildSystem)
        self.now = datetime.now(timezone.utc)

    def user(self, uid=1, **balances):
        self.db.eco_users.insert_one({"_id": finance.economy_id(self.server, uid), **balances})

    def team(self, members=None, balance=0, monthly_xp=100_000):
        members = members or [{"user_id": 1, "joined_at": self.now - timedelta(days=8)}]
        doc = {"_id": ObjectId(), "name": "Equipe", "emoji": "🛡️", "leader_id": 1,
               "members": members, "total_xp": monthly_xp, "treasury_eter": balance,
               "stats_monthly": {"key": get_brt_keys()["month"], "message_xp": monthly_xp, "voice_xp": 0}}
        self.db.guilds.insert_one(doc)
        return doc

    def distribute(self, doc, operation_id="distribute:1", actor=1, present=None):
        return finance.distribute(self.server, doc["_id"], actor, doc["members"],
                                  set(finance.member_ids(doc)) if present is None else present,
                                  operation_id, now=self.now)


class GuildFinanceIntegrationTests(LocalMongoTestCase):
    def test_departure_transfers_leadership_and_preserves_xp_and_treasury(self):
        doc = self.team([{"user_id": "1"}, {"user_id": 2, "joined_at": self.now}], balance=123)
        snapshots = membership.read_memberships(1)
        self.assertEqual(len(snapshots), 1)
        self.assertEqual(membership.remove_departed(snapshots[0], {1}, {2}), 1)
        updated = self.db.guilds.find_one({"_id": doc["_id"]})
        self.assertEqual(updated["leader_id"], 2)
        self.assertEqual([record["user_id"] for record in updated["members"]], [2])
        self.assertEqual(updated["total_xp"], doc["total_xp"])
        self.assertEqual(updated["treasury_eter"], 123)
        self.assertEqual(membership.remove_departed(snapshots[0], {1}, {2}), 0)

    def test_guild_slots_charge_progressively_allow_extra_member_and_expire_on_deletion(self):
        self.user(essencia=12_000)
        doc = self.team([{"user_id": uid} for uid in range(1, 11)])
        target = doc["_id"]
        with self.assertRaises(finance.GuildFinanceError):
            finance.join_guild(self.server, target, 11, doc["members"], set(range(1, 11)))
        self.assertEqual(slot_upgrades.buy_slot("guild", self.server, 1, target, 0, "one"), (2000, 1))
        self.assertEqual(slot_upgrades.buy_slot("guild", self.server, 1, target, 0, "one"), (2000, 1))
        with self.assertRaises(slot_upgrades.SlotPurchaseError):
            slot_upgrades.buy_slot("guild", self.server, 1, target, 0, "stale")
        finance.join_guild(self.server, target, 11, doc["members"], set(range(1, 11)))
        self.assertEqual(slot_upgrades.buy_slot("guild", self.server, 1, target, 1, "two"), (2500, 2))
        finance.delete_guild(self.server, target, 1, "delete:slots")
        recreated = finance.create_guild(self.server, 1, "Nova", "🛡️", "create:slots")
        self.assertEqual(slot_upgrades.guild_capacity(self.db.guilds.find_one({"_id": recreated})), 10)
        self.assertEqual(self.db.eco_users.find_one()["essencia"], 3500)

    def test_vip_slots_are_bound_to_role_id_and_check_owner_and_funds(self):
        self.user(essencia=3000)
        self.user(2, essencia=5000)
        target = f"{self.server}:1"
        self.db.vip_roles.insert_one({"_id": target, "user_id": "1", "guild_id": str(self.server),
                                      "role_id": "101", "status": "active"})
        with self.assertRaises(slot_upgrades.SlotPurchaseError):
            slot_upgrades.buy_slot("vip", self.server, 2, target, 0, "wrong_owner", role_id=101)
        self.assertEqual(slot_upgrades.buy_slot("vip", self.server, 1, target, 0, "vip1", role_id=101), (1000, 1))
        self.assertEqual(slot_upgrades.buy_slot("vip", self.server, 1, target, 1, "vip2", role_id=101), (1250, 2))
        self.db.vip_roles.update_one({"_id": target}, {"$set": {"role_id": "102"}})
        doc = self.db.vip_roles.find_one({"_id": target})
        self.assertEqual(slot_upgrades.vip_extras(doc, 102), 0)
        with self.assertRaises(slot_upgrades.SlotPurchaseError):
            slot_upgrades.buy_slot("vip", self.server, 1, target, 2, "deleted_role", role_id=101)
        with self.assertRaises(slot_upgrades.SlotPurchaseError):
            slot_upgrades.buy_slot("vip", self.server, 1, target, 0, "insufficient", role_id=102)
        self.assertEqual(self.db.eco_users.find_one({"_id": finance.economy_id(self.server, 1)})["essencia"], 750)

    def test_slot_purchase_rolls_back_if_receipt_write_fails(self):
        self.user(essencia=5000)
        doc = self.team()
        with patch.object(slot_upgrades.eco_logs_col, "insert_one", side_effect=OperationFailure("injected failure")):
            with self.assertRaises(database.TransactionUnavailable):
                slot_upgrades.buy_slot("guild", self.server, 1, doc["_id"], 0, "rollback")
        self.assertEqual(self.db.eco_users.find_one()["essencia"], 5000)
        self.assertEqual(slot_upgrades.guild_capacity(self.db.guilds.find_one()), 10)

    def test_member_donations_fund_slots_before_the_leader_wallet(self):
        doc = self.team([{"user_id": 1}, {"user_id": "2"}], balance=33)
        self.user(1, essencia=600)
        self.user(2, essencia=3600)
        for _ in range(2):
            finance.donate_slot_essence(self.server, 2, 3600, "donation:once")
        with self.assertRaises(slot_upgrades.SlotPurchaseError):
            slot_upgrades.buy_slot("guild", self.server, 2, doc["_id"], 0, "slot:nonleader", max_personal=0)
        self.assertEqual(slot_upgrades.buy_slot("guild", self.server, 1, doc["_id"], 0, "slot:1", max_personal=0), (2000, 1))
        with self.assertRaises(slot_upgrades.SlotPurchaseError):
            slot_upgrades.buy_slot("guild", self.server, 1, doc["_id"], 1, "slot:2", max_personal=900)
        self.assertEqual(self.db.guilds.find_one()["slot_essence_balance"], 1600)
        self.db.eco_users.update_one({"_id": finance.economy_id(self.server, 1)}, {"$set": {"essencia": 1200}})
        with self.assertRaises(slot_upgrades.SlotPurchaseError):
            slot_upgrades.buy_slot("guild", self.server, 1, doc["_id"], 1, "slot:old-quote", max_personal=799)
        for _ in range(2):
            self.assertEqual(slot_upgrades.buy_slot("guild", self.server, 1, doc["_id"], 1, "slot:2", max_personal=900), (2500, 2))
        updated = self.db.guilds.find_one()
        self.assertEqual((updated["slot_essence_balance"], updated["treasury_eter"]), (0, 33))
        self.assertEqual(self.db.eco_users.find_one({"_id": finance.economy_id(self.server, 1)})["essencia"], 300)
        self.assertEqual(self.db.eco_users.find_one({"_id": finance.economy_id(self.server, 2)})["essencia"], 0)
        self.assertEqual(self.db.guild_history.count_documents({"type": "slot_donation"}), 1)
        self.assertEqual(self.db.guild_history.count_documents({"type": "slot_purchase"}), 2)

    def test_failed_donation_leaves_wallet_and_reserve_unchanged(self):
        self.team()
        self.user(1, essencia=100)
        self.user(2, essencia=100)
        for user_id, amount in ((2, 20), (1, 101), (1, -5)):
            with self.assertRaises(finance.GuildFinanceError):
                finance.donate_slot_essence(self.server, user_id, amount, f"invalid:{user_id}:{amount}")
        with patch.object(finance.guild_history_col, "insert_one", side_effect=OperationFailure("injected failure")):
            with self.assertRaises(database.TransactionUnavailable):
                finance.donate_slot_essence(self.server, 1, 20, "rollback:donation")
        self.assertEqual(self.db.guilds.find_one().get("slot_essence_balance", 0), 0)
        self.assertEqual(sorted(doc["essencia"] for doc in self.db.eco_users.find()), [100, 100])

    def test_creation_charges_exact_fee_once_and_preserves_existing_balance(self):
        self.user(essencia=5000, eter=20)
        gid = finance.create_guild(self.server, 1, "Nova", "🛡️", "create:1")
        self.assertEqual(finance.create_guild(self.server, 1, "Nova", "🛡️", "create:1"), gid)
        self.assertEqual(self.db.eco_users.find_one()["essencia"], 1000)
        self.assertEqual(self.db.eco_users.find_one()["eter"], 20)
        self.assertEqual(self.db.guilds.count_documents({}), 1)

    def test_insufficient_funds_create_nothing(self):
        self.user(essencia=3999)
        with self.assertRaises(finance.GuildFinanceError):
            finance.create_guild(self.server, 1, "Nova", "🛡️", "create:1")
        self.assertEqual(self.db.eco_users.find_one()["essencia"], 3999)
        self.assertEqual(self.db.guilds.count_documents({}), 0)

    def test_failed_creation_rolls_back_charge(self):
        self.user(essencia=5000)
        with patch.object(finance.guilds_col, "insert_one", side_effect=OperationFailure("injected failure")):
            with self.assertRaises(database.TransactionUnavailable):
                finance.create_guild(self.server, 1, "Nova", "🛡️", "create:1")
        self.assertEqual(self.db.eco_users.find_one()["essencia"], 5000)
        self.assertEqual(self.db.guilds.count_documents({}), 0)

    def test_same_member_cannot_create_two_guilds_concurrently(self):
        self.user(essencia=10000)
        def attempt(n):
            try:
                return finance.create_guild(self.server, 1, f"Nova{n}", "🛡️", f"create:{n}")
            except (finance.GuildFinanceError, database.TransactionUnavailable):
                return None
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(attempt, (1, 2)))
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(self.db.eco_users.find_one()["essencia"], 6000)
        self.assertEqual(self.db.guilds.count_documents({}), 1)

    def test_bonus_goes_only_to_treasury_while_base_and_vip_remain_personal(self):
        doc = self.team()
        for n in range(20):
            finance.credit_activity(self.cog, self.server, 1, "message", 1, 15, f"message:{n}")
        user, team = self.db.eco_users.find_one(), self.db.guilds.find_one()
        self.assertEqual(user["eter"], 23)
        self.assertEqual(team["treasury_eter"], 5)
        self.assertEqual(team["members"][0]["xp"], 20)
        self.assertEqual(team["members"][0]["treasury_contributed"], 5)
        entries = finance.read_history(self.server, 1, doc["_id"])[1]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["amount"], 5)

    def test_concurrent_chat_and_voice_preserve_fractional_bonus_and_money(self):
        self.team()
        def reward(n):
            source = "voice" if n % 2 else "message"
            finance.credit_activity(self.cog, self.server, 1, source, 1, 15, f"{source}:{n}")
        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(reward, range(40)))
        self.assertEqual(self.db.eco_users.find_one()["eter"], 46)
        doc = self.db.guilds.find_one()
        self.assertEqual(doc["treasury_eter"], 10)
        self.assertEqual(doc["members"][0]["xp"], 40)

    def test_duplicate_activity_receipt_cannot_repeat_credit(self):
        self.team()
        self.assertTrue(finance.credit_activity(self.cog, self.server, 1, "voice", 4, 0, "voice:1"))
        self.assertFalse(finance.credit_activity(self.cog, self.server, 1, "voice", 4, 0, "voice:1"))
        self.assertEqual(self.db.eco_users.find_one()["eter"], 4)
        self.assertEqual(self.db.guilds.find_one()["treasury_eter"], 1)

    def test_delayed_activity_replay_after_other_rewards_is_ignored(self):
        self.team()
        finance.credit_activity(self.cog, self.server, 1, "message", 4, 0, "message:1")
        finance.credit_activity(self.cog, self.server, 1, "message", 4, 0, "message:2")
        self.assertFalse(finance.credit_activity(self.cog, self.server, 1, "message", 4, 0, "message:1"))
        self.assertEqual(self.db.eco_users.find_one()["eter"], 8)
        self.assertEqual(self.db.guilds.find_one()["treasury_eter"], 2)

    def test_failed_deposit_rolls_back_personal_credit_and_xp(self):
        self.team()
        with patch.object(finance.guild_history_col, "update_one", side_effect=OperationFailure("injected failure")):
            with self.assertRaises(database.TransactionUnavailable):
                finance.credit_activity(self.cog, self.server, 1, "message", 4, 0, "message:1")
        self.assertEqual(self.db.eco_users.count_documents({}), 0)
        doc = self.db.guilds.find_one()
        self.assertEqual(doc["treasury_eter"], 0)
        self.assertEqual(doc["total_xp"], 100000)

    def test_distribution_is_equal_includes_leader_and_keeps_remainder(self):
        doc = self.team([{"user_id": uid, "joined_at": self.now - timedelta(days=8)} for uid in range(1, 11)], balance=10003)
        result = self.distribute(doc)
        self.assertEqual((result["share"], result["remainder"]), (1000, 3))
        self.assertIn("1", result["recipients"])
        self.assertEqual(sum(user["eter"] for user in self.db.eco_users.find()), 10000)
        self.assertEqual(self.db.guilds.find_one()["treasury_eter"], 3)

    def test_seven_day_boundary_unknown_dates_and_absent_members(self):
        doc = self.team([
            {"user_id": 1, "joined_at": self.now - timedelta(days=7)},
            {"user_id": 2, "joined_at": self.now - timedelta(days=7) + timedelta(seconds=1)},
            {"user_id": 3}, {"user_id": 4, "joined_at": self.now - timedelta(days=10)},
        ], balance=10)
        result = self.distribute(doc, present={1, 2, 3})
        self.assertEqual(result["recipients"], ["1"])
        self.assertEqual(self.db.eco_users.find_one()["eter"], 10)

    def test_non_leader_cannot_distribute(self):
        doc = self.team(balance=100)
        with self.assertRaises(finance.GuildFinanceError):
            self.distribute(doc, actor=2)
        self.assertEqual(self.db.guilds.find_one()["treasury_eter"], 100)
        self.assertEqual(self.db.eco_users.count_documents({}), 0)

    def test_simultaneous_retries_distribute_once(self):
        doc = self.team(balance=100)
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: self.distribute(doc), (1, 2)))
        self.assertEqual(results[0]["amount"], results[1]["amount"])
        self.assertEqual(self.db.eco_users.find_one()["eter"], 100)
        self.assertEqual(self.db.guilds.find_one()["treasury_eter"], 0)

    def test_distinct_simultaneous_commands_cannot_spend_same_treasury(self):
        doc = self.team(balance=100)
        def attempt(n):
            try:
                return self.distribute(doc, operation_id=f"distribute:{n}")
            except finance.GuildFinanceError:
                return None
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(attempt, (1, 2)))
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(self.db.eco_users.find_one()["eter"], 100)
        self.assertEqual(self.db.guilds.find_one()["treasury_eter"], 0)

    def test_no_eligible_members_preserves_treasury(self):
        doc = self.team([{"user_id": 1, "joined_at": self.now - timedelta(days=6)}], balance=100)
        with self.assertRaises(finance.GuildFinanceError):
            self.distribute(doc)
        self.assertEqual(self.db.guilds.find_one()["treasury_eter"], 100)
        self.assertEqual(self.db.eco_users.count_documents({}), 0)

    def test_leader_must_also_complete_waiting_period_to_receive(self):
        doc = self.team([{"user_id": 1, "joined_at": self.now - timedelta(days=6)},
                         {"user_id": 2, "joined_at": self.now - timedelta(days=8)}], balance=100)
        self.assertEqual(self.distribute(doc)["recipients"], ["2"])
        self.assertIsNone(self.db.eco_users.find_one({"_id": finance.economy_id(self.server, 1)}))

    def test_join_records_new_waiting_period_and_prevents_second_membership(self):
        doc = self.team()
        finance.join_guild(self.server, doc["_id"], 2, doc["members"], {1})
        updated = self.db.guilds.find_one()
        joined = next(r for r in updated["members"] if r["user_id"] == 2)
        self.assertGreaterEqual(finance.utc_date(joined["joined_at"]), self.now - timedelta(seconds=1))
        with self.assertRaises(finance.GuildFinanceError):
            finance.create_guild(self.server, 2, "Outra", "🛡️", "create:2")
        self.db.guilds.update_one({"_id": doc["_id"]}, {"$set": {"treasury_eter": 10}})
        updated["treasury_eter"] = 10
        self.assertEqual(self.distribute(updated)["recipients"], ["1"])

    def test_history_is_bounded_and_scoped_to_guild(self):
        doc = self.team()
        self.db.guild_history.insert_many([
            {"_id": f"distribution:{n:03d}", "guild_id": doc["_id"], "type": "distribution", "updated_at": self.now}
            for n in range(105)
        ] + [{"_id": "other", "guild_id": ObjectId(), "updated_at": self.now}])
        entries = finance.read_history(self.server, 1, doc["_id"])[1]
        self.assertEqual(len(entries), 100)
        self.assertTrue(all(entry["guild_id"] == doc["_id"] for entry in entries))

    def test_failure_mid_distribution_leaves_all_balances_unchanged(self):
        doc = self.team([{"user_id": uid, "joined_at": self.now - timedelta(days=8)} for uid in (1, 2)], balance=100)
        original = finance.eco_users_col.update_one
        calls = 0
        def fail_second(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OperationFailure("injected failure")
            return original(*args, **kwargs)
        with patch.object(finance.eco_users_col, "update_one", side_effect=fail_second):
            with self.assertRaises(database.TransactionUnavailable):
                self.distribute(doc)
        self.assertEqual(self.db.eco_users.count_documents({}), 0)
        self.assertEqual(self.db.guilds.find_one()["treasury_eter"], 100)
        self.assertEqual(self.db.guild_history.count_documents({"type": "distribution"}), 0)

    def test_month_rollover_resets_boost_but_preserves_treasury(self):
        doc = self.team(balance=42)
        self.db.guilds.update_one({"_id": doc["_id"]}, {"$set": {"stats_monthly.key": "old-month"}})
        finance.credit_activity(self.cog, self.server, 1, "message", 100, 0, "message:1")
        doc = self.db.guilds.find_one()
        self.assertEqual(doc["treasury_eter"], 42)
        self.assertEqual(self.cog.monthly_xp(doc), 1)
        self.assertEqual(self.db.eco_users.find_one()["eter"], 100)

    def test_changed_membership_cancels_distribution(self):
        doc = self.team(balance=100)
        self.db.guilds.update_one({"_id": doc["_id"]}, {"$push": {"members": {"user_id": 2, "joined_at": self.now}}})
        with self.assertRaises(finance.GuildFinanceError):
            self.distribute(doc)
        self.assertEqual(self.db.guilds.find_one()["treasury_eter"], 100)

    def test_history_is_unavailable_to_non_member_and_former_member(self):
        doc = self.team()
        with self.assertRaises(finance.GuildFinanceError):
            finance.read_history(self.server, 2, doc["_id"])
        self.db.guilds.update_one({"_id": doc["_id"]}, {"$pull": {"members": {"user_id": 1}}})
        with self.assertRaises(finance.GuildFinanceError):
            finance.read_history(self.server, 1, doc["_id"])

    def test_deletion_with_any_balance_is_blocked_even_for_admin(self):
        doc = self.team(balance=1)
        with self.assertRaises(finance.GuildFinanceError):
            finance.delete_guild(self.server, doc["_id"], 1, "delete:1", admin=True)
        self.assertEqual(self.db.guilds.count_documents({}), 1)

    def test_test_server_uses_canonical_wallet_and_existing_guild_is_not_charged(self):
        from config import TEST_GUILD_ID
        self.team(balance=5)
        finance.credit_activity(self.cog, TEST_GUILD_ID, 1, "message", 4, 0, "message:1")
        self.assertEqual(self.db.eco_users.find_one()["_id"], finance.economy_id(self.server, 1))
        self.assertEqual(self.db.guilds.find_one()["treasury_eter"], 6)


class ProfileEvidenceIntegrationTests(LocalMongoTestCase):
    def test_sync_2026_full_size_preview_grant_and_repeat_preserve_earliest_awards(self):
        now = datetime(2026, 12, 16, 18, tzinfo=timezone.utc)
        earlier = now - timedelta(days=10)
        badge = legacy_sync.BADGE
        self.db.contador.insert_many([
            {"_id": str(i), "stats_monthly": {"key": "2026-09", "value": 1}}
            for i in range(1, 6747)
        ])
        self.db.member_profiles.insert_many([
            {"_id": f"{self.server}:{i}", "earned": {badge: earlier if i > 1 else earlier.isoformat()}}
            for i in range(1, 18)
        ])
        key = f"{self.server}:18"
        self.db.member_profiles.insert_one({
            "_id": key, "bio": "Bio", "theme": "sakura", "featured": ["primeiro_gole"],
            "earned": {"primeiro_gole": earlier}, "activity_2026": "2026-01-01",
        })
        before = list(self.db.member_profiles.find().sort("_id"))
        with patch.object(legacy_sync, "listed_ids", return_value=[]):
            preview = legacy_sync.sync_2026(simulate=True, now=now)
            self.assertEqual(preview, legacy_sync.SyncResult(eligible=6746, existing=17, pending=6729))
            self.assertEqual(list(self.db.member_profiles.find().sort("_id")), before)
            result = legacy_sync.sync_2026(now=now)
            self.assertEqual(result, legacy_sync.SyncResult(eligible=6746, existing=17, granted=6729))
            again = legacy_sync.sync_2026(now=now + timedelta(hours=1))
            self.assertEqual(again, legacy_sync.SyncResult(eligible=6746, existing=6746))
        self.assertEqual(self.db.member_profiles.count_documents({f"earned.{badge}": {"$exists": True}}), 6746)
        for original in before:
            if original["_id"] == key:
                original["earned"][badge] = now.replace(tzinfo=None)
            self.assertEqual(self.db.member_profiles.find_one({"_id": original["_id"]}), original)
        created = self.db.member_profiles.find_one({"_id": f"{self.server}:6746"})
        self.assertEqual(created, {"_id": f"{self.server}:6746", "guild_id": str(self.server),
                                   "user_id": "6746", "earned": {badge: now.replace(tzinfo=None)}})
        self.assertNotIn(badge, self.read(6746)["newly_unlocked"])

    def test_sync_2026_sources_scope_bot_exclusion_conflicts_and_month_boundaries(self):
        now = datetime(2027, 1, 2, tzinfo=timezone.utc)
        end = datetime(2027, 1, 1, 3, tzinfo=timezone.utc)
        last = end - timedelta(seconds=1)
        gid = str(self.server)
        self.db.member_profiles.insert_many([
            {"_id": f"{gid}:1", "active_days": ["2026-01-01"]},
            {"_id": f"{gid}:2", "activity_2026": "2026-12-31"},
            {"_id": f"{gid}:90", "user_id": "3", "activity_2026": "2026-10-10"},
            {"_id": f"{gid}:91", "earned": {legacy_sync.BADGE: "invalid"}},
            {"_id": "999:92", "activity_2026": "2026-04-01"},
        ])
        daily = {"key": "2026-03-07", "value": 9}
        self.db.voice_data.insert_many([
            {"_id": "3", "guild_id": self.server, "stats_daily": daily},
            {"_id": "93", "stats_daily": daily},
            {"_id": "94", "guild_id": "999", "stats_daily": daily},
        ])
        self.db.contador.insert_many([
            {"_id": "4", "stats_daily": daily}, {"_id": "95", "stats_daily": daily, "user_id": "1"},
            {"_id": "96", "stats_daily": daily, "guild_id": "999"},
            {"_id": "97", "stats_daily": {"key": "2027-01-01", "value": 1}},
            {"_id": "98", "stats_daily": daily}, {"_id": "99", "count": 12345},
        ])
        self.db.vip_roles.insert_many([
            {"_id": "5", "guild_id": gid, "inactivity_observed_at": last - timedelta(days=1), "last_activity_at": last},
            {"_id": "100", "guild_id": gid, "inactivity_observed_at": last, "last_activity_at": last},
        ])
        self.db.guild_reward_receipts.insert_many([
            {"_id": f"{gid}:6:message:message:1", "created_at": last},
            {"_id": f"{gid}:6:message:message:2", "created_at": last},
            {"_id": f"{gid}:7:voice:voice:{gid}:7:12.34", "created_at": last},
            {"_id": f"{gid}:101:voice:voice:999:101:12.34", "created_at": last},
            {"_id": f"{gid}:102:message:message:3", "created_at": end},
        ])
        with patch.object(legacy_sync, "listed_ids", return_value=["8", "4", "8", "90", "91", "bad", "0", "01"]) as read:
            result = legacy_sync.sync_2026(now=now, bot_ids={"98"})
        read.assert_called_once_with(2026)
        self.assertEqual(result, legacy_sync.SyncResult(eligible=10, granted=8, conflicts=2))
        actual = {row["_id"] for row in self.db.member_profiles.find({f"earned.{legacy_sync.BADGE}": {"$type": "date"}})}
        self.assertEqual(actual, {f"{gid}:{i}" for i in range(1, 9)})
        self.assertEqual(self.db.member_profiles.find_one({"_id": f"{gid}:91"})["earned"][legacy_sync.BADGE], "invalid")

    @staticmethod
    def triumph(profile, aid):
        return next(badge for badge in profile["triumphs"] if badge["id"] == aid)

    def read(self, uid=2):
        facts = {"guild_id": str(self.server), "data_guild_id": str(self.server),
                 "user_id": str(uid), "server_tag": True}
        with patch.object(profile_service, "listed_years", return_value=set()):
            return profile_service.ProfileService.read_profile(facts, "integration")

    def test_concurrent_idea_registration_and_resubmission_credit_one_author_once(self):
        refs = ["#83", "pr 83", "issue #0083", "https://github.com/viniprati/HatsuTech/pull/83"] * 3
        ready = Barrier(len(refs), timeout=10)

        def submit(i):
            ready.wait()
            return register_idea(i+10, f"Proposta {i}", refs[i], 42)

        with ThreadPoolExecutor(max_workers=len(refs)) as executor:
            results = list(executor.map(submit, range(len(refs))))
        self.assertEqual(sum(r.inserted for r in results), 1)
        self.assertEqual({r.total for r in results}, {1})
        authors = {r.author_id for r in results}
        self.assertEqual(len(authors), 1)
        winner = authors.pop()
        replay = register_idea(999, "Outro autor", "PR #83", 88)
        self.assertFalse(replay.inserted)
        self.assertEqual((replay.author_id, replay.reference, replay.total), (winner, "#83", 1))
        self.assertEqual({r.title for r in [*results, replay]}, {f"Proposta {winner-10}"})
        self.assertEqual(self.db.profile_ideas.count_documents({}), 1)
        saved = self.db.profile_ideas.find_one()
        self.assertEqual(saved["confirmed_by"], "42")
        self.assertEqual(saved["title"], f"Proposta {winner-10}")
        self.assertEqual(self.read(winner)["special"][0]["level"], "Bronze")
        self.assertFalse(self.read(999)["special"][0]["unlocked"])

    def test_ideas_without_reference_use_the_author_and_title_and_keep_prior_credit(self):
        first = register_idea(2, "Filtro do Café", None, 41)
        self.assertTrue(first.inserted)
        self.assertIsNone(first.reference)
        for ref in (None, "   ", "#83"):
            retry = register_idea(2, "  filtro  DO CAFE ", ref, 42)
            self.assertFalse(retry.inserted)
            self.assertEqual((retry.title, retry.reference, retry.total), ("Filtro do Café", None, 1))
        self.assertTrue(register_idea(3, "Filtro do Café", None, 41).inserted)
        self.assertTrue(register_idea(2, "Temas do perfil", "#28", 41).inserted)
        existing = register_idea(2, "Temas do perfil", None, 42)
        self.assertFalse(existing.inserted)
        self.assertEqual((existing.reference, existing.total), ("#28", 2))
        self.assertEqual(register_idea(2, "Ranking de voz", None, 42).total, 3)
        self.assertEqual(self.read(2)["special"][0]["level"], "Prata")
        self.assertEqual(self.read(3)["special"][0]["current"], 1)

    def test_simultaneous_idea_retries_with_optional_reference(self):
        for uid, refs in ((2, [None] * 12), (3, [None, "#44"] * 6)):
            ready = Barrier(len(refs), timeout=10)

            def submit(i):
                ready.wait()
                return register_idea(uid, ("Prévia do café", "PREVIA DO CAFE")[i % 2], refs[i], 41 + i)

            with ThreadPoolExecutor(max_workers=len(refs)) as executor:
                results = list(executor.map(submit, range(len(refs))))
            self.assertEqual(sum(r.inserted for r in results), 1)
            self.assertEqual({r.total for r in results}, {1})
            self.assertEqual(self.db.profile_ideas.count_documents({"author_id": str(uid)}), 1)

    def test_idea_levels_use_only_staff_confirmations_and_preserve_saved_id(self):
        uid = 2
        key = f"{self.server}:{uid}"
        self.db.profile_ideas.insert_many([
            {"guild_id": str(self.server), "author_id": "2", "status": "pending"},
            {"guild_id": "elsewhere", "author_id": "2", "status": "approved_implemented"},
        ])
        self.assertEqual(self.read()["special"][0]["current"], 0)
        first = None
        for index in range(1, 11):
            ref = f"id:CAFE-{index}"
            first_receipt = register_idea(uid, "Título", ref, 77)
            self.assertTrue(first_receipt.inserted)
            self.assertEqual(first_receipt.total, index)
            retry = register_idea(uid, "Reenvio", ref.lower().removeprefix("id:"), 77)
            self.assertFalse(retry.inserted)
            self.assertEqual(retry.total, index)
            current = self.read()
            self.assertEqual(current["special"][0]["current"], index)
            when = self.db.member_profiles.find_one({"_id": key})["earned"][IDEALIZADOR]
            if index == 1:
                self.assertIn(IDEALIZADOR, current["newly_unlocked"])
                first = when
                profile_service.ProfileService.save_settings(self.server, uid, {"featured": [IDEALIZADOR]})
            else:
                self.assertEqual(current["featured"], [IDEALIZADOR])
                self.assertNotIn(IDEALIZADOR, current["newly_unlocked"])
                self.assertEqual(when, first)
        self.assertEqual(current["special"][0]["level"], "Diamante")

    def test_beta_snapshot_freezes_on_failure_and_leave_unpins_both_profiles_after_restart(self):
        async def simulate():
            bot = SimpleNamespace(get_guild=lambda _: None)
            user = SimpleNamespace(id=2, bot=False, guild=SimpleNamespace(id=BETA_GUILD_ID),
                                   joined_at=self.now - timedelta(days=89))
            membership = BetaMembership(bot)
            await membership.observe(BETA_GUILD_ID, user, True)
            self.assertEqual(self.db.profile_beta.count_documents({}), 0)
            state = await membership.resolve(2, member=user)
            self.assertEqual(state.days, 89)
            for gid in (self.server, BETA_GUILD_ID):
                profile_service.ProfileService.save_settings(gid, 2, {"featured": ["primeiro_gole", BETA, IDEALIZADOR]})
            last = await BetaMembership(bot).resolve(2)
            self.assertTrue(last.stale)
            self.assertEqual(last.days, 89)
            facts = {"guild_id": str(self.server), "data_guild_id": str(self.server),
                     "user_id": "2", "beta": last}
            profile = profile_service.ProfileService.read_profile(facts, "test")
            self.assertIn(BETA, profile["featured"])
            self.assertEqual(profile["special"][1]["level"], "Prata")
            await BetaMembership(bot).observe(BETA_GUILD_ID, user, False)
            self.assertIs((await BetaMembership(bot).resolve(2)).present, False)
            for gid in (self.server, BETA_GUILD_ID):
                saved = self.db.member_profiles.find_one({"_id": f"{gid}:2"})
                self.assertNotIn(BETA, saved.get("earned", {}))
                self.assertEqual(saved["featured"], ["primeiro_gole", IDEALIZADOR])
            user.joined_at = self.now
            await membership.observe(BETA_GUILD_ID, user, True)
            new_stay = await BetaMembership(bot).resolve(2)
            self.assertEqual(new_stay.days, 0)
            self.assertFalse(new_stay.eligible)

        with patch.object(profile_service, "listed_years", return_value=set()):
            asyncio.run(simulate())

    def test_offline_return_resets_beta_even_if_new_stay_already_qualifies(self):
        async def simulate():
            user = SimpleNamespace(id=2, bot=False, guild=SimpleNamespace(id=BETA_GUILD_ID),
                                   joined_at=self.now - timedelta(days=240))
            bot = SimpleNamespace(get_guild=lambda _: None)
            self.assertEqual((await BetaMembership(bot).resolve(2, member=user)).days, 240)
            profile_service.ProfileService.save_settings(self.server, 2, {"featured": [BETA]})
            # A restart and another observation of the same stay preserve the pin.
            await BetaMembership(bot).resolve(2, member=user)
            key = {"_id": f"{self.server}:2"}
            self.assertEqual(self.db.member_profiles.find_one(key)["featured"], [BETA])
            user.joined_at = self.now - timedelta(days=12)
            fresh = await BetaMembership(bot).resolve(2, member=user)
            self.assertTrue(fresh.eligible)
            self.assertEqual(fresh.days, 12)
            self.assertEqual(self.db.member_profiles.find_one(key)["featured"], [])
            self.assertEqual((await BetaMembership(bot).resolve(2)).days, 12)

        asyncio.run(simulate())

    def test_beta_promotion_from_cafe_keeps_highlight_and_unknown_member_removes_it(self):
        import discord

        async def simulate():
            joined = self.now - timedelta(days=180)
            guild = SimpleNamespace(id=BETA_GUILD_ID, unavailable=False, fetch_member=AsyncMock())
            guild.fetch_member.return_value = SimpleNamespace(id=2, bot=False, guild=guild, joined_at=joined)
            bot = SimpleNamespace(get_guild=lambda gid: guild if gid == BETA_GUILD_ID else None)
            member = SimpleNamespace(id=2, guild=SimpleNamespace(id=self.server), joined_at=self.now)
            facts = {"guild_id": str(self.server), "data_guild_id": str(self.server), "user_id": "2"}
            self.db.profile_beta.insert_one({
                "_id": f"{BETA_GUILD_ID}:2", "present": True, "joined_at": joined.isoformat(), "days": 179,
            })
            profile_service.ProfileService.save_settings(self.server, 2, {"featured": [BETA]})
            facts["beta"] = await BetaMembership(bot).resolve(2, member=member)
            upgraded = profile_service.ProfileService.read_profile(facts, "promote")
            self.assertEqual(upgraded["special"][1]["level"], "Diamante")
            self.assertEqual(upgraded["featured"], [BETA])
            self.assertEqual(self.db.profile_beta.find_one()["days"], 180)
            guild.fetch_member.side_effect = discord.NotFound(
                SimpleNamespace(status=404, reason="simulated"), {"code": 10007, "message": "Unknown Member"},
            )
            facts["beta"] = await BetaMembership(bot).resolve(2, member=member)
            self.assertFalse(facts["beta"].present)
            self.assertEqual(self.db.member_profiles.find_one({"_id": f"{self.server}:2"})["featured"], [])
            self.assertFalse(self.db.profile_beta.find_one()["present"])

        with patch.object(profile_service, "listed_years", return_value=set()):
            asyncio.run(simulate())

    def test_legacy_rollover_upgrades_one_featured_guardian_without_rewriting_the_award(self):
        member = SimpleNamespace(id=2, guild=SimpleNamespace(id=self.server))
        key = f"{self.server}:2"
        midnight = datetime(2027, 1, 1, 3, tzinfo=timezone.utc)
        before = midnight - timedelta(seconds=1)
        self.db.member_profiles.insert_one({
            "_id": key, "earned": {"legado_do_cafe_2025": before}, "featured": [],
            "active_days": [f"2025-12-0{i}" for i in range(1, 8)],
        })
        with patch.object(profile_service, "datetime") as clock:
            clock.now.return_value = before
            asyncio.run(profile_service.ProfileService().record_activity(member, before))
            first = self.read()
            self.assertEqual(self.triumph(first, "guardiao_do_legado")["level"], 1)
            selected = ["guardiao_do_legado", "legado_do_cafe_2026"]
            profile_service.ProfileService.save_settings(self.server, 2, {"featured": selected})
            clock.now.return_value = midnight
            self.assertEqual(self.triumph(self.read(), "guardiao_do_legado")["level"], 1)
            for _ in range(2):
                asyncio.run(profile_service.ProfileService().record_activity(member, midnight))
            upgraded = self.read()
            self.assertEqual(upgraded["newly_unlocked"], ["legado_do_cafe_2027"])
            self.assertEqual(self.triumph(upgraded, "guardiao_do_legado")["level"], 2)
            self.assertEqual(upgraded["featured"], selected)
            self.assertFalse(self.read()["newly_unlocked"])
        stored = self.db.member_profiles.find_one({"_id": key})
        self.assertEqual(stored["activity_2026"], "2026-12-31")
        self.assertEqual(stored["activity_2027"], "2027-01-01")
        self.assertEqual(stored["earned"]["guardiao_do_legado"].replace(tzinfo=timezone.utc), before)
        self.assertNotIn("guardiao_do_legado_2", stored["earned"])

    def test_existing_collection_grants_guardian_and_master_once_without_resetting_highlights(self):
        key = f"{self.server}:2"
        featured = ["triplice_coroa", "legado_do_cafe_2025", "legado_do_cafe_2026"]
        self.db.member_profiles.insert_one({
            "_id": key, "earned": dict.fromkeys([*BARISTA_IDS, *featured], self.now), "featured": featured,
        })
        first = self.read()
        self.assertCountEqual(first["newly_unlocked"], ["barista_mestre", "guardiao_do_legado"])
        saved = self.db.member_profiles.find_one({"_id": key})["earned"]
        self.assertEqual(set(saved), {*BARISTA_IDS, *featured, *first["newly_unlocked"]})
        self.assertEqual(first["featured"], featured)
        updated = ["guardiao_do_legado", "barista_mestre", "triplice_coroa"]
        self.assertTrue(profile_service.ProfileService.save_settings(self.server, 2, {"featured": updated}))
        again = self.read()
        self.assertFalse(again["newly_unlocked"])
        self.assertEqual(again["featured"], updated)
        self.assertEqual(self.db.member_profiles.find_one({"_id": key})["earned"], saved)

    def test_earned_treasure_and_master_on_return_without_recounting_xp_or_purchases(self):
        self.user(1, essencia=5000)
        self.user(2, essencia=5000)
        team = self.team([{"user_id": 1}, {"user_id": 2, "xp": 9999}])
        target = team["_id"]
        key = f"{self.server}:2"
        self.db.member_profiles.insert_one({
            "_id": key, "earned": dict.fromkeys(BARISTA_IDS - {"tesouro_da_guilda"}, self.now),
            "featured": ["primeiro_gole"],
        })
        for _ in range(2):
            finance.donate_slot_essence(self.server, 2, 1000, "d1")
            finance.donate_slot_essence(self.server, 2, 1500, "d2")
            slot_upgrades.buy_slot("guild", self.server, 1, target, 0, "first")
        self.assertFalse(membership.remove_member(target, 2, leader_id=3))
        self.assertTrue(membership.remove_member(target, 2))
        self.assertFalse(membership.remove_member(target, 2))
        self.assertEqual(self.db.guild_contributions.find_one()["xp"], 9999)
        goal = self.read()["achievements"][-2]
        self.assertEqual((goal["current"], goal["secondary"]), (9999, 1))
        slot_upgrades.buy_slot("guild", self.server, 1, target, 1, "next")
        finance.join_guild(self.server, target, 2, self.db.guilds.find_one()["members"], {1})
        for _ in range(2):
            finance.credit_activity(self.cog, self.server, 2, "message", 1, 0, "message:42")
        result = self.read()
        self.assertEqual(result["achievements"][-2]["current"], 10000)
        regular = [aid for aid in result["newly_unlocked"] if not aid.startswith("legado_")]
        self.assertEqual(regular, ["tesouro_da_guilda", "barista_mestre"])
        self.assertEqual(result["featured"], ["primeiro_gole"])
        earned = self.db.member_profiles.find_one({"_id": key})["earned"]
        self.assertTrue(membership.remove_member(target, 2, leader_id=1))
        self.assertEqual(self.db.guild_contributions.find_one({"user_id": "2"})["xp"], 10000)
        self.assertFalse(self.read()["newly_unlocked"])
        self.assertEqual(earned, self.db.member_profiles.find_one({"_id": key})["earned"])

    def test_manual_final_concurrent_replays_ties_and_mode_conflict(self):
        contenders = [2, 3] * 6
        ready = Barrier(len(contenders), timeout=10)

        def submit(index):
            ready.wait()
            title = ("  Copa  do Café 2026 ", "COPA DO CAFE 2026")[index % 2]
            return register_manual_win(contenders[index], title, "config", 50 + index)

        with ThreadPoolExecutor(max_workers=len(contenders)) as executor:
            receipts = list(executor.map(submit, range(len(contenders))))
        self.assertEqual(sum(r.added for r in receipts), 2)
        self.assertTrue(all(r.awarded for r in receipts))
        self.assertEqual(self.db.profile_finals.count_documents({}), 1)
        final = self.db.profile_finals.find_one()
        self.assertCountEqual(final["winners"], ["2", "3"])
        self.assertEqual(set(final["confirmations"]), {"2", "3"})
        for uid in (2, 3):
            goal = self.triumph(self.read(uid), "triplice_coroa")
            self.assertEqual((goal["current"], goal["secondary"]), (1, 1))
        self.assertFalse(register_manual_win(2, "Copa do Café 2026", "config", 99).added)
        with self.assertRaises(ValueError):
            register_manual_win(4, "Copa do Café 2026", "config2", 99)
        self.assertEqual(self.db.profile_finals.find_one(), final)
        self.assertIsNone(self.db.member_profiles.find_one({"_id": f"{self.server}:4"}))

    def test_manual_final_shares_real_progress_preserves_first_award_and_active_score(self):
        profile_service.ProfileService.save_settings(self.server, 2, {"featured": ["primeiro_gole"]})
        key = {"_id": f"{self.server}:2"}
        query = {"_id": "config", "active": True}
        event = {**query, "edition_id": "auto", "current_scores": {"2": 10}}
        self.db.evento_data.insert_one(event.copy())
        self.assertTrue(register_manual_win(2, "Natal 2025", "config", 41).added)
        self.assertEqual(self.db.evento_data.find_one(), event)
        first = self.db.member_profiles.find_one(key)["earned"]["campeao_de_eventos"]
        self.assertTrue(close_event(database.event_col, query, self.server))
        self.assertFalse(self.triumph(self.read(), "triplice_coroa")["unlocked"])
        self.assertTrue(register_manual_win(2, "Natal 2026", "config2", 42).added)
        current = self.read()
        triple = self.triumph(current, "triplice_coroa")
        self.assertEqual((triple["current"], triple["secondary"]), (3, 2))
        self.assertIn("triplice_coroa", current["newly_unlocked"])
        self.assertNotIn("triplice_coroa", self.read()["newly_unlocked"])
        saved = self.db.member_profiles.find_one(key)
        self.assertEqual(saved["earned"]["campeao_de_eventos"], first)
        self.assertEqual(saved["featured"], ["primeiro_gole"])

    def test_manual_final_recovers_from_interrupted_profile_write(self):
        with patch("cogs.ranks.event_final.save_event_champion", return_value=False):
            receipt = register_manual_win(2, "Torneio 2026", "config", 41)
        self.assertFalse(receipt.awarded)
        self.assertIn("campeao_de_eventos", self.read()["newly_unlocked"])
        self.assertNotIn("campeao_de_eventos", self.read()["newly_unlocked"])
        self.assertEqual(self.triumph(self.read(), "triplice_coroa")["current"], 1)

    def test_event_finals_stable_across_replay_and_overwrite(self):
        events = database.event_col
        for config, edition in (("config", "a"), ("config", "b"), ("config2", "c")):
            query = {"_id": config, "active": True}
            events.update_one({"_id": config}, {"$set": {
                "active": True, "edition_id": edition, "current_scores": {"2": 5, "8": 5, "9": 3},
            }}, upsert=True)
            self.assertEqual(close_event(events, query, self.server)["last_event_id"], edition)
            self.assertIsNone(close_event(events, query, self.server))
        self.assertEqual(self.db.profile_finals.count_documents({}), 3)
        self.assertEqual(self.db.profile_finals.count_documents({"winners": "8"}), 3)
        self.assertEqual(self.db.profile_finals.count_documents({"winners": "9"}), 0)
        goal = self.triumph(self.read(), "triplice_coroa")
        self.assertEqual((goal["current"], goal["secondary"]), (3, 2))
        self.assertTrue(goal["unlocked"])
        self.assertNotIn("triplice_coroa", self.read()["newly_unlocked"])

    def test_chat_podium_frozen_before_reset_and_identical_to_monthly_rank(self):
        with patch.object(database, "_indexes_initialized", False):
            database._initialize_indexes()
            self.assertTrue(database._indexes_initialized)
        guild = SimpleNamespace(id=self.server, get_member=lambda uid: (
            None if uid == 9 else SimpleNamespace(id=uid, bot=uid == 8)))
        for uid, score in [(9, 99), (8, 88), (4, 7), (3, 7), (1, 10), (2, 8)]:
            self.db.contador.insert_one({"_id": str(uid), "stats_monthly": {"key": "2025-12", "value": score}})
        self.assertEqual([m.id for m, _ in monthly_leaders(guild, "2025-12")], [1, 2, 3, 4])
        self.assertTrue(close_previous_month(guild, "2025-12"))
        self.assertIsNone(self.db.profile_finals.find_one())
        self.assertTrue(close_previous_month(guild, "2026-01"))
        self.assertTrue(close_previous_month(guild, "2026-01"))
        self.assertEqual(self.db.profile_finals.find_one()["winners"], ["1", "2", "3"])
        keys = {"day": "2026-01-01", "week": "2026-00", "month": "2026-01"}
        self.db.contador.update_one({"_id": "2"}, build_update_pipeline("count", keys=keys))
        self.assertTrue(close_previous_month(guild, "2026-01"))
        self.assertEqual(self.db.profile_finals.count_documents({}), 1)
        self.assertEqual(self.triumph(self.read(), "coroa_do_cafe")["current"], 1)
        # Simulate first installation after this month's first reset.
        self.db.profile_finals.delete_many({})
        self.assertTrue(close_previous_month(guild, "2026-01"))
        self.assertIsNone(self.db.profile_finals.find_one())

    def test_presence_survives_restart_local_midnight_and_seven_day_limit(self):
        member = SimpleNamespace(id=2, guild=SimpleNamespace(id=self.server))
        key = f"{self.server}:2"
        self.db.member_profiles.insert_one({"_id": key, "active_days": [f"2025-12-0{i}" for i in range(1, 8)]})

        async def record():
            start = datetime(2026, 2, 1, 2, tzinfo=timezone.utc)
            for hours in (0, 1, 1, 25, 49):
                # Independent services simulate a missed in-memory cache after restart.
                await profile_service.ProfileService().record_activity(member, start+timedelta(hours=hours))

        asyncio.run(record())
        profile = self.db.member_profiles.find_one({"_id": key})
        self.assertEqual(len(profile["active_days"]), 7)
        self.assertEqual(profile["activity_2026"], "2026-01-31")
        self.assertEqual(sorted(day for day in profile["presence_days"] if day.startswith("2026")),
                         ["2026-01-31", "2026-02-01", "2026-02-02"])

    def test_import_retained_lobby_and_scoped_voice_dates_once(self):
        instant = datetime(2026, 12, 15, 1, tzinfo=timezone.utc)
        self.db.contador.insert_one({"_id": "2", "stats_daily": {"key": "2026-12-03", "value": 1}})
        for server, day in ((self.server, 0), (123, 1)):
            self.db.guild_reward_receipts.insert_one({
                "_id": f"{self.server}:2:voice:voice:{server}:2:55",
                "created_at": instant-timedelta(days=day),
            })
        with patch.object(profile_service, "datetime") as clock:
            clock.now.return_value = instant
            self.assertEqual(self.triumph(self.read(), "casa_sempre_aberta")["secondary"], 2)
            self.db.guild_reward_receipts.delete_many({})
            self.assertEqual(self.triumph(self.read(), "casa_sempre_aberta")["current"], 1)
        self.assertEqual(sorted(self.db.member_profiles.find_one()["presence_import"]),
                         ["2026-12-03", "2026-12-14"])
