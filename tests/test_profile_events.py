import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord

os.environ["MONGO_URI"] = ""

from cogs.ranks.cog import RankSystem
from cogs.ranks.commands import campeao_evento_command as champion
from cogs.ranks.commands import evento_encerrar_command as first
from cogs.ranks.commands import evento2_encerrar_command as second
from cogs.ranks.event_final import ManualWin, manual_edition, register_manual_win
from cogs.engagement import profile_service
from main import SecurityBot
from utils import FULL_ACCESS_ROLE_ID


class ManualChampionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.guild = SimpleNamespace(id=profile_service.MAIN_GUILD_ID)
        self.it = SimpleNamespace(
            guild=self.guild, user=SimpleNamespace(id=41, bot=False, guild_permissions=SimpleNamespace(administrator=False)),
            response=SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock()), edit_original_response=AsyncMock(),
        )
        self.member = MagicMock(spec=discord.Member)
        self.member.id, self.member.guild, self.member.bot = 77, self.guild, False
        self.enterContext(patch.object(champion, "ADMIN_AUDIT_DM_USER_IDS", (41, 42)))

    async def test_two_authorized_accounts_default_lobby_and_selected_second_mode(self):
        cmd = RankSystem.campeao_evento
        self.assertTrue(cmd.guild_only)
        self.assertEqual([(p.name, p.required) for p in cmd.parameters],
                         [("membro", True), ("evento", True), ("modalidade", False)])
        for actor, choice, mode in ((41, None, "config"), (42, cmd.parameters[-1].choices[1], "config2")):
            self.it.user.id = actor
            title = "Torneio 2026 @everyone"
            with patch.object(champion, "register_manual_win", return_value=ManualWin(title, True, True)) as write:
                await cmd.callback(None, self.it, self.member, title, choice)
                write.assert_called_once_with(77, title, mode, actor)
            self.assertTrue(self.it.response.defer.call_args.kwargs["ephemeral"])
            args = self.it.edit_original_response.call_args.kwargs
            for phrase in ("<@77>", "Torneio 2026", "Campeão de Eventos", "Tríplice Coroa",
                           "Lobby" if mode == "config" else "Evento 2"):
                self.assertIn(phrase, args["content"])
            self.assertNotIn("@everyone", args["content"])
            self.assertFalse(args["allowed_mentions"].users)

    async def test_events_role_grants_manual_credit_only_while_the_caller_has_it(self):
        role = SimpleNamespace(id=1275958325665599571, name="Equipe de Eventos")
        self.it.user.id = 99
        self.it.user.roles = [SimpleNamespace(id=1), role]
        with patch.object(champion, "register_manual_win", return_value=ManualWin("Final", True, True)) as write:
            await RankSystem.campeao_evento.callback(None, self.it, self.member, "Final")
            write.assert_called_once_with(77, "Final", "config", 99)
            self.assertTrue(self.it.response.defer.call_args.kwargs["ephemeral"])

            # Neither a same-named role nor the winner's roles authorize the caller.
            self.it.user.roles = [SimpleNamespace(id=FULL_ACCESS_ROLE_ID, name=role.name)]
            self.member.roles = [role]
            self.it.user.guild_permissions.administrator = True
            await RankSystem.campeao_evento.callback(None, self.it, self.member, "Outra final")
            self.assertEqual(write.call_count, 1)
            self.assertTrue(self.it.response.send_message.call_args.kwargs["ephemeral"])

    async def test_events_role_does_not_allow_bots_or_other_servers(self):
        self.it.user.id = 99
        self.it.user.roles = [SimpleNamespace(id=1275958325665599571)]
        with patch.object(champion, "register_manual_win") as write:
            for guild, bot in ((self.guild, True), (SimpleNamespace(id=123), False)):
                self.it.guild = self.member.guild = guild
                self.it.user.bot = bot
                await RankSystem.campeao_evento.callback(None, self.it, self.member, "Final")
                self.assertTrue(self.it.response.send_message.call_args.kwargs["ephemeral"])
            write.assert_not_called()

    async def test_unauthorized_admin_bots_dm_and_foreign_members_or_guilds_cannot_write(self):
        other = SimpleNamespace(id=123)
        self.it.user.guild_permissions.administrator = True
        with patch.object(champion, "register_manual_win") as write:
            for actor, guild, target_guild, bot in (
                (99, self.guild, self.guild, False), (41, None, self.guild, False),
                (41, other, other, False), (41, self.guild, other, False), (41, self.guild, self.guild, True),
            ):
                self.it.user.id, self.it.guild = actor, guild
                self.member.guild, self.member.bot = target_guild, bot
                await RankSystem.campeao_evento.callback(None, self.it, self.member, "Torneio")
                self.assertTrue(self.it.response.send_message.call_args.kwargs["ephemeral"])
            write.assert_not_called()
            self.it.response.defer.assert_not_awaited()

    async def test_private_feedback_for_replay_and_failed_writes(self):
        for receipt, phrase in (
            (ManualWin("Final", False, True), "Nenhuma vitória extra"),
            (ManualWin("Final", True, False), "Não consegui confirmar a insígnia"),
            (None, "Não consegui confirmar a vitória"),
        ):
            with patch.object(champion, "register_manual_win", return_value=receipt):
                await champion.execute(self.it, self.member, "Final", "config")
            self.assertTrue(self.it.response.defer.call_args.kwargs["ephemeral"])
            self.assertIn(phrase, self.it.edit_original_response.call_args.kwargs["content"])

    def test_manual_identity_normalizes_names_and_rejects_invalid_values_before_db(self):
        self.assertEqual(manual_edition("  Café  de   Natal 2026 ")[1], manual_edition("CAFE DE NATAL 2026")[1])
        self.assertNotEqual(manual_edition("Café 2025")[1], manual_edition("Café 2026")[1])
        with patch("cogs.ranks.event_final.profile_finals_col") as archive, \
             patch("cogs.ranks.event_final.save_event_champion") as award:
            for title in ("   ", "12345", "abc\u202e", "x" * 101):
                with self.assertRaises(ValueError):
                    register_manual_win(2, title, "config", 41)
            with self.assertRaises(ValueError):
                register_manual_win(2, "Torneio", "chat_month", 41)
            archive.update_one.assert_not_called()
            archive.update_one.return_value.acknowledged = False
            self.assertIsNone(register_manual_win(2, "Torneio", "config", 41))
            award.assert_not_called()


class EventArchiveTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.finals = self.enterContext(patch("cogs.ranks.event_final.profile_finals_col"))

    async def test_manual_close_uses_atomic_persisted_scores_and_preserves_winners(self):
        guild = SimpleNamespace(id=profile_service.MAIN_GUILD_ID)
        for module, config in ((first, "config"), (second, "config2")):
            with self.subTest(config=config):
                collection = MagicMock()
                collection.find_one.return_value = {"_id": config, "edition_id": "123"}
                closed = {"_id": config, "last_event_id": "123", "channel_id": 55, "last_event_scores": {"42": 100}}
                collection.find_one_and_update.return_value = closed
                it = SimpleNamespace(guild=guild, response=SimpleNamespace(defer=AsyncMock()), edit_original_response=AsyncMock())
                cog = SimpleNamespace(bot=SimpleNamespace(event_cache={55: {}}))
                with patch.object(module, "event_col", collection), patch.object(module, "ensure_db_online", AsyncMock(return_value=True)), patch.object(profile_service, "record_event_achievements", AsyncMock()) as award:
                    await module.execute(cog, it)
                query, pipeline = collection.find_one_and_update.call_args.args
                self.assertEqual(query, {"_id": config, "active": True, "edition_id": "123"})
                self.assertEqual(self.finals.update_one.call_args.args[0]["_id"], f"{guild.id}:{config}:123")
                self.assertEqual(pipeline[0]["$set"]["last_event_scores"], {"$ifNull": ["$current_scores", {}]})
                award.assert_awaited_once_with(guild, {"42": 100}, source="evento_encerrar" if module is first else "evento2_encerrar")
                self.assertIn("Evento", it.edit_original_response.call_args.kwargs["content"])

    async def test_expiry_does_not_award_stale_routing_cache_winners(self):
        guild = SimpleNamespace(id=profile_service.MAIN_GUILD_ID)
        message = SimpleNamespace(content="uma mensagem válida", channel=SimpleNamespace(id=55), author=SimpleNamespace(id=42), guild=guild)
        bot = SimpleNamespace(event_cooldown={}, last_event_check=100,
            event_cache={55: {"_id": "config", "active": True, "end_time": 99, "current_scores": {"old": 100}}}, spam_system=None)
        collection = MagicMock()
        collection.find_one.return_value = {"_id": "config", "edition_id": "44"}
        collection.find_one_and_update.return_value = {
            "_id": "config", "last_event_id": "44", "last_event_scores": {"42": 200},
        }
        with patch("main.time.time", return_value=100), patch("main.event_col", collection), patch.object(profile_service, "record_event_achievements", AsyncMock()) as award:
            await SecurityBot.process_event_message(bot, message)
        award.assert_awaited_once_with(guild, {"42": 200}, source="event_expiry")
        query = collection.find_one_and_update.call_args.args[0]
        self.assertEqual(query["end_time"], {"$gt": 0, "$lte": 100})
        self.assertNotIn(55, bot.event_cache)

    async def test_failed_close_never_awards(self):
        it = SimpleNamespace(guild=SimpleNamespace(id=profile_service.MAIN_GUILD_ID), response=SimpleNamespace(defer=AsyncMock()), edit_original_response=AsyncMock())
        collection = MagicMock()
        collection.find_one.return_value = {"_id": "config"}
        collection.find_one_and_update.return_value = None
        with patch.object(first, "event_col", collection), patch.object(first, "ensure_db_online", AsyncMock(return_value=True)), patch.object(profile_service, "record_event_achievements", AsyncMock()) as award:
            await first.execute(SimpleNamespace(), it)
        award.assert_not_awaited()
        self.assertIn("Não foi possível", it.edit_original_response.call_args.kwargs["content"])
