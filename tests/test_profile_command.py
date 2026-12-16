import asyncio
import json
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord

os.environ["MONGO_URI"] = ""

from cogs.engagement.commands import perfil_command as command
from cogs.engagement.cog import Engagement
from cogs.engagement import profile_renderer
from cogs.engagement.profile_rules import ACHIEVEMENT_IDS, TRIUMPH_IDS
from cogs.engagement.profile_special import BetaState
from scripts.preview_profile import sample_profile


class ProfileCommandTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.user = MagicMock(spec=discord.Member)
        self.user.id, self.user.bot, self.user.name, self.user.display_name = 42, False, "pessoa", "Pessoa"
        self.user.roles = []
        self.user.joined_at = self.user.premium_since = self.user.primary_guild = None
        self.guild = SimpleNamespace(id=command.member_facts.__globals__["MAIN_GUILD_ID"], name="Animes Café")
        self.user.guild = self.guild
        asset = MagicMock()
        asset.read = AsyncMock(return_value=b"avatar")
        self.user.display_avatar.with_size.return_value.with_format.return_value = asset
        self.it = SimpleNamespace(id=1, user=self.user, guild=self.guild, guild_id=self.guild.id,
            response=SimpleNamespace(send_message=AsyncMock(), send_modal=AsyncMock(), defer=AsyncMock()),
            edit_original_response=AsyncMock(), followup=SimpleNamespace(send=AsyncMock()))
        self.profile = {"achievements": [], "data_available": True, "persistence_available": True}
        self.cog = SimpleNamespace(profile_render_slots=asyncio.Semaphore(2), profiles=SimpleNamespace(
            read_profile=MagicMock(return_value=self.profile.copy()), save_settings=MagicMock(return_value=True)))
        self.cog.beta = SimpleNamespace(recent={}, resolve=AsyncMock(return_value=BetaState(False)))
        p = patch.object(profile_renderer, "render_profile", return_value=b"png")
        self.render = p.start()
        self.addCleanup(p.stop)

    async def test_private_default_and_explicit_public_opt_in(self):
        await command.execute(self.cog, self.it)
        self.it.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
        payload = self.it.edit_original_response.call_args.kwargs
        self.assertEqual(payload["attachments"][0].filename, "perfil-animes-cafe.png")
        self.assertFalse(payload["allowed_mentions"].everyone)
        self.user.display_avatar.with_size.assert_called_once_with(512)
        self.user.display_avatar.with_size.return_value.with_format.assert_called_once_with("png")
        self.assertEqual(self.render.call_args.args[1], b"avatar")
        self.assertEqual(self.cog.profiles.read_profile.call_args.args[0]["user_id"], "42")
        self.it.response.defer.reset_mock()
        await command.execute(self.cog, self.it, publico=True)
        self.it.response.defer.assert_awaited_once_with(ephemeral=False, thinking=True)

    async def test_profile_requests_only_the_author_and_passes_a_stale_confirmation(self):
        self.cog.beta.resolve.return_value = BetaState(True, "2026-01-05T00:00:00+00:00", 80, stale=True)
        await command.execute(self.cog, self.it, publico=True)
        self.cog.beta.resolve.assert_awaited_once_with(42, member=self.user)
        facts = self.cog.profiles.read_profile.call_args.args[0]
        self.assertEqual(facts["beta"].days, 80)
        self.assertTrue(facts["beta"].stale)
        response = self.it.edit_original_response.call_args.kwargs
        self.assertNotIn("Beta Tester", response["attachments"][0].description)
        self.assertIsNone(response["content"])
        self.assertTrue(self.it.followup.send.call_args.kwargs["ephemeral"])
        self.assertIn("última confirmação", self.it.followup.send.call_args.args[0])
        await command.execute(self.cog, self.it)
        self.assertIn("Verificação do beta indisponível", self.it.edit_original_response.call_args.kwargs["content"])

    async def test_dm_foreign_guild_and_bot_rejected_before_database(self):
        for guild, bot in ((None, False), (SimpleNamespace(id=1), False), (self.guild, True)):
            with self.subTest(guild=guild):
                self.it.guild, self.user.bot = guild, bot
                await command.execute(self.cog, self.it)
        self.cog.profiles.read_profile.assert_not_called()
        self.it.response.defer.assert_not_awaited()

    async def test_busy_renderer_and_invalid_settings_do_no_work(self):
        await command.execute(self.cog, self.it, sobre="x"*101)
        await command.execute(self.cog, self.it, tema="../../private")
        self.cog.profile_render_slots = asyncio.Semaphore(0)
        await command.execute(self.cog, self.it)
        self.cog.profiles.read_profile.assert_not_called()
        self.render.assert_not_called()

    async def test_settings_are_saved_for_author_and_normalized(self):
        await command.execute(self.cog, self.it, tema="sakura", sobre=" Olá\x00 ")
        self.cog.profiles.save_settings.assert_called_once_with(self.guild.id, 42, {"bio": "Olá", "theme": "sakura"})
        self.assertEqual(self.render.call_args.args[0]["theme"], "sakura")

    async def test_failed_settings_write_never_claims_success(self):
        self.cog.profiles.save_settings.return_value = False
        await command.execute(self.cog, self.it, tema="sakura")
        self.render.assert_not_called()
        self.assertIn("Não consegui salvar", self.it.edit_original_response.call_args.kwargs["content"])

    async def test_avatar_failure_uses_fallback_and_outage_is_visible(self):
        self.user.display_avatar.with_size.return_value.with_format.return_value.read.side_effect = asyncio.TimeoutError
        self.cog.profiles.read_profile.return_value["data_available"] = False
        await command.execute(self.cog, self.it)
        self.assertIsNone(self.render.call_args.args[1])
        self.assertIn("indisponíveis", self.it.edit_original_response.call_args.kwargs["content"])

    def panel(self, **kwargs):
        return command.ProfileView(self.cog, 42, self.guild.id, sample_profile(**kwargs))

    async def test_other_member_or_guild_cannot_use_buttons_or_modal(self):
        panel = self.panel()
        modal = command.FeaturedModal(panel)
        for uid, gid in ((99, self.guild.id), (42, 999)):
            self.it.user, self.it.guild_id = SimpleNamespace(id=uid), gid
            self.assertFalse(await panel.interaction_check(self.it))
            self.assertFalse(await modal.interaction_check(self.it))
            self.assertTrue(self.it.response.send_message.call_args.kwargs["ephemeral"])
        self.cog.profiles.save_settings.assert_not_called()

    async def test_private_collection_has_two_messages_with_matching_attachments(self):
        panel = self.panel()
        await panel.achievements.callback(self.it)
        self.it.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
        self.it.edit_original_response.assert_awaited_once()
        args = self.it.edit_original_response.call_args.kwargs
        for file in args["attachments"]:
            aid = file.filename.removesuffix(".png")
            if aid in panel.profile["featured"]:
                self.assertEqual(file.fp.getvalue(), profile_renderer.badge_png(aid, "featured"))
        with discord.http.handle_message_parameters(**args) as params:
            data = json.loads(params.multipart[0]["value"])
            self.assertTrue(data["flags"] & (1 << 15))
            self.assertEqual(data["allowed_mentions"]["parse"], [])
            files = {a["filename"] for a in data["attachments"]}
            self.assertEqual(files, {f"{aid}.png" for aid in ACHIEVEMENT_IDS[:10]})
            sections = [c for c in data["components"] if c["type"] == 9]
            self.assertEqual(len(sections), 10)
            for section in sections:
                name = section["accessory"]["media"]["url"].removeprefix("attachment://")
                self.assertIn(name, files)
                badge = next(b for b in panel.profile["achievements"] if b["id"] == name[:-4])
                text = section["components"][0]["content"]
                self.assertIn(badge["name"], text)
                self.assertIn(badge["description"], text)
                if badge["id"] in panel.profile["featured"]:
                    self.assertIn("Em destaque", text)

        self.it.followup.send.assert_awaited_once()
        extra = self.it.followup.send.call_args.kwargs
        self.assertTrue(extra["ephemeral"])
        self.assertFalse(extra["allowed_mentions"].users)
        files = {file.filename for file in extra["files"]}
        extra_ids = (*ACHIEVEMENT_IDS[10:], *TRIUMPH_IDS, "idealizador_da_hatsu", "beta_tester")
        self.assertEqual(files, {f"{aid}.png" for aid in extra_ids})
        sections = [c for c in extra["view"].to_components() if c["type"] == 9]
        self.assertEqual({c["accessory"]["media"]["url"] for c in sections},
                         {"attachment://" + name for name in files})

    async def test_challenges_and_legacy_share_three_slots(self):
        panel = self.panel(case="full", legacy=True)
        modal = command.FeaturedModal(panel)
        self.assertEqual(len(modal.names), 18)
        self.assertEqual(modal.select.max_values, 3)
        self.assertEqual({o.value for o in modal.select.options if o.description == "Conquista triunfante"},
                         set(TRIUMPH_IDS))
        chosen = ["guardiao_do_legado", "triplice_coroa", "legado_do_cafe_2025"]
        modal.select._handle_submit(self.it, {"values": chosen}, {})
        await modal.on_submit(self.it)
        self.assertEqual(panel.profile["featured"], chosen)

    async def test_triumphs_have_their_own_progress_and_keep_both_requirements_visible(self):
        panel = self.panel(case="progress", legacy=True)
        for artwork in (False, True):
            view = command.collection_view(panel.profile, artwork, page=1)
            self.assertLessEqual(view.total_children_count, 40)
            self.assertLessEqual(view.content_length(), 4000)
            text = "\n".join(c.content for c in view.walk_children() if isinstance(c, discord.ui.TextDisplay))
            group = text.split("## Conquistas triunfantes")[1].split("## Reconhecimentos especiais")[0]
            for phrase in ("1 de 4 desbloqueadas", "1 de 3 vitórias", "1 de 2 modalidades", "0 de 3 meses",
                           "2 de 12 meses", "2 de 2 dias neste mês", "Guardião do Legado", "Em destaque"):
                self.assertIn(phrase, group)
            self.assertEqual(group.count("Bloqueada"), 3)
            self.assertNotIn("Tesouro da Guilda", group)

    async def test_three_legacy_editions_fit_private_messages_and_level_two_has_one_choice(self):
        panel = self.panel(case="full", legacy_2027=True, ideas=10, beta_days=180)
        panel.profile["featured"] = ["guardiao_do_legado"]
        await panel.achievements.callback(self.it)
        self.it.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
        replies = [c.kwargs for c in self.it.followup.send.await_args_list]
        self.assertEqual([len(r["files"]) for r in replies], [8, 3])
        for reply in replies:
            self.assertTrue(reply["ephemeral"])
            self.assertLessEqual(reply["view"].total_children_count, 40)
            self.assertLessEqual(reply["view"].content_length(), 4000)
        files = {f.filename: f.fp.getvalue() for r in replies for f in r["files"]}
        self.assertEqual(files["guardiao_do_legado.png"], profile_renderer.badge_png("guardiao_do_legado_2", "featured"))
        self.assertIn("legado_do_cafe_2027.png", files)
        text = "\n".join(c.content for r in replies for c in r["view"].walk_children()
                         if isinstance(c, discord.ui.TextDisplay))
        self.assertIn("Guardião do Legado · Nível 2", text)
        self.assertIn("3 edições · Coleção completa", text)
        self.assertIn("4 de 4 desbloqueadas", text)
        modal = command.FeaturedModal(panel)
        self.assertEqual((len(modal.names), modal.select.max_values), (21, 3))
        self.assertEqual([o.value for o in modal.select.options if o.default], ["guardiao_do_legado"])
        self.assertIn("Nível 2", modal.names["guardiao_do_legado"])
        self.assertNotIn("guardiao_do_legado_2", modal.names)

    async def test_collection_totals_groups_and_mobile_text(self):
        for case, count in (("empty", 0), ("partial", 6), ("full", 12), ("offline", 2)):
            with self.subTest(case=case):
                panel = self.panel(case=case)
                views = [command.collection_view(panel.profile, artwork=True, page=p) for p in range(2)]
                for view in views:
                    self.assertLessEqual(view.total_children_count, 40)
                    self.assertLessEqual(view.content_length(), 4000)
                text = "\n".join(c.content for view in views for c in view.walk_children()
                                 if isinstance(c, discord.ui.TextDisplay))
                self.assertIn(f"{count} de 12 regulares", text)
                triumphant = 3 if case == "full" else 0
                self.assertIn(f"## Conquistas triunfantes\n**{triumphant} de 4", text)
                self.assertIn("Fora da meta de Barista Mestre", text)
                self.assertNotIn("-# ", text)
                self.assertEqual(text.count("Desbloqueada"), count + triumphant)
                self.assertEqual("Suas insígnias" in text, count > 0)
                for badge in panel.profile["achievements"] + panel.profile["triumphs"]:
                    self.assertEqual(text.count(f"**{badge['name']}**"), 1)
                if case == "empty":
                    goals, exclusive = text.split("### Exclusiva\n")
                    self.assertNotIn("**Criador da Hatsu**", goals)
                    self.assertTrue(exclusive.startswith("**Criador da Hatsu**"))
                    self.assertIn("Não conta para Barista Mestre.", exclusive)
                    self.assertIn("0 de 2 edições", text)
                    self.assertIn("0 de 10 insígnias", text)
                    self.assertIn("0 de 10.000 pontos", text)
                    self.assertIn("0 de 7 dias", text)
                if case == "partial":
                    self.assertIn("**5 de 7 dias** · Bloqueada", text)
                    self.assertIn("**770,5 de 1.000 h** · Bloqueada", text)
                    self.assertLess(text.index("Maratonista"), text.index("Presença Marcante"))
                if case == "full":
                    self.assertNotIn("### Exclusiva", text)
                    self.assertIn("**Criador da Hatsu**", text.split("### Suas insígnias")[1])
                    self.assertIn("0 de 2 edições", text)
                    self.assertNotIn("Para desbloquear", text)
                    self.assertNotIn("Dados indisponíveis", text)
                if case == "offline":
                    self.assertIn("Dados indisponíveis", text)
                    self.assertNotIn("0 de 7 dias", text)
                    self.assertNotIn("0 de 10.000 pontos", text)

    async def test_collection_falls_back_to_private_navigable_text(self):
        panel = self.panel()
        with patch.object(command, "badge_png", side_effect=OSError):
            await panel.achievements.callback(self.it)
        args = self.it.edit_original_response.call_args.kwargs
        self.assertEqual(args["attachments"], [])
        more = self.it.followup.send.call_args.kwargs
        self.assertTrue(more["ephemeral"])
        texts = [item.content for view in (args["view"], more["view"]) for item in view.children
                 if isinstance(item, discord.ui.TextDisplay)]
        self.assertIn("**5 de 7 dias** · Bloqueada", "\n".join(texts))
        self.assertIn("Dados indisponíveis", "\n".join(texts))
        for badge in panel.profile["achievements"] + panel.profile["triumphs"]:
            self.assertTrue(any(badge["description"] in t for t in texts))

    async def test_legacy_is_private_in_the_same_click_and_outside_regular_totals(self):
        for case, count in (("partial", 6), ("full", 12)):
            panel = self.panel(case=case, legacy=True)
            await panel.achievements.callback(self.it)
            args = self.it.edit_original_response.call_args.kwargs
            self.assertIn(f"{count} de 12", args["view"].children[0].content)
            self.assertEqual(len(args["attachments"]), 10)
            extra = self.it.followup.send.call_args.kwargs
            self.assertTrue(extra["ephemeral"])
            self.assertFalse(extra["allowed_mentions"].users)
            self.assertLessEqual(extra["view"].total_children_count, 40)
            self.assertEqual(len(extra["files"]), 10)
            guardian = next(f for f in extra["files"] if f.filename == "guardiao_do_legado.png")
            self.assertEqual(guardian.fp.getvalue(), profile_renderer.badge_png("guardiao_do_legado", "featured"))
            items = extra["view"].to_components()
            self.assertIn("## Legado", items[-3]["content"])
            for item, badge, file in zip(items[-2:], panel.profile["legacy"], extra["files"][-2:], strict=True):
                text = item["components"][0]["content"]
                self.assertIn(badge["name"], text)
                self.assertIn("Em destaque", text)
                self.assertEqual(file.fp.getvalue(), profile_renderer.badge_png(badge["id"], "featured"))
        self.it.followup.send.reset_mock()
        await self.panel().achievements.callback(self.it)
        self.it.followup.send.assert_awaited_once()
        self.assertEqual(len(self.it.followup.send.call_args.kwargs["files"]), 8)

    async def test_legacy_only_member_can_feature_clear_and_read_without_artwork(self):
        panel = self.panel(case="empty", legacy=True, featured=0)
        with patch.object(command, "badge_png", side_effect=OSError):
            await panel.achievements.callback(self.it)
        extra = self.it.followup.send.call_args.kwargs
        self.assertEqual(extra["files"], [])
        self.assertTrue(extra["ephemeral"])
        self.assertTrue(any("1 de 2 edições" in c.content for c in extra["view"].children
                            if isinstance(c, discord.ui.TextDisplay)))
        self.assertIn("Legado do Café · 2025", extra["view"].children[-1].content)
        await panel.feature.callback(self.it)
        modal = self.it.response.send_modal.call_args.args[0]
        self.assertEqual(list(modal.names), ["legado_do_cafe_2025"])
        for ids in (["legado_do_cafe_2025"], []):
            modal = command.FeaturedModal(panel)
            modal.select._handle_submit(self.it, {"values": ids}, {})
            await modal.on_submit(self.it)
            self.assertEqual(panel.profile["featured"], ids)

    async def test_mixed_editions_share_the_three_slot_limit(self):
        panel = self.panel(legacy=True)
        modal = command.FeaturedModal(panel)
        defaults = [opt.value for opt in modal.select.options if opt.default]
        self.assertEqual(defaults, panel.profile["featured"])
        self.assertEqual(modal.select.max_values, 3)
        modal.select._handle_submit(self.it, {"values": defaults + ["primeiro_gole"]}, {})
        await modal.on_submit(self.it)
        self.cog.profiles.save_settings.assert_not_called()
        modal.select._handle_submit(self.it, {"values": defaults[::-1]}, {})
        await modal.on_submit(self.it)
        self.assertEqual(panel.profile["featured"], defaults[::-1])

    async def test_modal_preselects_current_order_and_allows_clearing(self):
        for n in range(4):
            panel = self.panel(featured=n)
            await panel.feature.callback(self.it)
            modal = self.it.response.send_modal.call_args.args[0]
            label = modal.to_dict()["components"][1]
            select = label["component"]
            self.assertEqual((select["min_values"], select["max_values"]), (0, 3))
            self.assertFalse(select["required"])
            self.assertNotIn("disabled", select)
            self.assertIn("desmarque tudo", label["description"])
            self.assertEqual([o["value"] for o in select["options"] if o["default"]], panel.profile["featured"])
            self.assertEqual(len(select["options"]), 6)
            self.assertTrue(await modal.interaction_check(self.it))

    async def test_modal_saves_only_featured_and_reopens_with_last_confirmed_selection(self):
        panel = self.panel()
        for ids in (["voz_do_cafe", "cafeinado"], []):
            modal = command.FeaturedModal(panel)
            modal.select._handle_submit(self.it, {"values": ids}, {})
            await modal.on_submit(self.it)
            self.it.response.defer.assert_awaited_with(ephemeral=True, thinking=True)
            self.cog.profiles.save_settings.assert_called_with(self.guild.id, 42, {"featured": ids})
            self.assertEqual([o.value for o in command.FeaturedModal(panel).select.options if o.default], ids)
            result = self.it.edit_original_response.call_args.kwargs
            self.assertIn("Voz do Café" if ids else "removidos", result["content"])
            self.assertFalse(result["allowed_mentions"].everyone)
            self.assertNotIn("view", result)

    async def test_modal_rejects_locked_forged_duplicate_and_too_many(self):
        panel = self.panel()
        for ids in (["maratonista"], ["unknown"], ["cafeinado"] * 2, list(ACHIEVEMENT_IDS[:4])):
            modal = command.FeaturedModal(panel)
            modal.select._handle_submit(self.it, {"values": ids}, {})
            await modal.on_submit(self.it)
            self.assertTrue(self.it.response.send_message.call_args.kwargs["ephemeral"])
        self.cog.profiles.save_settings.assert_not_called()

    async def test_failed_modal_write_keeps_previous_defaults(self):
        panel = self.panel()
        original = panel.profile["featured"].copy()
        self.cog.profiles.save_settings.return_value = False
        modal = command.FeaturedModal(panel)
        modal.select._handle_submit(self.it, {"values": []}, {})
        await modal.on_submit(self.it)
        self.assertIn("Não consegui salvar", self.it.edit_original_response.call_args.kwargs["content"])
        self.assertEqual(panel.profile["featured"], original)

    async def test_empty_or_unavailable_selection_has_private_guidance(self):
        for case, hint in (("empty", "Primeiro Gole"), ("offline", "novamente")):
            await self.panel(case=case).feature.callback(self.it)
            self.assertIn(hint, self.it.response.send_message.call_args.args[0])
            self.assertTrue(self.it.response.send_message.call_args.kwargs["ephemeral"])
        self.it.response.send_modal.assert_not_awaited()
        self.cog.profiles.save_settings.assert_not_called()

    def test_registered_command_is_guild_only_and_has_cooldown(self):
        self.assertTrue(Engagement.perfil.guild_only)
        self.assertTrue(Engagement.perfil.checks)
        self.assertEqual([p.name for p in Engagement.perfil.parameters], ["tema", "sobre", "publico"])
