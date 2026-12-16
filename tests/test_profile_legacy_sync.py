"""Private authorization, reporting and recovery for /sync_2026."""
import os
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord

os.environ["MONGO_URI"] = ""

from cogs.engagement import profile_legacy_sync as sync
from cogs.engagement.cog import Engagement
from cogs.engagement.commands import sync_2026_command as command
from database import TransactionUnavailable

NOW = datetime(2026, 12, 16, 16, tzinfo=timezone.utc)


class SyncCommandTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.enterContext(patch.object(command, "ADMIN_AUDIT_DM_USER_IDS", (11, 22)))
        self.run_sync = self.enterContext(patch.object(command, "sync_2026"))
        self.it = SimpleNamespace(
            guild=SimpleNamespace(id=command.MAIN_GUILD_ID, members=[
                SimpleNamespace(id=23, bot=True), SimpleNamespace(id=24, bot=False),
            ]),
            user=SimpleNamespace(id=11, bot=False, guild_permissions=SimpleNamespace(administrator=True)),
            response=SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock()),
            edit_original_response=AsyncMock(),
        )

    async def test_private_command_default_applies_and_optional_preview_never_claims_a_write(self):
        slash = Engagement.sync_2026
        self.assertTrue(slash.guild_only)
        self.assertEqual([(p.name, p.required, p.default) for p in slash.parameters], [("simular", False, False)])
        self.run_sync.return_value = sync.SyncResult(eligible=6746, existing=17, granted=6729)
        await slash.callback(None, self.it)
        self.run_sync.assert_called_once_with(simulate=False, bot_ids={"23"})
        self.it.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
        reply = self.it.edit_original_response.call_args.kwargs
        self.assertFalse(reply["allowed_mentions"].users)
        for label in ("6.746", "17", "6.729", "Novas concessões confirmadas"):
            self.assertIn(label, reply["content"])
        self.it.user.id = 22
        self.it.user.guild_permissions.administrator = False
        self.run_sync.return_value = sync.SyncResult(eligible=20, existing=17, pending=3)
        await slash.callback(None, self.it, True)
        self.run_sync.assert_called_with(simulate=True, bot_ids={"23"})
        reply = self.it.edit_original_response.call_args.kwargs["content"]
        self.assertIn("Nenhum perfil foi alterado", reply)
        self.assertIn("Receberiam a insígnia · **3**", reply)

    async def test_administrator_outside_list_bot_other_guild_and_dm_are_denied(self):
        for uid, bot, guild in ((99, False, command.MAIN_GUILD_ID), (11, True, command.MAIN_GUILD_ID),
                                (22, False, 999), (11, False, None)):
            self.it.user.id, self.it.user.bot = uid, bot
            self.it.guild = SimpleNamespace(id=guild) if guild else None
            await command.execute(self.it)
            self.assertTrue(self.it.response.send_message.call_args.kwargs["ephemeral"])
        self.assertEqual(self.it.response.send_message.await_count, 4)
        self.run_sync.assert_not_called()
        self.it.response.defer.assert_not_called()

    async def test_partial_write_and_discord_error_do_not_expose_private_data(self):
        self.run_sync.return_value = sync.SyncResult(eligible=4, existing=1, granted=1, pending=2, interrupted=True)
        await command.execute(self.it)
        content = self.it.edit_original_response.call_args.kwargs["content"]
        self.assertIn("Totais parciais", content)
        self.assertNotIn("concluído", content)
        self.run_sync.side_effect = TransactionUnavailable("private data")
        await command.execute(self.it)
        content = self.it.edit_original_response.call_args.kwargs["content"]
        self.assertNotIn("private data", content)
        self.assertIn("repetir", content)
        self.it.edit_original_response.side_effect = discord.NotFound(
            SimpleNamespace(status=404, reason="expired"), {"code": 10062, "message": "expired"})
        await command.execute(self.it)
        self.it.response.send_message.assert_not_called()


class SyncSafetyTests(unittest.TestCase):
    def test_partial_scan_followed_by_reconnection_never_starts_writes(self):
        for name in ("profiles_col", "msg_col", "voice_col", "vip_col", "guild_reward_receipts_col"):
            self.enterContext(patch.object(sync, name, MagicMock()))
        with (patch.object(sync, "listed_ids", return_value=["42"]),
              patch.object(sync, "is_db_online", return_value=True),
              patch.object(sync, "get_db_failure_generation", side_effect=[1, 2]),
              patch.object(sync, "run_transaction") as transaction):
            with self.assertRaises(TransactionUnavailable):
                sync.sync_2026(now=NOW)
            transaction.assert_not_called()

    def test_no_overlapping_scans_or_early_awards(self):
        with sync._sync_lock:
            self.assertIsNone(sync.sync_2026(now=NOW))
        with patch.object(sync, "listed_ids") as listed:
            self.assertEqual(sync.sync_2026(now=datetime(2026, 1, 1, 2, 59, tzinfo=timezone.utc)), sync.SyncResult())
            listed.assert_not_called()

    def test_only_confirmed_batches_count_after_interruption(self):
        with (patch.object(sync, "_candidates", return_value={"1", "2", "3"}),
              patch.object(sync, "BATCH_SIZE", 2),
              patch.object(sync, "run_transaction", side_effect=[(1, 1, 0), TransactionUnavailable()])):
            result = sync.sync_2026(now=NOW)
        self.assertEqual(result, sync.SyncResult(eligible=3, existing=1, granted=1, pending=1, interrupted=True))
