"""Draw the Animes Café enamel pins in SVG and PNG from one set of paths."""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "assets/profile/badges"
INK = "#302137"
CREAM = "#FFF4D9"
GLINT = "#FFFAEB"
GOLD = "#FFCA54"
ORANGE = "#E97735"
ROSE = "#FF7382"
RED = "#CD3C61"
MINT = "#61E2C1"
TEAL = "#188587"
BLUE = "#70CCFF"
VIOLET = "#B09CFF"
SCALE = 12
IDEA_METALS = {
    "idealizador_da_hatsu": ("#E79158", "#AE5338", "#FFD0A0"),
    "idealizador_da_hatsu_prata": ("#CBDBF2", "#7586AB", "#F5FCFF"),
    "idealizador_da_hatsu_ouro": ("#FFD643", "#EB881B", "#FFF5A3"),
    "idealizador_da_hatsu_diamante": ("#62E6FA", "#387BD9", "#CAFFF9"),
}
BETA_METALS = {
    "beta_tester": ("#F4A16C", "#A04435", "#FFC78D"),
    "beta_tester_prata": ("#D2DDF4", "#7881A9", "#EAF8FF"),
    "beta_tester_ouro": ("#FFDA55", "#EC8317", "#FFF19C"),
    "beta_tester_diamante": ("#6AEAFE", "#2676D9", "#ABFFF3"),
}
SPECIAL_ART = (*IDEA_METALS, *BETA_METALS)


def star(x, y, r):
    return [(x + math.sin(i * math.pi / 5) * (r if i % 2 == 0 else r * .5),
             y - math.cos(i * math.pi / 5) * (r if i % 2 == 0 else r * .5)) for i in range(10)]


def geometry(aid):
    """64-unit canvas. Pairs are vertices, quadruples are quadratic control/end points."""
    shapes = []

    def shape(fill, *points, stroke=INK, width=3):
        shapes.append((points, fill, stroke, width))

    def line(*points, color=INK, width=3):
        shape(None, *points, stroke=color, width=width)

    # Interior enamel facets have no stroke, so they never expand the keyline.
    def paint(color, *points):
        shape(color, *points, stroke=None, width=0)

    if aid in IDEA_METALS:
        # One light bulb and coffee-bean filament. The metal and highlights evolve.
        metal, shade, light = IDEA_METALS[aid]
        for a, b in (((8, 14), (11, 17)), ((53, 17), (56, 14)),
                     ((6, 28), (10, 28)), ((54, 28), (58, 28))):
            line(a, b, width=6)
            line(a, b, color=metal, width=2.4)
        shape(INK, (23, 43), (41, 43), (39, 54), (35, 58), (29, 58), (25, 54))
        shape(metal, (23, 45), (22, 40, 19, 37), (13, 32, 13, 24),
              (13, 6, 32, 6), (51, 6, 51, 24), (51, 32, 45, 37),
              (42, 40, 41, 45))
        paint(shade, (16, 30), (29, 42, 39, 31), (48, 24, 46, 15),
              (54, 27, 43, 37), (40, 40, 40, 44), (24, 44), (23, 39, 20, 36))
        paint(light, (16, 25), (16, 8, 33, 8), (43, 9, 45, 15),
              (34, 9, 24, 19), (20, 25, 16, 25))
        if aid.endswith("diamante"):
            paint(GLINT, (15, 22), (23, 10), (32, 8), (25, 16))
            paint(light, (46, 16), (49, 24), (39, 36))
            paint("#88ADFF", (42, 37), (32, 42), (45, 30))
        line((20, 19), (22, 13, 29, 12), color=GLINT, width=2.6)
        line((32, 43), (32, 33), width=3)
        shape("#733A34", (25, 35), (18, 28, 27, 20), (35, 12, 41, 20),
              (46, 27, 37, 34), (30, 40, 25, 35), width=2.5)
        line((27, 33), (32, 32, 32, 27), (32, 22, 38, 21), color=light, width=2.5)
        for y in (46, 52):
            line((24, y), (40, y-1), width=7)
            line((24, y), (40, y-1), color=metal, width=3)
            line((25, y), (29, y-.25), color=light, width=2.2)
        if aid.endswith(("ouro", "diamante")):
            shape(GLINT, (47, 5), (49, 10), (54, 12), (49, 14), (47, 19),
                  (45, 14), (40, 12), (45, 10), width=1.8)
    elif aid in BETA_METALS:
        # The enamel in the flask tracks the metal of the idea pin.
        metal, shade, light = BETA_METALS[aid]
        shape("#C9F9FF", (24, 11), (40, 11), (40, 24), (55, 47),
              (61, 57, 49, 57), (15, 57), (3, 57, 9, 47), (24, 24))
        paint("#75C8EB", (36, 12), (38.5, 12), (38.5, 25),
              (53, 46), (48, 49), (34, 26))
        shape(metal, (20, 33), (28, 28, 35, 33), (40, 36, 46, 33), (55, 47),
              (61, 57, 49, 57), (15, 57), (3, 57, 9, 47), width=2.6)
        paint(shade, (10, 50), (38, 57, 47, 38), (54, 49),
              (58, 56, 47, 55.5), (15, 55.5), (8, 55, 10, 50))
        if aid.endswith("diamante"):
            paint(light, (12, 47), (21, 34), (28, 33), (22, 42))
            paint("#A79BFF", (33, 55), (47, 45), (52, 54))
            paint("#368EFF", (44, 55), (48, 44), (54, 51), (52, 55))
        shape(metal, (23, 6), (41, 6), (47, 6, 44, 13), (20, 13), (17, 6, 23, 6))
        line((24, 9.5), (31, 9.5), color=GLINT, width=2)
        line((28, 18), (28, 23), color=GLINT, width=2.8)
        for x, y, r in ((13, 22, 4), (51, 23, 3)):
            if x == 51 and aid.endswith(("ouro", "diamante")):
                shape(GLINT, (51, 13), (53, 19), (58, 21), (53, 23),
                      (51, 29), (49, 23), (44, 21), (49, 19), width=1.8)
                continue
            shape(light, (x-r, y), (x-r, y-r, x, y-r), (x+r, y-r, x+r, y),
                  (x+r, y+r, x, y+r), (x-r, y+r, x-r, y), width=2.2)
        tick = [(22, 42), (29, 49), (42, 36)]
        line(*tick, width=8)
        line(*tick, color=GLINT, width=3.6)
    elif aid in LEGACY_IDS:
        # Commemorative cup and a broad ivory date plaque. The digits are
        # paths too, so SVG and PNG need no font lookup at thumbnail size.
        year = aid[-4:]
        enamel, shade = {"2025": (ROSE, RED), "2026": (MINT, TEAL), "2027": (VIOLET, "#6952CD")}[year]
        shape(GOLD, (17, 42), (47, 42), (46, 54), (32, 59), (18, 54))
        paint(ORANGE, (32, 44), (45, 44), (44.5, 53), (32, 57))
        paint(CREAM, (28, 51), (36, 51), (32, 54.5))
        handle = [(46, 16), (60, 12, 55, 23), (53, 28, 45, 28)]
        line(*handle, width=9)
        line(*handle, color=GOLD, width=3)
        shape(enamel, (13, 13), (49, 13), (49, 29, 39, 34), (23, 34), (13, 29, 13, 13))
        paint(shade, (18, 25), (40, 29, 47, 16), (48, 26, 39, 31), (22, 31))
        shape("#89442F", (13, 13), (13, 7, 31, 7), (49, 7, 49, 13),
              (49, 18, 31, 18), (13, 18, 13, 13), width=2.5)
        line((21, 12), (24, 10.5, 29, 11), color=CREAM, width=2)
        line((19, 19), (20, 23), color=GLINT, width=2.5)
        shape(GOLD, *star(32, 24, 6), width=2)
        shape(CREAM, (10, 28.5), (54, 28.5), (58, 32.5), (58, 44.5), (54, 48.5),
              (10, 48.5), (6, 44.5), (6, 32.5))
        for x, digit in zip((11, 22.5, 34, 45.5), year):
            if digit == "2":
                line((x, 35), (x+1, 31, x+5, 33), (x+9, 35, x+5, 39),
                     (x, 44), (x+7, 44))
            elif digit == "0":
                line((x, 39), (x, 32.5, x+3.5, 32.5), (x+7, 32.5, x+7, 39),
                     (x+7, 44, x+3.5, 44), (x, 44, x, 39))
            elif digit == "5":
                line((x+7, 33), (x+1, 33), (x, 38), (x+8, 36, x+7, 41),
                     (x+6, 46, x, 43))
            elif digit == "6":
                line((x+6, 33), (x, 32, x, 40), (x, 44, x+3.5, 44), (x+7, 44, x+7, 41),
                     (x+7, 36, x, 39))
            elif digit == "7":
                line((x, 33), (x+7, 33), (x+2, 44))
    elif aid == "lenda_do_cafe":  # First anniversary cake
        shape(GOLD, *star(32, 14, 9))
        paint(ORANGE, (32, 14), (38, 13), (35, 15), (36, 19), (32, 17))
        line((32, 22), (32, 29), width=4)
        shape(GOLD, (12, 30), (52, 30), (52, 53), (12, 53))
        paint(ORANGE, (13.5, 39), (50.5, 39), (50.5, 49.5), (42, 49.5), (42, 46), (13.5, 46))
        shape(CREAM, (10, 32), (10, 25, 18, 25), (46, 25), (54, 25, 54, 32),
              (54, 36), (54, 43, 47, 40), (42, 34, 38, 39), (32, 46, 26, 39),
              (22, 34, 17, 40), (10, 43, 10, 36))
        shape(ROSE, (7, 51), (57, 51), (53, 57), (11, 57))
        paint("#F5B982", (38, 36.5), (49, 33, 48, 27), (53, 28, 52.5, 36),
              (52, 42, 47, 38), (44, 35, 38, 36.5))
        line((16, 32), (18, 29, 24, 30), color="#F6C590", width=2.5)
        line((15, 54), (25, 54), color=GLINT, width=2)
    elif aid == "cafeinado":  # Chat, not a second coffee cup
        shape(MINT, (7, 25), (7, 11, 22, 11), (42, 11), (57, 11, 57, 25),
              (57, 34), (57, 47, 43, 47), (31, 47), (17, 57), (18, 47),
              (7, 44, 7, 34))
        paint(TEAL, (9, 33), (14, 41, 28, 41), (43, 41), (54, 41, 55, 31),
              (56, 46, 42, 45.5), (30, 45.5), (19, 53), (20, 45.5), (9, 43, 9, 33))
        line((14, 23), (15, 17, 22, 17), color=CREAM)
        shape(GOLD, (34, 7), (20, 31), (31, 31), (26, 46), (46, 22), (35, 22), (42, 7))
        paint(ORANGE, (33, 29), (42, 24), (30, 39))
        paint(GLINT, (35, 9), (39, 9), (26, 24))
    elif aid == "voz_do_cafe":
        line((32, 45), (32, 54), width=8)
        shape(GOLD, (20, 57), (22, 51), (42, 51), (44, 57))
        shape(BLUE, (20, 18), (20, 6, 32, 6), (44, 6, 44, 18),
              (44, 28), (44, 40, 32, 40), (20, 40, 20, 28))
        paint("#487DD4", (22, 30), (40, 35, 40, 12), (44, 18, 42, 30),
              (41, 38, 32, 38), (24, 38, 22, 30))
        line((26, 15), (28, 10, 34, 11), color=GLINT, width=2.5)
        for y in (20, 26):
            line((21, y), (27, y))
            line((37, y), (43, y))
        arm = [(13, 27), (13, 46, 32, 46), (51, 46, 51, 27)]
        line(*arm, width=8)
        line(*arm, color=GOLD, width=3)
        line((13, 27), (13.5, 32), color=GLINT, width=2.5)
        line((25, 54), (32, 54), color=GLINT, width=2)
    elif aid == "criador_da_hatsu":
        shape(VIOLET, (10, 48), (10, 17), (10, 11, 16, 11),
              (48, 11), (54, 11, 54, 17), (54, 48))
        shape("#443665", (16, 17), (48, 17), (48, 42), (16, 42), width=2)
        paint("#64518E", (17, 18), (38, 18), (17, 37))
        paint("#30264F", (47, 24), (47, 41), (30, 41))
        line((15, 14), (24, 14), color=GLINT, width=2)
        line((25, 25), (20, 30), (25, 35), color=CREAM)
        line((39, 25), (44, 30), (39, 35), color=CREAM)
        line((34, 23), (30, 37), color=MINT)
        shape("#E4D4FF", (6, 47), (58, 47), (55, 54, 50, 54), (14, 54), (9, 54, 6, 47))
        paint(VIOLET, (34, 52.5), (47, 48.5), (55, 48.5), (54, 52.5, 49, 52.5))
        line((28, 48), (36, 48))
    elif aid == "maratonista":
        arch = [(11, 39), (9, 10, 32, 10), (55, 10, 53, 39)]
        line(*arch, width=10)
        line(*arch, color=ROSE, width=4)
        line((16, 18), (19, 13, 26, 11), color=GLINT, width=2)
        for sign in (-1, 1):
            x = 32 + sign * 17
            s = sign
            shape(GOLD, (x, 29), (x+9*s, 30), (x+10*s, 49), (x, 51))
            shape(ROSE, (x-5*s, 31), (x-5*s, 26, x+3*s, 28), (x+6*s, 30, x+6*s, 36),
                  (x+6*s, 50), (x+6*s, 55, x, 55), (x-5*s, 55, x-5*s, 50))
            paint(RED, (x-3.5*s, 45), (x+3*s, 47, x+4.5*s, 39),
                  (x+4.5*s, 49), (x+4.5*s, 54, x, 53.5), (x-3.5*s, 54, x-3.5*s, 50))
            line((x-1, 34), (x-1, 40), color=GLINT, width=2.5)
        for x, h in ((26, 4), (32, 10), (38, 6)):
            line((x, 40-h), (x, 40+h), width=6)
            line((x, 40-h), (x, 40+h), color=GOLD, width=2.5)
    elif aid == "primeiro_gole":
        for x, y in ((21, 10), (32, 6)):
            steam = [(x, 19), (x+5, 16, x+1, 13), (x-2, y+2, x+1, y)]
            line(*steam, width=6)
            line(*steam, color=CREAM, width=2.5)
        shape(GOLD, (43, 26), (60, 22, 57, 36), (55, 45, 42, 44), (42, 38), (51, 39, 51, 33),
              (51, 30, 43, 32))
        shape(CREAM, (10, 26), (10, 54, 29, 54), (47, 54, 47, 26))
        paint("#E7AC7D", (13, 34), (23, 51, 45, 35), (42, 52, 28, 52), (16, 51, 13, 34))
        shape("#935035", (10, 26), (10, 20, 28, 20), (47, 20, 47, 26), (47, 31, 28, 31),
              (10, 31, 10, 26), width=2.5)
        paint("#633034", (31, 29), (40, 28, 40, 23), (53, 28, 31, 29))
        line((18, 25), (21, 23.5, 25, 24), color=GLINT, width=2)
        shape(ROSE, (28, 37), (20, 30, 21, 40), (22, 43, 28, 47),
              (34, 43, 35, 40), (36, 30, 28, 37), width=2)
        shape(MINT, (7, 51), (53, 51), (49, 57, 43, 57), (17, 57), (11, 57, 7, 51))
        line((16, 54), (25, 54), color=GLINT, width=2)
    elif aid == "presenca_marcante":
        shape(CREAM, (9, 21), (55, 21), (55, 50), (55, 56, 49, 56),
              (15, 56), (9, 56, 9, 50))
        shape(ROSE, (9, 26), (9, 18), (9, 12, 15, 12), (49, 12), (55, 12, 55, 18), (55, 26))
        paint(RED, (10.5, 21), (41, 21), (53.5, 21, 53.5, 18), (53.5, 24.5), (10.5, 24.5))
        paint("#EDB985", (11, 50), (40, 50), (51, 50, 51, 35), (53.5, 27.5),
              (53.5, 49), (53.5, 54.5, 49, 54.5), (15, 54.5), (11, 54.5, 11, 50))
        for x in (21, 43):
            line((x, 8), (x, 17), width=8)
            line((x, 8), (x, 17), color=GOLD)
            line((x, 8), (x, 11), color=GLINT, width=2)
        line((25, 34), (40, 34), (31, 49), width=5)
    elif aid == "alma_da_guilda":
        shape(GOLD, (32, 6), (44, 13), (55, 15), (54, 46, 32, 58), (10, 46, 9, 15), (20, 13))
        paint(ORANGE, (32, 31), (53, 17), (51, 45, 32, 56))
        line((16, 16), (21, 15), (29, 10.5), color=GLINT, width=2.5)
        shape(TEAL, (32, 14), (48, 20), (46, 40, 32, 50), (18, 40, 16, 20), width=2.5)
        paint(MINT, (32, 16), (32, 48), (19, 39, 17.5, 21))
        shape(CREAM, (32, 19), (36, 28), (43, 30), (36, 34), (32, 43), (28, 34), (21, 30),
              (28, 28), width=2)
        paint(GOLD, (32, 30), (39, 30), (35, 33), (32, 40))
    elif aid == "campeao_de_eventos":
        for x, side in ((19, -1), (45, 1)):
            handle = [(x, 17), (x+10*side, 17), (x+10*side, 32, x, 32)]
            line(*handle, width=8)
            line(*handle, color=ORANGE)
        shape(GOLD, (28, 37), (36, 37), (36, 46), (43, 49), (21, 49), (28, 46))
        shape(GOLD, (15, 10), (49, 10), (49, 40, 32, 40), (15, 40, 15, 10))
        paint(ORANGE, (18, 21), (31, 43, 47, 16), (45, 38, 32, 38), (22, 38, 18, 21))
        shape(CREAM, *star(32, 23, 9), width=2)
        line((20, 15), (21, 22), color=GLINT, width=2.5)
        line((25, 13.5), (38, 13.5), color=GLINT, width=2)
        shape("#986042", (18, 49), (46, 49), (48, 56), (16, 56))
        line((26, 52.5), (38, 52.5), color=GOLD, width=2.5)
    elif aid == "apoiador_do_cafe":
        shape(ROSE, (32, 19), (19, 3, 8, 19), (0, 32, 32, 55),
              (64, 32, 56, 19), (45, 3, 32, 19))
        paint(RED, (14, 36), (35, 51, 56, 23), (56, 34, 32, 53))
        line((14, 25), (15, 18, 22, 19), color=GLINT, width=3.5)
        shape(CREAM, (36, 20), (39, 28), (47, 31), (39, 34), (36, 42), (33, 34),
              (25, 31), (33, 28), width=2)
        paint(GOLD, (36, 31), (43, 31), (38, 33), (36, 38))
    elif aid == "triplice_coroa":
        shape(ROSE, (15, 46), (5, 31, 7, 15), (17, 18, 22, 29),
              (21, 17, 34, 5), (33, 15, 40, 20), (44, 24, 42, 30),
              (49, 18, 57, 15), (59, 31, 49, 46))
        paint(RED, (9, 26), (21, 38, 32, 33), (47, 39, 55, 25),
              (54, 35, 47, 44), (17, 44))
        paint(GOLD, (18, 42), (12, 31, 12, 24), (23, 36), (27, 36, 27, 28),
              (27, 22, 32, 17), (40, 30, 38, 34), (41, 36), (52, 24), (47, 42))
        paint(GLINT, (29, 36), (32, 26), (35, 36))
        shape(GOLD, (13, 40), (32, 36, 51, 40), (49, 54), (32, 51, 15, 54))
        paint(ORANGE, (16, 49), (48, 47), (47.5, 52), (32, 49, 16.5, 52))
        line((18, 44), (22, 43.5), color=GLINT, width=2.5)
        shape(MINT, (32, 34), (41, 45), (32, 56), (23, 45), width=2.5)
        paint(TEAL, (32, 45), (39, 45), (32, 54), (25, 45))
        paint(GLINT, (32, 38), (32, 45), (27, 45))
    elif aid == "coroa_do_cafe":
        for sign in (-1, 1):
            x = 32 + sign * 20
            shape(MINT, (x, 39), (x+10*sign, 33, x+4*sign, 21),
                  (x-6*sign, 28, x, 39), width=2.5)
            shape(MINT, (x-5*sign, 49), (x+7*sign, 47, x+6*sign, 35),
                  (x-5*sign, 37, x-5*sign, 49), width=2.5)
            shape(MINT, (x-19*sign, 54), (x-9*sign, 43, x+1*sign, 49),
                  (x-7*sign, 61, x-19*sign, 54), width=2.5)
        shape("#C66A3D", (20, 45), (12, 37, 22, 24), (32, 12, 43, 20),
              (53, 28, 43, 41), (33, 53, 20, 45))
        paint("#77383A", (22, 44), (39, 38, 40, 21), (51, 29, 41, 40), (32, 50, 22, 44))
        line((23, 42), (32, 40, 31, 33), (30, 26, 40, 23), color=CREAM, width=3.5)
        line((22, 32), (23, 28, 27, 26), color=GOLD, width=2.5)
        shape(GOLD, (21, 20), (17, 7), (27, 12), (32, 5), (37, 12),
              (47, 7), (43, 20), (32, 17, 21, 20), width=2.5)
        paint(ORANGE, (22, 18), (21, 14), (42, 14), (42, 18), (32, 15, 22, 18))
        paint(GLINT, (32, 9), (35, 13), (32, 16), (29, 13))
    elif aid == "casa_sempre_aberta":
        shape(TEAL, (10, 19), (54, 19), (54, 54), (10, 54))
        paint(MINT, (12, 25), (52, 25), (12, 49))
        shape(GOLD, (15, 31), (28, 31), (28, 44), (15, 44), width=2.5)
        paint(GLINT, (16.5, 32.5), (25, 32.5), (16.5, 41))
        line((13, 45), (29, 45))
        shape(GOLD, (33, 54), (33, 30), (49, 30), (49, 54))
        paint(CREAM, (35, 32), (47, 32), (35, 50))
        shape(INK, (8, 53), (56, 53), (56, 56), (8, 56), width=2)
        shape("#995342", (48, 30), (40, 35), (40, 57), (48, 53), width=2.5)
        line((43, 45), (43, 46), color=GOLD, width=2)
        shape(ROSE, (6, 20), (13, 8), (51, 8), (58, 20),
              (58, 29, 48, 24), (42, 30, 37, 24), (32, 30, 27, 24),
              (22, 30, 16, 24), (6, 29, 6, 20))
        for sign in (-1, 1):
            x = 32 + sign * 5
            paint(CREAM, (x-sign, 9.5), (x+6*sign, 9.5), (x+10*sign, 20),
                  (x+10*sign, 28, x, 22))
        line((7, 20), (57, 20), width=2)
        line((15, 12), (12.5, 16), color=GLINT, width=2)
    elif aid == "tesouro_da_guilda":
        shape(GOLD, (9, 34), (9, 17), (9, 8, 19, 8), (45, 8),
              (55, 8, 55, 17), (55, 34))
        shape("#643241", (15, 30), (15, 18), (15, 14, 20, 14),
              (44, 14), (49, 14, 49, 18), (49, 30), width=2)
        line((17, 11), (29, 11), color=GLINT, width=2)
        for x, y, s in ((19, 27, -1), (32, 23, 1), (45, 27, -1)):
            shape("#BB623B", (x-6*s, y+6), (x-12*s, y, x-3*s, y-6),
                  (x+3*s, y-10, x+6*s, y-5), (x+12*s, y+2, x+3*s, y+7),
                  (x-2*s, y+10, x-6*s, y+6), width=2.5)
            line((x-4*s, y+4), (x, y+3, x, y), (x, y-3, x+4*s, y-4), color=CREAM, width=2)
        shape(GOLD, (7, 31), (57, 31), (54, 53), (10, 53))
        shape("#AA4A35", (16, 37), (48, 37), (47, 53), (17, 53), width=2)
        paint(ORANGE, (10, 43), (15, 43), (15, 51), (12, 51))
        paint(ORANGE, (49, 43), (54, 43), (52, 51), (49, 51))
        shape(TEAL, (32, 32), (43, 37), (42, 52, 32, 58), (22, 52, 21, 37), width=2.5)
        paint(MINT, (32, 34), (32, 56), (23, 50, 22.5, 38))
        shape(GOLD, *star(32, 44, 7), width=1.8)
    elif aid in GUARDIAN_ART:
        # One hourglass, with the rose and mint enamel of the two Café editions.
        shape("#593A66", (14, 11), (50, 11), (47, 26, 40, 32), (47, 38, 50, 53),
              (14, 53), (17, 38, 24, 32), (17, 26, 14, 11))
        shape(CREAM, (16, 12), (48, 12), (48, 24, 36, 32), (48, 40, 48, 52),
              (16, 52), (16, 40, 28, 32), (16, 24, 16, 12), width=2.5)
        paint(ROSE, (19, 17), (26, 13, 33, 17), (40, 20, 45, 17),
              (43, 24, 32, 31), (21, 24, 19, 17))
        paint(RED, (24, 23), (36, 24, 45, 17), (43, 24, 32, 31))
        line((24, 18.5), (27, 21.5), color=GLINT, width=2.5)
        paint(MINT, (18, 51), (20, 44, 26, 42), (32, 37), (38, 42),
              (44, 44, 46, 51))
        paint(TEAL, (21, 50), (33, 48, 38, 42), (44, 44, 46, 51))
        line((25, 46), (30, 42.5), color=GLINT, width=2)
        line((32, 31), (32, 34.5), color=RED, width=2.5)
        for y, sign in ((6, 1), (58, -1)):
            shape(GOLD, (15, y), (49, y), (53, y+4*sign), (50, y+7*sign),
                  (14, y+7*sign), (11, y+4*sign))
            paint(ORANGE, (30, y+5.5*sign), (46, y+1.5*sign), (49, y+2*sign),
                  (51, y+4*sign), (49, y+5.5*sign))
            line((17, y+3*sign), (25, y+3*sign), color=GLINT, width=2)
        if aid == "guardiao_do_legado":
            for x in (11, 53):
                shape(GOLD, (x, 22), (x+3, 29), (x+7, 32), (x+3, 35), (x, 42),
                      (x-3, 35), (x-7, 32), (x-3, 29), width=2.5)
                paint(GLINT, (x, 26), (x+1, 31), (x+4, 32), (x, 33), (x-4, 32))
        else:
            # Gilded wings and a violet jewel echo the third cup.
            for s in (-1, 1):
                x = 32 + 28*s
                shape(GOLD, (32, 32), (x-11*s, 25), (x, 17), (x, 26, x-5*s, 31),
                      (x-1*s, 30), (x-3*s, 39, x-9*s, 40), (x-6*s, 43),
                      (x-14*s, 44, 32, 32), width=2.5)
                paint(GLINT, (x-2*s, 22), (x-5*s, 30), (x-15*s, 32))
                paint(ORANGE, (x-5*s, 34), (x-12*s, 40), (x-18*s, 35))
            shape(GOLD, (32, 21), (43, 32), (32, 43), (21, 32), width=2.5)
            shape(VIOLET, (32, 25), (39, 32), (32, 39), (25, 32), width=1.6)
            paint("#6444CB", (26, 32), (38, 32), (32, 38))
            paint(GLINT, (32, 26), (32, 32), (26, 32))
    elif aid == "barista_mestre":
        shape(GOLD, (21, 22), (15, 18, 17, 8), (25, 17), (30, 5),
              (35, 17), (44, 8), (44, 16, 39, 22), (30, 19, 21, 22), width=2.5)
        paint(GLINT, (22, 20), (30, 18), (30, 11), (33, 18), (38, 20), (30, 18, 22, 20))
        handle = [(46, 30), (58, 26, 56, 35), (55, 44, 43, 44)]
        line(*handle, width=8)
        line(*handle, color=GOLD)
        shape("#151420", (10, 28), (48, 28), (47, 52, 30, 53), (12, 52, 10, 28))
        paint("#49415C", (12, 31), (24, 31), (21, 42, 27, 50), (14, 48, 12, 31))
        line((16, 35), (17, 40, 20, 42), color=GLINT, width=2.5)
        line((42, 36), (41, 44, 35, 47), color=GOLD, width=2)
        shape(GOLD, (10, 28), (10, 23, 29, 23), (48, 23, 48, 28), (48, 33, 29, 33),
              (10, 33, 10, 28), width=2.5)
        paint("#76392F", (16, 28), (29, 24, 42, 28), (29, 31, 16, 28))
        paint(GOLD, (29, 34), (32, 39), (37, 41), (32, 43), (29, 49), (26, 43), (21, 41), (26, 39))
        shape(GOLD, (7, 51), (53, 51), (51, 58, 42, 58), (18, 58), (9, 58, 7, 51))
        line((16, 54.5), (28, 54.5), color=GLINT, width=2)
    else:
        raise ValueError(aid)
    return shapes


def flatten(points):
    """Sample the SVG quadratic curves for Pillow."""
    x, y = points[0]
    yield x, y
    for segment in points[1:]:
        if len(segment) == 4:
            cx, cy, ex, ey = segment
            for i in range(1, 24):
                t = i / 24
                u = 1 - t
                yield (u*u*x + 2*u*t*cx + t*t*ex, u*u*y + 2*u*t*cy + t*t*ey)
        x, y = segment[-2:]
        yield x, y


def build_badge(aid):
    shapes = geometry(aid)
    image = Image.new("RGBA", (64 * SCALE, 64 * SCALE))
    draw = ImageDraw.Draw(image)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" '
           'stroke-linecap="round" stroke-linejoin="round">']
    # A common cream keyline follows each silhouette instead of a circular plate.
    for outline in (True, False):
        for points, fill, stroke, width in shapes:
            if outline:
                if not stroke:
                    continue
                stroke, width = CREAM, width + 4
                fill = CREAM if fill else None
            commands = [("M" if i == 0 else "L" if len(p) == 2 else "Q")
                        + " ".join(f"{n:.3g}" for n in p) for i, p in enumerate(points)]
            path = " ".join(commands) + (" Z" if fill else "")
            svg.append(f'  <path d="{path}" fill="{fill or "none"}" '
                       f'stroke="{stroke or "none"}" stroke-width="{width}"/>')
            coords = [(round(x*SCALE), round(y*SCALE)) for x, y in flatten(points)]
            if fill:
                draw.polygon(coords, fill)
                coords.append(coords[0])
            if stroke:
                draw.line(coords, stroke, round(width*SCALE), joint="curve")
                r = round(width*SCALE/2)
                for x, y in (coords[0], coords[-1]):
                    draw.ellipse((x-r, y-r, x+r, y+r), stroke)
    svg.append("</svg>")
    return "\n".join(svg) + "\n", image.resize((256, 256), Image.Resampling.LANCZOS)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assets = (*IDS, *TRIUMPH_IDS, *GUARDIAN_ART[1:], *LEGACY_IDS, *SPECIAL_ART)
    for aid in assets:
        svg, image = build_badge(aid)
        (OUT / f"{aid}.svg").write_text(svg, encoding="utf-8", newline="\n")
        image.save(OUT / f"{aid}.png", optimize=True)
    print(f"Built {len(assets)} SVG/PNG badge pairs in {OUT}")


IDS = ("lenda_do_cafe", "cafeinado", "voz_do_cafe", "criador_da_hatsu", "maratonista",
       "primeiro_gole", "presenca_marcante", "alma_da_guilda", "campeao_de_eventos", "apoiador_do_cafe",
       "tesouro_da_guilda", "barista_mestre")
TRIUMPH_IDS = ("triplice_coroa", "coroa_do_cafe", "casa_sempre_aberta", "guardiao_do_legado")
GUARDIAN_ART = ("guardiao_do_legado", "guardiao_do_legado_2")
LEGACY_IDS = ("legado_do_cafe_2025", "legado_do_cafe_2026", "legado_do_cafe_2027")

if __name__ == "__main__":
    main()
