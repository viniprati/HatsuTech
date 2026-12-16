import io
import unittest

from PIL import Image, ImageChops, ImageColor, ImageDraw

from cogs.engagement.profile_renderer import (
    BADGE_SPECS, BADGE_DIR, FONT_DIR, LEGACY_NAMES, PALETTE, SIZE, TEXT, TRIUMPH_SPECS, _avatar, _badge_image, _brass_frame,
    _fit, _number, _progress, _wrap, badge_png, format_hours, profile_description, render_profile,
)
from cogs.engagement.profile_special import SPECIAL_ART
from cogs.engagement.profile_legacy import GUARDIAN_ART
from scripts.build_profile_assets import GUARDIAN_ART as GUARDIAN_ASSETS
from scripts.build_profile_assets import IDS, LEGACY_IDS, TRIUMPH_IDS, SPECIAL_ART as SPECIAL_ASSETS, build_badge
from scripts.preview_profile import sample_profile


class ProfileRendererTests(unittest.TestCase):
    def test_render_is_png_and_has_expected_size(self):
        data = render_profile({"display_name": "Pessoa", "achievements": []})
        image = Image.open(io.BytesIO(data))
        self.assertEqual(image.size, SIZE)
        self.assertEqual(image.format, "PNG")

    def test_all_regular_badges_and_missing_data_do_not_become_zero(self):
        data = render_profile({"display_name": "\x00Pessoa"})
        self.assertGreater(len(data), 10_000)
        self.assertEqual(len(BADGE_SPECS), 12)
        self.assertEqual(len(TRIUMPH_SPECS), 4)

    def test_malformed_avatar_falls_back(self):
        data = render_profile({"display_name": "Pessoa"}, b"not-an-image")
        self.assertTrue(data.startswith(b"\x89PNG"))

    def test_assets_fonts_and_license_are_packaged(self):
        for aid in BADGE_SPECS | TRIUMPH_SPECS:
            self.assertTrue((BADGE_DIR / f"{aid}.svg").is_file())
            with Image.open(BADGE_DIR / f"{aid}.png") as icon:
                self.assertEqual(icon.mode, "RGBA")
                self.assertEqual(icon.size, (256, 256))
                self.assertEqual(icon.getchannel("A").getextrema(), (0, 255))
        self.assertTrue((FONT_DIR / "Montserrat-Regular.otf").is_file())
        self.assertTrue((FONT_DIR / "Montserrat-SemiBold.otf").is_file())
        self.assertIn("OPEN FONT LICENSE", (FONT_DIR / "OFL.txt").read_text())

    def test_numeric_unknowns_and_weighted_voice_precision(self):
        self.assertEqual(_number(None), "Indisponível")
        self.assertEqual(_number(float("inf")), "Indisponível")
        self.assertEqual(_number(-1), "Indisponível")
        self.assertEqual(_number(770.5, " h", 1), "770,5 h")
        self.assertEqual(_progress(float("nan")), 0)
        self.assertEqual(_progress(9), 1)
        self.assertEqual(format_hours(359999 / 3600), "99,9")
        self.assertEqual(format_hours(0), "0")
        self.assertEqual(format_hours(1 / 3600), "menos de 0,1")

    def test_generated_assets_match_packaged_icons_and_states_are_distinct(self):
        self.assertEqual(tuple(BADGE_SPECS), IDS)
        self.assertEqual(tuple(TRIUMPH_SPECS), TRIUMPH_IDS)
        self.assertEqual(GUARDIAN_ART, GUARDIAN_ASSETS)
        self.assertEqual(tuple(LEGACY_NAMES), LEGACY_IDS)
        self.assertEqual(tuple(SPECIAL_ART), SPECIAL_ASSETS)
        for aid in (*IDS, *TRIUMPH_IDS, *GUARDIAN_ART[1:], *LEGACY_IDS, *SPECIAL_ASSETS):
            with self.subTest(aid=aid):
                svg, png = build_badge(aid)
                self.assertEqual(svg, (BADGE_DIR / f"{aid}.svg").read_text(encoding="utf-8"))
                with Image.open(BADGE_DIR / f"{aid}.png") as packaged:
                    self.assertEqual(png.tobytes(), packaged.tobytes())
                variants = {badge_png(aid, state) for state in ("locked", "unlocked", "featured")}
                self.assertEqual(len(variants), 3)
        with self.assertRaises(ValueError):
            badge_png("../private", "featured")

    def test_featured_silhouettes_do_not_overlap_the_shared_gold_rim(self):
        frame = _brass_frame()
        for aid in (*IDS, *TRIUMPH_IDS, *GUARDIAN_ART[1:], *LEGACY_IDS, *SPECIAL_ASSETS):
            with self.subTest(aid=aid):
                diff = ImageChops.difference(_badge_image(aid, "featured"), frame).convert("RGB")
                self.assertIsNotNone(diff.getbbox())
                # The inner edge of the setting is 24 px from each side.
                ImageDraw.Draw(diff).ellipse((24, 24, 231, 231), fill="black")
                self.assertIsNone(diff.getbbox())

    def test_stat_labels_and_values_contrast_with_each_panel(self):
        def luminance(color):
            rgb = [v / 255 for v in ImageColor.getrgb(color)]
            r, g, b = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055)**2.4 for v in rgb]
            return 0.2126*r + 0.7152*g + 0.0722*b

        for theme, colors in PALETTE.items():
            for ink in (colors["muted"], TEXT):
                with self.subTest(theme=theme, ink=ink):
                    ratio = (luminance(ink) + 0.05) / (luminance(colors["panel"]) + 0.05)
                    self.assertGreaterEqual(ratio, 4.5)

    def test_balanced_bio_preserves_words_and_unbroken_text(self):
        bio = sample_profile()["bio"]
        lines = _wrap(bio, 896)
        self.assertEqual(" ".join(lines), bio)
        self.assertEqual(len(lines), 2)
        self.assertLess(abs(len(lines[0]) - len(lines[1])), 10)
        self.assertEqual("".join(_wrap("W" * 100, 896)), "W" * 100)

    def test_all_themes_fit_long_bios_and_keep_the_same_composition(self):
        cards = []
        for theme in PALETTE:
            profile = sample_profile(theme)
            profile.update(bio="W"*100, display_name="W"*64, guild_name="Longa "*10)
            image = Image.open(io.BytesIO(render_profile(profile)))
            self.assertEqual(image.width, SIZE[0])
            self.assertGreater(image.height, SIZE[1])
            cards.append(image)
        self.assertEqual(len({card.size for card in cards}), 1)
        self.assertEqual(len({card.getpixel((0, card.height-1)) for card in cards}), 3)

    def test_only_chosen_pins_appear_and_count_is_independent_of_selection(self):
        for n in range(4):
            profile = sample_profile(featured=n)
            description = profile_description(profile)
            self.assertIn("6 de 12", description)
            self.assertLessEqual(len(description), 1000)
            for aid, (name, _, _) in BADGE_SPECS.items():
                self.assertEqual(name in description, aid in profile["featured"])
            baseline = render_profile(profile)
            profile["featured"] += ["unknown", "maratonista", *profile["featured"]]
            self.assertEqual(baseline, render_profile(profile))

    def test_real_avatar_takes_precedence_over_guest_and_is_not_cached(self):
        avatar = io.BytesIO()
        Image.new("RGB", (320, 450), "red").save(avatar, format="PNG")
        profile = sample_profile()
        guest = render_profile(profile)
        card = Image.open(io.BytesIO(render_profile(profile, avatar.getvalue())))
        self.assertEqual(card.getpixel((184, 289)), (255, 0, 0))
        self.assertEqual(guest, render_profile(profile))

    def test_long_names_fit_actual_pixel_width(self):
        text, font = _fit("W" * 64, 100, 535, True, min_size=52)
        self.assertLessEqual(font.getlength(text), 535)
        self.assertGreaterEqual(font.size, 52)
        self.assertTrue(text.endswith("…"))

    def test_avatar_dimensions_checked_before_decoding(self):
        source = Image.new("RGB", (2100, 2100), "red")
        raw = io.BytesIO()
        source.save(raw, format="PNG")
        actual = _avatar(raw.getvalue(), "#94dcc7")
        expected = _avatar(None, "#94dcc7")
        self.assertIsNone(ImageChops.difference(actual, expected).getbbox())

    def test_saved_award_remains_visible_when_source_unavailable(self):
        source = {"id": "cafeinado", "available": False, "progress": 0}
        a = Image.open(io.BytesIO(render_profile({"achievements": [source]})))
        b = Image.open(io.BytesIO(render_profile({"achievements": [{**source, "unlocked": True}]})))
        self.assertIsNotNone(ImageChops.difference(a, b).getbbox())

    def test_bio_featured_and_theme_change_rendered_result(self):
        source = {"achievements": [{"id": "cafeinado", "unlocked": True}]}
        baseline = render_profile(source)
        self.assertNotEqual(baseline, render_profile({**source, "bio": "Uma história no Café"}))
        self.assertNotEqual(baseline, render_profile({**source, "featured": ["cafeinado"]}))
        self.assertNotEqual(baseline, render_profile({**source, "theme": "sakura"}))


if __name__ == "__main__":
    unittest.main()
