"""Special recognition rules, staff registration and test-guild membership."""
import os
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord

os.environ["MONGO_URI"] = ""

from cogs.engagement import profile_beta, profile_ideas
from cogs.engagement.cog import Engagement
from cogs.engagement.commands import perfil_command as panel, ideia_implementada_command as register
from cogs.engagement.profile_beta import BETA_GUILD_ID, BetaMembership, confirmed_stay
from cogs.engagement.profile_progress import BARISTA_IDS
from cogs.engagement.profile_renderer import badge_png, profile_description, render_profile
from cogs.engagement.profile_rules import MAIN_GUILD_ID, build_profile
from cogs.engagement.profile_special import BETA, IDEALIZADOR, BetaState
from scripts.preview_profile import sample_profile
from utils import FULL_ACCESS_ROLE_ID


NOW = datetime(2026, 12, 15, 15, tzinfo=timezone.utc)
AUTHORIZED = (983870132063453235, 459064218088374293)


def stay(days):
    return confirmed_stay(NOW - timedelta(days=days), now=NOW)


def profile(count, beta=BetaState(False), *, stored=None):
    facts = {"guild_id": MAIN_GUILD_ID, "user_id": "42", "beta": beta}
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
        before = profile(0, stored=hidden)
        after = profile(10, stay(180), stored=hidden)
        self.assertEqual(before["achievements"], after["achievements"])
        self.assertEqual(profile_description(before), profile_description(after))
        self.assertEqual(render_profile(before), render_profile(after))
        self.assertIn("0 de 12", profile_description(after))
        self.assertFalse({IDEALIZADOR, BETA} & BARISTA_IDS)
        self.assertNotIn(BETA, after["newly_unlocked"])
        self.assertNotIn(BETA, panel._unlocked(profile(0, stored={
            "earned": {BETA: "2026-12-16"}, "featured": [BETA],
        })))

    async def test_current_level_in_text_and_image_with_legacy_and_full_catalog(self):
        p = sample_profile(case="full", legacy=True, ideas=4, beta_days=81)
        self.assertEqual(len(panel.collection_pages(p)), 2)
        self.assertIn("12 de 12", profile_description(p))
        for artwork in (True, False):
            view = panel.collection_view(p, artwork, page=1)
            self.assertLessEqual(view.total_children_count, 40)
            self.assertLessEqual(view.content_length(), 4000)
            text = "\n".join(c.content for c in view.walk_children() if isinstance(c, discord.ui.TextDisplay))
            for phrase in ("Reconhecimentos especiais", "Idealizador da Hatsu · Prata",
                           "Falta 1 ideia para Ouro", "Beta Tester · Prata", "81 dias completos no beta",
                           "Faltam 9 dias para Ouro", "Legado do Café"):
                self.assertIn(phrase, text)
            self.assertNotIn(str(BETA_GUILD_ID), text)
        files = {f.filename: f.fp.getvalue() for f in panel._collection_files(p, 1)}
        self.assertEqual(len(files), 10)
        self.assertEqual(files[f"{IDEALIZADOR}.png"], badge_png(f"{IDEALIZADOR}_prata", "featured"))
        self.assertEqual(files[f"{BETA}.png"], badge_png(f"{BETA}_prata", "featured"))
        modal = panel.FeaturedModal(panel.ProfileView(None, 42, int(MAIN_GUILD_ID), p))
        self.assertEqual(len(modal.names), 20)
        self.assertEqual(modal.select.max_values, 3)
        self.assertEqual([item.value for item in modal.select.options if item.default], p["featured"])
        self.assertIn("Prata", modal.names[IDEALIZADOR])

    def test_beta_complete_days_immediate_highest_tier_and_stable_featured_id(self):
        art = set()
        for days, level, detail in (
            (0, None, "Faltam 7 dias para Bronze"), (1, None, "Faltam 6 dias"),
            (6, None, "Falta 1 dia para Bronze"), (7, "Bronze", "Faltam 23 dias"),
            (29, "Bronze", "Falta 1 dia para Prata"), (30, "Prata", "Faltam 60 dias"),
            (89, "Prata", "Falta 1 dia para Ouro"), (90, "Ouro", "Faltam 90 dias"),
            (179, "Ouro", "Falta 1 dia para Diamante"), (180, "Diamante", "Nível máximo"),
            (720, "Diamante", "Nível máximo"),
        ):
            with self.subTest(days=days):
                p = profile(0, stay(days))
                badge = p["special"][1]
                self.assertEqual((badge["current"], badge["level"]), (days, level))
                self.assertEqual(badge["id"], BETA)
                self.assertIn(detail, panel.badge_status(badge, p["featured"])[1])
                self.assertEqual(p["featured"], [BETA] if level else [])
                self.assertEqual(BETA in panel._unlocked(p), bool(level))
                if level:
                    self.assertIn(f"Beta Tester · {level}", profile_description(p))
                    art.add(badge["art"])
        self.assertEqual(len(art), 4)

    def test_join_time_not_calendar_dates_or_total_across_stays(self):
        for threshold in (7, 30, 90, 180):
            joined = (NOW - timedelta(days=threshold)).astimezone(timezone(timedelta(hours=-3)))
            before = confirmed_stay(joined, now=NOW - timedelta(microseconds=1))
            self.assertEqual(before.days, threshold-1)
            self.assertEqual(confirmed_stay(joined, now=NOW).days, threshold)
        for invalid in (None, NOW.replace(tzinfo=None), NOW + timedelta(seconds=1)):
            self.assertIsNone(confirmed_stay(invalid, now=NOW))


class StaffIdeaTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.it = interaction()
        self.enterContext(patch.object(register, "ADMIN_AUDIT_DM_USER_IDS", AUTHORIZED))
        self.author = MagicMock(spec=discord.Member)
        self.author.id, self.author.bot, self.author.guild = 99, False, self.it.guild

    def test_reference_aliases_and_validation(self):
        for ref in ("83", " #83 ", "Issue #0083", "PR 83", "pr#83", "https://github.com/viniprati/HatsuTech/pull/83",
                    "https://github.com/viniprati/hatsutech/issues/83/"):
            self.assertEqual(profile_ideas.canonical_reference(ref), "#83")
        self.assertEqual(profile_ideas.canonical_reference("ID: Cafe-04"), "id:cafe-04")
        self.assertEqual(profile_ideas.canonical_reference("CAFE-04"), "id:cafe-04")
        for ref in ("", "#0", "id:", "https://github.com/other/repo/issues/83", "@everyone", "PR #83 test"):
            with self.assertRaises(ValueError):
                profile_ideas.canonical_reference(ref)

    async def test_both_ids_can_register_without_permissions_and_receive_the_new_level(self):
        command = Engagement.ideia_implementada
        self.assertTrue(command.guild_only)
        self.assertEqual([(p.name, p.required) for p in command.parameters],
                         [("membro", True), ("ideia", True), ("referencia", False)])
        self.it.user.guild_permissions.administrator = False
        for uid, total, label in ((AUTHORIZED[0], 1, "1 ponto · Idealizador da Hatsu · Bronze"),
                                  (AUTHORIZED[1], 5, "5 pontos · Idealizador da Hatsu · Ouro")):
            self.it.user.id = uid
            outcome = profile_ideas.IdeaReceipt(True, 99, "#12", "Filtro", total)
            with patch.object(register, "register_idea", return_value=outcome) as write:
                await command.callback(None, self.it, self.author, "Filtro", "#12")
                write.assert_called_once_with(99, "Filtro", "#12", uid)
            self.assertTrue(self.it.response.defer.call_args.kwargs["ephemeral"])
            text = self.it.edit_original_response.call_args.kwargs["content"]
            for phrase in ("+1 ponto", "<@99>", "#12", "Filtro", label):
                self.assertIn(phrase, text)

    async def test_no_reference_required_or_shown_for_idea_credit_and_repeat(self):
        self.it.user.id = AUTHORIZED[0]
        for inserted in (True, False):
            receipt = profile_ideas.IdeaReceipt(inserted, 99, None, "Filtro de temas", 3)
            with patch.object(register, "register_idea", return_value=receipt) as write:
                await Engagement.ideia_implementada.callback(None, self.it, self.author, "Filtro de temas")
                write.assert_called_once_with(99, "Filtro de temas", None, self.it.user.id)
            self.assertTrue(self.it.response.defer.call_args.kwargs["ephemeral"])
            text = self.it.edit_original_response.call_args.kwargs["content"]
            for phrase in ("Filtro de temas", "<@99>", "3 pontos", "Prata", "+1 ponto" if inserted else "Nenhum ponto"):
                self.assertIn(phrase, text)
            self.assertNotIn("referência", text.lower())
            self.assertNotIn("None", text)

    def test_failed_duplicate_lookup_does_not_credit_or_require_a_reference(self):
        with patch.object(profile_ideas, "profile_ideas_col") as ideas, \
             patch.object(profile_ideas, "get_db_failure_generation", side_effect=[1, 2]):
            result = profile_ideas.register_idea(99, "Filtro de temas", None, AUTHORIZED[0])
            self.assertIsNone(result)
            ideas.update_one.assert_not_called()
            self.assertNotIn("referência", register._confirmation(result).lower())

    async def test_admin_full_access_and_events_roles_cannot_bypass_idea_id_check(self):
        self.it.user.roles = [SimpleNamespace(id=FULL_ACCESS_ROLE_ID), SimpleNamespace(id=1275958325665599571)]
        with patch.object(register, "register_idea") as write:
            for admin in (True, False):
                self.it.user.guild_permissions.administrator = admin
                await Engagement.ideia_implementada.callback(None, self.it, self.author, "Título")
            write.assert_not_called()
        self.assertEqual(self.it.response.send_message.await_count, 2)
        self.assertTrue(self.it.response.send_message.call_args.kwargs["ephemeral"])

    async def test_foreign_author_bot_and_test_server_are_denied(self):
        self.it.user.id = AUTHORIZED[0]
        with patch.object(register, "register_idea") as write:
            self.author.bot = True
            await register.execute(self.it, self.author, "Teste", "#1")
            self.author.bot = False
            self.author.guild = SimpleNamespace(id=BETA_GUILD_ID)
            await register.execute(self.it, self.author, "Teste", "#1")
            self.it.guild = self.author.guild
            await register.execute(self.it, self.author, "Teste", "#1")
            write.assert_not_called()
        self.assertEqual(self.it.response.send_message.await_count, 3)

    async def test_duplicate_shows_original_title_reference_author_and_no_new_credit_or_ping(self):
        self.it.user.id = AUTHORIZED[1]
        receipt = profile_ideas.IdeaReceipt(False, 75, "#12", "Ideia original @everyone", 3)
        with patch.object(register, "register_idea", return_value=receipt):
            await register.execute(self.it, self.author, "Outro título", "PR #12")
        self.assertTrue(self.it.response.defer.call_args.kwargs["ephemeral"])
        data = self.it.edit_original_response.call_args.kwargs
        for phrase in ("Nenhum ponto", "Ideia original", "<@75>", "#12", "3 pontos", "Prata"):
            self.assertIn(phrase, data["content"])
        for phrase in ("Outro título", "<@99>", "@everyone", "+1 ponto"):
            self.assertNotIn(phrase, data["content"])
        self.assertFalse(data["allowed_mentions"].users)

    async def test_failed_storage_or_unknown_total_never_claims_zero_points(self):
        self.it.user.id = AUTHORIZED[1]
        for receipt, phrase in ((None, "Não consegui confirmar"),
                                (profile_ideas.IdeaReceipt(True, 99, "#12", "Título", None), "nível indisponíveis")):
            with patch.object(register, "register_idea", return_value=receipt):
                await register.execute(self.it, self.author, "Título", "#12")
            text = self.it.edit_original_response.call_args.kwargs["content"]
            self.assertIn(phrase, text)
            self.assertNotIn("0 pontos", text)


class BetaMembershipTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.col = self.enterContext(patch.object(profile_beta, "profile_beta_col"))
        self.col.find_one.return_value = None
        self.profiles = self.enterContext(patch.object(profile_beta, "profiles_col"))
        self.guild = SimpleNamespace(id=BETA_GUILD_ID, unavailable=False, fetch_member=AsyncMock())
        self.user = SimpleNamespace(id=42, bot=False, guild=self.guild,
                                    joined_at=datetime.now(timezone.utc) - timedelta(days=92))
        self.guild.fetch_member.return_value = self.user
        self.bot = SimpleNamespace(get_guild=MagicMock(return_value=self.guild), user=SimpleNamespace(id=70, bot=True))
        self.beta = BetaMembership(self.bot)

    @staticmethod
    def error(cls, status, code):
        return cls(SimpleNamespace(status=status, reason="simulated"), {"code": code, "message": "test"})

    async def test_cafe_uses_beta_join_time_and_unknown_member_revokes(self):
        cafe_member = SimpleNamespace(id=42, guild=SimpleNamespace(id=int(MAIN_GUILD_ID)), joined_at=NOW)
        initial = await self.beta.resolve(42, member=cafe_member)
        self.bot.get_guild.assert_called_once_with(BETA_GUILD_ID)
        self.guild.fetch_member.assert_awaited_once_with(42)
        self.assertEqual(initial.days, 92)
        self.assertEqual(profile(0, initial)["special"][1]["level"], "Ouro")
        self.guild.fetch_member.side_effect = self.error(discord.NotFound, 404, 10007)
        absent = await self.beta.resolve(42)
        self.assertEqual(absent, BetaState(False))
        self.assertEqual(profile(0, absent)["featured"], [])
        self.assertEqual(self.profiles.update_many.call_args.args[1], {"$pull": {"featured": BETA}})
        self.guild.fetch_member.side_effect = TimeoutError()
        self.assertEqual(await self.beta.resolve(42), BetaState(False, stale=True))
        self.guild.fetch_member.side_effect = None
        self.user.joined_at = datetime.now(timezone.utc)
        fresh = await self.beta.resolve(42)
        self.assertEqual(fresh.days, 0)
        self.assertFalse(fresh.eligible)
        self.assertEqual(profile(0, fresh)["featured"], [])

    async def test_temporary_failures_and_unknown_guild_preserve_last_confirmation(self):
        confirmed = await self.beta.resolve(42)
        self.col.update_one.reset_mock()
        for failure in (self.error(discord.NotFound, 404, 10004), self.error(discord.Forbidden, 403, 50001),
                        self.error(discord.HTTPException, 503, 0), OSError(), TimeoutError()):
            self.guild.fetch_member.side_effect = failure
            state = await self.beta.resolve(42)
            self.assertTrue(state.stale)
            self.assertEqual(state.days, confirmed.days)
        self.guild.unavailable = True
        self.assertTrue((await self.beta.resolve(42)).eligible)
        self.bot.get_guild.return_value = None
        self.assertTrue((await self.beta.resolve(42)).eligible)
        self.col.update_one.assert_not_called()
        self.profiles.update_many.assert_not_called()
        # Never advance the level based on the clock during a failed lookup.
        self.col.find_one.return_value = {"present": True, "joined_at": confirmed.joined_at, "days": 89}
        state = await BetaMembership(self.bot).resolve(42)
        p = profile(0, state)
        self.assertEqual(p["featured"], [BETA])
        self.assertEqual(p["special"][1]["level"], "Prata")
        self.assertIn("última confirmação", panel.badge_status(p["special"][1], p["featured"])[1])

    async def test_unknown_or_boolean_only_record_does_not_grant_seven_days(self):
        self.user.joined_at = None
        for previous in (None, {"present": True}):
            self.col.find_one.return_value = previous
            state = await BetaMembership(self.bot).resolve(42)
            self.assertEqual(state, BetaState(None, stale=True))
            p = profile(0, state)
            self.assertEqual(panel.badge_status(p["special"][1], []), ("locked", "Verificação indisponível."))
        self.col.update_one.assert_not_called()
        self.profiles.update_many.assert_not_called()

    async def test_rate_limit_keeps_last_confirmation_and_honors_retry_hint(self):
        confirmed = await self.beta.resolve(42, member=self.user)
        self.guild.fetch_member.assert_not_awaited()
        self.guild.fetch_member.side_effect = discord.RateLimited(60)
        for _ in range(2):
            stale = await self.beta.resolve(42)
            self.assertTrue(stale.stale)
            self.assertEqual(stale.days, confirmed.days)
        self.guild.fetch_member.assert_awaited_once_with(42)

    async def test_gateway_does_not_create_roster_and_restarts_on_new_join(self):
        await self.beta.observe(int(MAIN_GUILD_ID), self.user, True)
        self.col.find_one.assert_not_called()
        await self.beta.observe(BETA_GUILD_ID, self.user, True)
        self.col.update_one.assert_not_called()
        self.assertNotIn(42, self.beta.recent)
        await self.beta.resolve(42)
        cog = SimpleNamespace(beta=self.beta)
        await Engagement.on_raw_member_remove(cog, SimpleNamespace(guild_id=BETA_GUILD_ID, user=self.user))
        self.assertFalse(self.beta.recent[42].present)
        self.user.joined_at = datetime.now(timezone.utc)
        await Engagement.on_member_join(cog, self.user)
        self.assertEqual(self.beta.recent[42].days, 0)

    async def test_open_modal_cannot_restore_revoked_pin_and_stale_check_can_keep_confirmed_pin(self):
        it = interaction()
        it.user.guild = it.guild
        service = SimpleNamespace(save_settings=MagicMock(return_value=True))
        cog = SimpleNamespace(profiles=service, beta=self.beta)
        initial = await self.beta.resolve(42)
        view = panel.ProfileView(cog, 42, it.guild_id, profile(3, initial))
        modal = panel.FeaturedModal(view)
        modal.select._handle_submit(it, {"values": [IDEALIZADOR, BETA]}, {})
        await self.beta.observe(BETA_GUILD_ID, self.user, False)
        self.guild.fetch_member.side_effect = TimeoutError()
        await modal.on_submit(it)
        service.save_settings.assert_not_called()
        self.assertIn("Nada foi salvo", it.edit_original_response.call_args.kwargs["content"])
        await view.feature.callback(it)
        self.assertNotIn(BETA, it.response.send_modal.call_args.args[0].names)
        self.user.joined_at = datetime.now(timezone.utc)
        await self.beta.observe(BETA_GUILD_ID, self.user, True)
        await view.feature.callback(it)
        self.assertNotIn(BETA, it.response.send_modal.call_args.args[0].names)
        self.user.joined_at -= timedelta(days=7)
        await self.beta.observe(BETA_GUILD_ID, self.user, True)
        await view.feature.callback(it)
        renewed = it.response.send_modal.call_args.args[0]
        self.assertIn(BETA, renewed.names)
        self.assertNotIn(BETA, [o.value for o in renewed.select.options if o.default])
        renewed.select._handle_submit(it, {"values": [BETA, IDEALIZADOR]}, {})
        await renewed.on_submit(it)
        service.save_settings.assert_called_once_with(it.guild_id, 42, {"featured": [BETA, IDEALIZADOR]})
        self.assertIn("indisponível", it.edit_original_response.call_args.kwargs["content"])

    async def test_ready_probe_is_private_and_checks_bot_only(self):
        self.bot.user.guild = self.guild
        self.bot.user.joined_at = self.user.joined_at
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
