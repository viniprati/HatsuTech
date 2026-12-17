"""Personal grants, private collection and public highlights."""
import os
import unittest
from unittest.mock import patch

import discord

os.environ["MONGO_URI"] = ""

from cogs.engagement.commands import perfil_command as panel
from cogs.engagement.profile_exclusive import EXCLUSIVE_NAMES
from cogs.engagement.profile_renderer import (
    BADGE_SPECS, LEGACY_NAMES, SPECIAL_ART, TRIUMPH_SPECS, badge_png, profile_description, render_profile,
)
from cogs.engagement.profile_rules import MAIN_GUILD_ID, build_profile
from scripts.preview_profile import sample_profile


FACTS = {"guild_id": MAIN_GUILD_ID, "user_id": "42"}
OWNER = {**FACTS, "_id": f"{MAIN_GUILD_ID}:42", "exclusive_badge": "trololo"}


class ExclusiveProfileTests(unittest.IsolatedAsyncioTestCase):
    def test_each_exclusive_has_a_distinct_key_name_and_rendered_icon(self):
        self.assertTrue(EXCLUSIVE_NAMES.keys().isdisjoint(BADGE_SPECS | TRIUMPH_SPECS | SPECIAL_ART | LEGACY_NAMES))
        names, images = set(), set()
        for aid, name in EXCLUSIVE_NAMES.items():
            self.assertRegex(aid, r"^[a-z][a-z0-9_]{0,95}$")
            names.add(name.strip().casefold())
            images.add(badge_png(aid, "unlocked"))
        self.assertEqual(len(names), len(EXCLUSIVE_NAMES))
        self.assertEqual(len(images), len(EXCLUSIVE_NAMES))

    def test_only_exact_grant_unlocks_even_with_forged_highlights_and_history(self):
        for doc, facts, online in (
            (FACTS, FACTS, True),
            (OWNER, dict(FACTS, user_id="43"), True),
            (dict(OWNER, _id="100:42"), FACTS, True),
            (dict(OWNER, user_id="43"), FACTS, True),
            (dict(OWNER, exclusive_badge="../private"), FACTS, True),
            (dict(OWNER, exclusive_badge=["trololo"]), FACTS, True),
            (dict(OWNER, _id="100:42", guild_id="100"), dict(FACTS, guild_id="100", data_guild_id=MAIN_GUILD_ID), True),
            (OWNER, FACTS, False),
        ):
            with self.subTest(doc=doc, facts=facts, online=online):
                stored = dict(doc, featured=["trololo"], earned={"trololo": "2026-12-15"})
                profile = build_profile(facts, profile_doc=stored, data_available=online)
                self.assertEqual(profile["exclusive"], [])
                self.assertNotIn("trololo", panel._unlocked(profile))
                self.assertNotIn("Trololo", profile_description(dict(profile, featured=["trololo"])))
                self.assertEqual(profile["featured"], [])

    def test_private_until_chosen_and_independent_of_progress(self):
        hidden = build_profile(FACTS, profile_doc=OWNER)
        other = build_profile(FACTS)
        self.assertEqual(hidden["achievements"], other["achievements"])
        self.assertEqual(hidden["newly_unlocked"], other["newly_unlocked"])
        self.assertEqual(render_profile(hidden), render_profile(other))
        self.assertEqual(profile_description(hidden), profile_description(other))
        self.assertEqual(panel._unlocked(hidden), {"trololo": "Trololo"})
        chosen = build_profile(FACTS, profile_doc=dict(OWNER, featured=["trololo"]))
        self.assertIn("0 de 12", profile_description(chosen))
        self.assertIn("Em destaque, Trololo", profile_description(chosen))
        self.assertNotEqual(render_profile(chosen), render_profile(other))

    def test_another_personal_badge_replaces_no_other_catalog_entries(self):
        with patch.dict(EXCLUSIVE_NAMES, {"outra": "Outra arte"}):
            second = dict(OWNER, user_id="43", _id=f"{MAIN_GUILD_ID}:43", exclusive_badge="outra",
                          featured=["trololo", "outra"])
            profile = build_profile(dict(FACTS, user_id="43"), profile_doc=second)
            self.assertEqual(panel._unlocked(profile), {"outra": "Outra arte"})
            self.assertEqual(profile["featured"], ["outra"])

    async def test_personal_category_fits_full_collection_and_modal(self):
        for editions in (0, 1, 2, 3):
            profile = sample_profile(case="full", ideas=10, beta_days=180, exclusive="trololo",
                                     legacy=editions == 2, legacy_2027=editions == 3)
            if editions == 0:
                profile["legacy"] = []
            pages = panel.collection_pages(profile)
            files = {}
            for page in range(len(pages)):
                attachments = panel._collection_files(profile, page)
                self.assertLessEqual(len(attachments), 10)
                files.update({f.filename: f.fp.getvalue() for f in attachments})
                for artwork in (True, False):
                    view = panel.collection_view(profile, artwork, page)
                    self.assertLessEqual(view.total_children_count, 40)
                    self.assertLessEqual(view.content_length(), 4000)
                    text = "\n".join(c.content for c in view.walk_children() if isinstance(c, discord.ui.TextDisplay))
                    self.assertEqual("## Insígnia Exclusiva" in text, page == len(pages) - 1)
                    if page == len(pages) - 1:
                        self.assertIn("**Trololo**", text)
                        self.assertIn("extensa contribuição", text)
            self.assertEqual(files["trololo.png"], badge_png("trololo", "featured"))
            modal = panel.FeaturedModal(panel.ProfileView(None, 42, int(MAIN_GUILD_ID), profile))
            self.assertLessEqual(len(modal.select.options), 25)
            self.assertEqual(modal.select.max_values, 3)
            pin = next(item for item in modal.select.options if item.value == "trololo")
            self.assertEqual((pin.label, pin.description, pin.default), ("Trololo", "Insígnia Exclusiva", True))
