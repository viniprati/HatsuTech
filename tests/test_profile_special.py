"""Special recognition rules, staff registration and test-guild membership."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord

os.environ["MONGO_URI"] = ""

from cogs.engagement import profile_beta, profile_ideas
from cogs.engagement.cog import Engagement
from cogs.engagement.commands import perfil_command as panel, registrar_ideia_command as register
from cogs.engagement.profile_beta import BETA_GUILD_ID, BetaMembership
from cogs.engagement.profile_progress import BARISTA_IDS
from cogs.engagement.profile_renderer import badge_png, profile_description, render_profile
from cogs.engagement.profile_rules import MAIN_GUILD_ID, build_profile
from cogs.engagement.profile_special import BETA, IDEALIZADOR
from scripts.preview_profile import sample_profile
from utils import FULL_ACCESS_ROLE_ID


def profile(count, member=False, *, stored=None, stale=False):
    facts = {"guild_id": MAIN_GUILD_ID, "user_id": "42", "beta_member": member, "beta_stale": stale}
    return build_profile(facts, idea_count=count, profile_doc=stored or {"featured": [IDEALIZADOR, BETA]})


def interaction():
    return SimpleNamespace(
        guild=SimpleNamespace(id=int(MAIN_GUILD_ID)), guild_id=int(MAIN_GUILD_ID),
        user=SimpleNamespace(id=42, bot=False, roles=[], guild_permissions=SimpleNamespace(administrator=True)),
        response=SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock(), send_modal=AsyncMock()),
        edit_original_response=AsyncMock(),
    )


class RecognitionTests(unittest.IsolatedAsyncioTestCase):
    def test_idea_thresholds_keep_the_same_preference_and_progress(self):
        art = set()
        for total, level, detail in (
            (0, None, "Falta 1 ideia para Bronze"), (1, "Bronze", "Faltam 2 ideias para Prata"),
            (2, "Bronze", "Falta 1 ideia para Prata"), (3, "Prata", "Faltam 2 ideias para Ouro"),
            (4, "Prata", "Falta 1 ideia para Ouro"), (5, "Ouro", "Faltam 5 ideias para Diamante"),
            (9, "Ouro", "Falta 1 ideia para Diamante"), (10, "Diamante", "Nível máximo"),
            (15, "Diamante", "Nível máximo"),
        ):
            with self.subTest(total=total):
                p = profile(total)
                idea = p["special"][0]
                self.assertEqual(idea["id"], IDEALIZADOR)
                self.assertEqual(idea["level"], level)
                self.assertIn(detail, panel.badge_status(idea, p["featured"])[1])
                self.assertEqual(p["featured"], [IDEALIZADOR] if level else [])
                if level:
                    self.assertIn(level, profile_description(p))
                    art.add(idea["art"])
        self.assertEqual(len(art), 4)

    def test_hidden_recognitions_cannot_leak_or_advance_master(self):
        hidden = {"featured": []}
        before = profile(0, False, stored=hidden)
        after = profile(10, True, stored=hidden)
        self.assertEqual(before["achievements"], after["achievements"])
        self.assertEqual(profile_description(before), profile_description(after))
        self.assertEqual(render_profile(before), render_profile(after))
        self.assertIn("0 de 15", profile_description(after))
        self.assertFalse({IDEALIZADOR, BETA} & BARISTA_IDS)
        self.assertNotIn(BETA, after["newly_unlocked"])
        self.assertNotIn(BETA, panel._unlocked(profile(0, False, stored={
            "earned": {BETA: "2026-12-16"}, "featured": [BETA],
        })))

    async def test_current_level_in_text_and_image_with_legacy_and_full_catalog(self):
        p = sample_profile(case="full", legacy=True, ideas=4, beta=True)
        self.assertEqual(len(panel.collection_pages(p)), 2)
        self.assertIn("15 de 15", profile_description(p))
        for artwork in (True, False):
            view = panel.collection_view(p, artwork, page=1)
            self.assertLessEqual(view.total_children_count, 40)
            self.assertLessEqual(view.content_length(), 4000)
            text = "\n".join(c.content for c in view.walk_children() if isinstance(c, discord.ui.TextDisplay))
            for phrase in ("Reconhecimentos especiais", "Idealizador da Hatsu · Prata",
                           "Falta 1 ideia para Ouro", "Beta Tester", "Legado do Café"):
                self.assertIn(phrase, text)
            self.assertNotIn(str(BETA_GUILD_ID), text)
        files = {f.filename: f.fp.getvalue() for f in panel._collection_files(p, 1)}
        self.assertEqual(len(files), 9)
        self.assertEqual(files[f"{IDEALIZADOR}.png"], badge_png(f"{IDEALIZADOR}_prata", "featured"))
        self.assertEqual(files[f"{BETA}.png"], badge_png(BETA, "featured"))
        modal = panel.FeaturedModal(panel.ProfileView(None, 42, int(MAIN_GUILD_ID), p))
        self.assertEqual(len(modal.names), 19)
        self.assertEqual(modal.select.max_values, 3)
        self.assertEqual([item.value for item in modal.select.options if item.default], p["featured"])
        self.assertIn("Prata", modal.names[IDEALIZADOR])

    async def test_open_panel_and_modal_refresh_after_departure_and_return(self):
        it = interaction()
        beta = SimpleNamespace(recent={}, resolve=AsyncMock(return_value=(False, False)))
        service = SimpleNamespace(save_settings=MagicMock(return_value=True))
        cog = SimpleNamespace(profiles=service, beta=beta)
        view = panel.ProfileView(cog, 42, it.guild_id, profile(3, True))
        modal = panel.FeaturedModal(view)
        modal.select._handle_submit(it, {"values": [IDEALIZADOR, BETA]}, {})
        beta.recent[42] = False
        await modal.on_submit(it)
        service.save_settings.assert_not_called()
        self.assertIn("Nada foi salvo", it.edit_original_response.call_args.kwargs["content"])
        await view.feature.callback(it)
        self.assertNotIn(BETA, it.response.send_modal.call_args.args[0].names)
        beta.recent[42] = True
        await view.feature.callback(it)
        renewed = it.response.send_modal.call_args.args[0]
        self.assertIn(BETA, renewed.names)
        beta.resolve.return_value = (True, True)
        renewed.select._handle_submit(it, {"values": [BETA, IDEALIZADOR]}, {})
        await renewed.on_submit(it)
        service.save_settings.assert_called_once_with(it.guild_id, 42, {"featured": [BETA, IDEALIZADOR]})


class StaffIdeaTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.it = interaction()
        self.author = MagicMock(spec=discord.Member)
        self.author.id, self.author.bot, self.author.guild = 99, False, self.it.guild

    def test_reference_aliases_and_validation(self):
        for ref in ("83", " #83 ", "Issue #0083", "PR 83", "pr#83", "https://github.com/viniprati/HatsuTech/pull/83",
                    "https://github.com/viniprati/hatsutech/issues/83/"):
            self.assertEqual(profile_ideas.canonical_reference(ref), "#83")
        self.assertEqual(profile_ideas.canonical_reference("ID: Cafe-04"), "id:cafe-04")
        for ref in ("", "#0", "id:", "https://github.com/other/repo/issues/83", "@everyone", "PR #83 test"):
            with self.assertRaises(ValueError):
                profile_ideas.canonical_reference(ref)

    async def test_restricted_decorator_and_denial_before_write(self):
        command = Engagement.registrar_ideia
        self.assertTrue(command.guild_only)
        self.assertTrue(command.checks)
        self.it.user.guild_permissions.administrator = False
        self.it.channel = SimpleNamespace(permissions_for=lambda _: self.it.user.guild_permissions)
        with self.assertRaises(discord.app_commands.MissingPermissions):
            await command.checks[0](self.it)
        with patch.object(register, "register_idea") as write:
            await command.callback(None, self.it, self.author, "Título", "#12", True)
            write.assert_not_called()
        self.assertTrue(self.it.response.send_message.call_args.kwargs["ephemeral"])

    async def test_unconfirmed_foreign_author_bot_and_test_server_are_denied(self):
        with patch.object(register, "register_idea") as write:
            await register.execute(self.it, self.author, "Teste", "#1", False)
            self.author.bot = True
            await register.execute(self.it, self.author, "Teste", "#1", True)
            self.author.bot = False
            self.author.guild = SimpleNamespace(id=BETA_GUILD_ID)
            await register.execute(self.it, self.author, "Teste", "#1", True)
            self.it.guild = self.author.guild
            await register.execute(self.it, self.author, "Teste", "#1", True)
            write.assert_not_called()
        self.assertEqual(self.it.response.send_message.await_count, 4)

    async def test_private_feedback_includes_original_author_on_conflict_and_no_ping(self):
        self.it.user.guild_permissions.administrator = False
        self.it.user.roles = [SimpleNamespace(id=FULL_ACCESS_ROLE_ID)]
        for outcome, phrase in (((True, 99, "#12"), "<@99>"), ((False, 75, "#12"), "<@75>"),
                                (None, "Não consegui confirmar")):
            with patch.object(register, "register_idea", return_value=outcome):
                await register.execute(self.it, self.author, "@everyone", "PR #12", True)
            self.assertTrue(self.it.response.defer.call_args.kwargs["ephemeral"])
            data = self.it.edit_original_response.call_args.kwargs
            self.assertIn(phrase, data["content"])
            if outcome:
                self.assertIn("#12", data["content"])
            self.assertNotIn("@everyone", data["content"])
            self.assertFalse(data["allowed_mentions"].users)


class BetaMembershipTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.col = self.enterContext(patch.object(profile_beta, "profile_beta_col"))
        self.col.find_one.return_value = None
        self.guild = SimpleNamespace(id=BETA_GUILD_ID, unavailable=False, fetch_member=AsyncMock())
        self.user = SimpleNamespace(id=42, bot=False, guild=self.guild)
        self.guild.fetch_member.return_value = self.user
        self.bot = SimpleNamespace(get_guild=MagicMock(return_value=self.guild), user=SimpleNamespace(id=70, bot=True))
        self.beta = BetaMembership(self.bot)

    @staticmethod
    def error(cls, status, code):
        return cls(SimpleNamespace(status=status, reason="simulated"), {"code": code, "message": "test"})

    async def test_present_leave_rejoin_and_known_negative_preserved_during_outage(self):
        self.assertEqual(await self.beta.resolve(42, source_guild=int(MAIN_GUILD_ID)), (True, False))
        self.bot.get_guild.assert_called_once_with(BETA_GUILD_ID)
        self.guild.fetch_member.assert_awaited_once_with(42)
        self.guild.fetch_member.side_effect = self.error(discord.NotFound, 404, 10007)
        absent, stale = await self.beta.resolve(42)
        self.assertEqual((absent, stale), (False, False))
        self.assertEqual(profile(0, absent)["featured"], [])
        self.guild.fetch_member.side_effect = TimeoutError()
        self.assertEqual(await self.beta.resolve(42), (False, True))
        self.guild.fetch_member.side_effect = None
        present, stale = await self.beta.resolve(42)
        self.assertEqual((present, stale), (True, False))
        self.assertEqual(profile(0, present)["featured"], [BETA])

    async def test_temporary_failures_and_unknown_guild_preserve_last_confirmation(self):
        await self.beta.resolve(42)
        self.col.update_one.reset_mock()
        for failure in (self.error(discord.NotFound, 404, 10004), self.error(discord.Forbidden, 403, 50001),
                        self.error(discord.HTTPException, 503, 0), OSError(), TimeoutError()):
            self.guild.fetch_member.side_effect = failure
            self.assertEqual(await self.beta.resolve(42), (True, True))
        self.guild.unavailable = True
        self.assertEqual(await self.beta.resolve(42), (True, True))
        self.bot.get_guild.return_value = None
        self.assertEqual(await self.beta.resolve(42), (True, True))
        self.col.update_one.assert_not_called()
        self.col.find_one.return_value = {"present": True}
        member, stale = await BetaMembership(self.bot).resolve(42)
        p = profile(0, member, stale=stale)
        self.assertEqual(p["featured"], [BETA])
        self.assertIn("última confirmação", panel.badge_status(p["special"][1], p["featured"])[1])

    async def test_no_prior_proof_is_unknown_and_test_interaction_is_positive(self):
        self.bot.get_guild.return_value = None
        self.assertEqual(await self.beta.resolve(42), (None, True))
        p = profile(0, None, stale=True)
        self.assertEqual(panel.badge_status(p["special"][1], []), ("locked", "Dados indisponíveis"))
        self.col.update_one.assert_not_called()
        self.assertEqual(await self.beta.resolve(42, source_guild=BETA_GUILD_ID), (True, False))
        self.guild.fetch_member.assert_not_awaited()

    async def test_rate_limit_keeps_last_confirmation_and_honors_retry_hint(self):
        await self.beta.resolve(42, source_guild=BETA_GUILD_ID)
        self.guild.fetch_member.side_effect = discord.RateLimited(60)
        self.assertEqual(await self.beta.resolve(42), (True, True))
        self.assertEqual(await self.beta.resolve(42), (True, True))
        self.guild.fetch_member.assert_awaited_once_with(42)

    async def test_gateway_does_not_create_roster_or_accept_wrong_guild(self):
        await self.beta.observe(int(MAIN_GUILD_ID), self.user, True)
        self.col.update_one.assert_not_called()
        self.col.update_one.return_value.matched_count = 0
        await self.beta.observe(BETA_GUILD_ID, self.user, True)
        self.assertFalse(self.col.update_one.call_args.kwargs["upsert"])
        self.assertNotIn(42, self.beta.recent)
        await self.beta.resolve(42)
        cog = SimpleNamespace(beta=self.beta)
        await Engagement.on_raw_member_remove(cog, SimpleNamespace(guild_id=BETA_GUILD_ID, user=self.user))
        self.assertFalse(self.beta.recent[42])
        await Engagement.on_member_join(cog, self.user)
        self.assertTrue(self.beta.recent[42])

    async def test_ready_probe_is_private_and_checks_bot_only(self):
        self.bot.user.guild = self.guild
        self.guild.fetch_member.return_value = self.bot.user
        with self.assertLogs(profile_beta.log, level="INFO") as logs:
            await self.beta.check_access()
        self.guild.fetch_member.assert_awaited_once_with(self.bot.user.id)
        self.assertIn("status=available", logs.output[0])
        self.col.update_one.assert_not_called()
        self.bot.get_guild.return_value = None
        with self.assertLogs(profile_beta.log, level="WARNING") as logs:
            await self.beta.check_access()
        self.assertIn("status=unconfirmed", logs.output[0])
