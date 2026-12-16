#!/usr/bin/env python3
"""Sofa Fluff Denial — an original editorial-cartoon scene, drawn from scratch.

A golden retriever sits proudly (halo and all) in the middle of an exploded
sofa's cushion fluff, looking anywhere but at the evidence. Pure Python
standard library: shapes are rasterised into a 2048x2048 supersampled buffer
with scanline span fills, box-downsampled to 1024x1024, and written as a PNG
with a hand-rolled zlib/struct encoder. No network, no assets, deterministic.
"""
import math
import os
import random
import struct
import zlib

W = 1024          # final image size (square)
SS = 2            # supersampling factor for anti-aliased edges
S = W * SS        # internal buffer size

# ---- palette -------------------------------------------------------------
INK = (74, 44, 32)          # warm brown outline
WALL_TOP = (250, 231, 199)
WALL_BOT = (246, 205, 164)
FLOOR = (176, 118, 74)
FLOOR_D = (146, 94, 56)
RUG = (38, 122, 128)
RUG_D = (28, 96, 104)
SOFA = (43, 132, 140)
SOFA_L = (66, 156, 162)
SOFA_D = (30, 100, 110)
SOFA_XD = (22, 76, 86)
FLUFF = (255, 252, 244)
FLUFF_SH = (226, 224, 214)
FLUFF_LINE = (196, 190, 176)
GOLD = (232, 164, 76)       # retriever coat
GOLD_L = (246, 192, 106)
GOLD_D = (196, 124, 50)
CREAM = (252, 232, 196)
EAR = (176, 104, 44)
NOSE = (62, 40, 38)
PINK = (244, 150, 148)
TONGUE = (238, 120, 130)
RED = (198, 62, 58)
HALO = (250, 196, 64)
SKY = (168, 216, 238)
LEAF = (84, 150, 84)
LEAF_D = (58, 118, 64)
WHITE = (255, 255, 255)


class Canvas:
    """Scanline span-fill rasteriser over an RGB bytearray (2048x2048)."""

    def __init__(self):
        self.buf = bytearray(S * S * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= S:
            return
        x0 = max(0, int(x0))
        x1 = min(S - 1, int(x1))
        if x1 < x0:
            return
        i = (y * S + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, color):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, x * SS, (x + w) * SS - 1, color)

    def ellipse(self, cx, cy, rx, ry, color, outline=None, ow=4.5):
        if outline:
            self.ellipse(cx, cy, rx + ow, ry + ow, outline)
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, (cx - dx) * SS, (cx + dx) * SS, color)

    def rrect(self, x, y, w, h, r, color, outline=None, ow=4.5):
        if outline:
            self.rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, outline)
        for yy in range(int(y * SS), int((y + h) * SS)):
            py = yy / SS
            inset = 0.0
            if py < y + r:
                inset = r - math.sqrt(max(0.0, r * r - (py - (y + r)) ** 2))
            elif py > y + h - r:
                inset = r - math.sqrt(max(0.0, r * r - (py - (y + h - r)) ** 2))
            self._span(yy, (x + inset) * SS, (x + w - inset) * SS, color)

    def polygon(self, pts, color, outline=None, ow=4.5):
        if outline:
            cx = sum(p[0] for p in pts) / len(pts)
            cy = sum(p[1] for p in pts) / len(pts)
            big = []
            for px, py in pts:
                d = math.hypot(px - cx, py - cy) or 1.0
                big.append((px + (px - cx) / d * ow, py + (py - cy) / d * ow))
            self.polygon(big, outline)
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            py = yy / SS
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= py < y2) or (y2 <= py < y1):
                    xs.append(x1 + (py - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, xs[i] * SS, xs[i + 1] * SS, color)

    def blob(self, cx, cy, rx, ry, rot_deg, color, outline=None, ow=4.5):
        """Rotated ellipse as a polygon (ears, cheeks, shading)."""
        rot = math.radians(rot_deg)
        pts = []
        for i in range(48):
            a = 2 * math.pi * i / 48
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * math.cos(rot) - ey * math.sin(rot),
                        cy + ex * math.sin(rot) + ey * math.cos(rot)))
        self.polygon(pts, color, outline, ow)

    def line(self, p1, p2, width, color):
        steps = max(2, int(math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(p1[0] + (p2[0] - p1[0]) * t,
                         p1[1] + (p2[1] - p1[1]) * t,
                         width / 2, width / 2, color)

    def polyline(self, pts, width, color):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        prev = None
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev, p, width, color)
            prev = p


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---- scene pieces --------------------------------------------------------

def fluff(c, cx, cy, scale, rng, flat=0.72):
    """One cushion-stuffing cloud: outlined puffs, shaded underside."""
    puffs = []
    n = rng.randint(5, 8)
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.3, 0.3)
        d = scale * rng.uniform(0.35, 0.62)
        puffs.append((cx + d * math.cos(a), cy + d * math.sin(a) * flat,
                      scale * rng.uniform(0.42, 0.62)))
    puffs.append((cx, cy - scale * 0.12, scale * 0.66))
    for px, py, pr in puffs:                       # outline pass
        c.ellipse(px, py, pr + 3.2, (pr + 3.2) * flat + 2, FLUFF_LINE)
    for px, py, pr in puffs:                       # fill pass
        c.ellipse(px, py, pr, pr * flat, FLUFF)
    for px, py, pr in puffs[:3]:                   # soft shade + swirl
        c.arc(px, py + pr * 0.18, pr * 0.55, pr * 0.34, 15, 150, 3.2, FLUFF_SH)
    c.arc(cx, cy, scale * 0.3, scale * 0.2, 200, 340, 3.2, FLUFF_SH)


def star(c, cx, cy, r, color=HALO):
    pts = []
    for i in range(8):
        a = math.pi * i / 4 - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.34
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    c.polygon(pts, color)


def room(c, rng):
    for y in range(0, 712, 4):                     # warm wall gradient
        c.rect(0, y, W, 4, lerp(WALL_TOP, WALL_BOT, y / 712))
    c.rect(0, 700, W, 14, (214, 164, 116))         # skirting
    c.rect(0, 714, W, W - 714, FLOOR)              # floor
    for i in range(9):                             # perspective plank seams
        x = -260 + i * 190
        c.line((512 + (x - 512) * 0.55, 714), (x, 1024), 4, FLOOR_D)
    for y, wdt in ((770, 3), (845, 4), (940, 5)):
        c.rect(0, y, W, wdt, FLOOR_D)
    # window, top-left, with a very innocent sunny day outside
    c.rrect(64, 66, 238, 300, 14, WHITE, INK, 5)
    c.rrect(82, 84, 202, 264, 8, SKY)
    c.ellipse(226, 150, 34, 34, (252, 214, 92))
    fluff(c, 140, 150, 34, rng, flat=0.6)
    fluff(c, 238, 248, 26, rng, flat=0.6)
    c.rect(176, 84, 10, 264, WHITE)
    c.rect(82, 206, 202, 10, WHITE)
    c.polygon([(64, 66), (118, 66), (104, 366), (64, 366)], RED, INK, 4)
    c.polygon([(302, 66), (248, 66), (262, 366), (302, 366)], RED, INK, 4)
    for x in (84, 100, 266, 282):                  # curtain folds
        c.line((x, 84), (x - 4, 348), 4, (160, 44, 44))
    # picture frame, knocked crooked by the "accident"
    cx, cy, rot = 836, 196, math.radians(11)
    def rp(dx, dy):
        return (cx + dx * math.cos(rot) - dy * math.sin(rot),
                cy + dx * math.sin(rot) + dy * math.cos(rot))
    c.polygon([rp(-118, -92), rp(118, -92), rp(118, 92), rp(-118, 92)],
              (146, 94, 56), INK, 5)
    c.polygon([rp(-96, -70), rp(96, -70), rp(96, 70), rp(-96, 70)], (190, 226, 200))
    c.ellipse(*rp(48, -34), 24, 24, (252, 214, 92))
    c.polygon([rp(-96, 70), rp(-30, -6), rp(28, 70)], LEAF)
    c.polygon([rp(-8, 70), rp(52, 6), rp(96, 70)], LEAF_D)
    # rug the crime scene sits on
    c.ellipse(512, 884, 448, 128, RUG, INK, 5)
    c.ellipse(512, 884, 392, 104, RUG_D)
    c.ellipse(512, 884, 330, 82, RUG)
    for i in range(14):
        a = 2 * math.pi * i / 14
        c.ellipse(512 + 360 * math.cos(a), 884 + 93 * math.sin(a), 9, 6, HALO)


def sofa(c, rng):
    c.ellipse(512, 806, 430, 52, (120, 76, 44))    # ground shadow
    for x in (196, 788):                           # stubby legs
        c.rrect(x, 742, 40, 58, 8, (110, 70, 42), INK, 4)
    c.rrect(150, 338, 724, 330, 76, SOFA, INK, 6)  # backrest shell
    c.rrect(150, 338, 724, 66, 33, SOFA_L)         # top light
    # back cushions
    c.rrect(196, 392, 300, 238, 44, SOFA_L, SOFA_XD, 5)
    c.rrect(528, 392, 300, 238, 44, SOFA_L, SOFA_XD, 5)
    for bx in (270, 346, 422, 602, 678, 754):      # button tufts
        for by in (452, 548):
            c.ellipse(bx, by, 8, 8, SOFA_D)
    # LEFT back cushion: ripped wide open, stuffing erupting
    tear = [(252, 470), (318, 428), (392, 452), (438, 516), (404, 592),
            (322, 618), (258, 578), (232, 520)]
    c.polygon(tear, SOFA_XD, INK, 4)
    fluff(c, 336, 516, 96, rng)
    fluff(c, 262, 452, 52, rng)
    fluff(c, 424, 468, 48, rng)
    for flap in ([(252, 470), (196, 420), (300, 428)],
                 [(404, 592), (452, 646), (322, 618)],
                 [(232, 520), (176, 548), (258, 578)]):
        c.polygon(flap, SOFA_D, INK, 4)            # torn fabric flaps
    for i in range(7):                             # burst stitching
        x = 252 + i * 30
        c.line((x, 432 + (i % 2) * 8), (x + 14, 424 + (i % 2) * 8), 4, CREAM)
    # RIGHT back cushion torn too, beside the suspect's ear where all can see
    c.polygon([(700, 452), (776, 430), (822, 492), (788, 562), (706, 552),
               (678, 500)], SOFA_XD, INK, 4)
    fluff(c, 752, 498, 58, rng)
    fluff(c, 700, 438, 36, rng)
    c.polygon([(776, 430), (836, 404), (822, 492)], SOFA_D, INK, 4)
    # a sprung spring, boinging out of the right cushion
    spring = [(742 + (24 if i % 2 else -24), 470 - i * 16) for i in range(6)]
    c.polyline(spring, 7, (150, 156, 164))
    c.polyline(spring, 3, (210, 216, 224))
    fluff(c, 742, 372, 34, rng)
    # explosion burst lines radiating from both tears
    for bx, by, angs in ((300, 430, (205, 235, 262)), (770, 420, (288, 315, 342))):
        for ang in angs:
            rad = math.radians(ang)
            c.line((bx + 66 * math.cos(rad), by + 66 * math.sin(rad)),
                   (bx + 104 * math.cos(rad), by + 104 * math.sin(rad)),
                   7, (214, 150, 74))
    # seat cushions (right one torn too, left one missing entirely)
    c.rrect(196, 622, 300, 104, 36, SOFA_D, SOFA_XD, 5)   # bare seat base
    c.rrect(528, 612, 300, 114, 38, SOFA_L, SOFA_XD, 5)
    c.polygon([(596, 664), (668, 632), (748, 656), (724, 714), (626, 718)],
              SOFA_XD, INK, 4)
    fluff(c, 676, 676, 62, rng)
    fluff(c, 330, 668, 56, rng)                    # stuffing where cushion was
    # arms
    c.rrect(104, 470, 122, 292, 52, SOFA, INK, 6)
    c.rrect(798, 470, 122, 292, 52, SOFA, INK, 6)
    c.rrect(104, 470, 122, 54, 27, SOFA_L)
    c.rrect(798, 470, 122, 54, 27, SOFA_L)
    fluff(c, 164, 486, 40, rng)                    # fluff perched on arms
    fluff(c, 862, 492, 46, rng)
    # the missing seat cushion, slumped on the floor at left, gutted
    c.polygon([(66, 838), (268, 796), (330, 884), (128, 934)], SOFA_L, INK, 6)
    c.polygon([(120, 856), (232, 832), (272, 884), (160, 910)], SOFA_XD, INK, 4)
    fluff(c, 198, 868, 58, rng)


def dog(c, rng):
    """The suspect. Sitting very proudly. Has never met this sofa."""
    c.ellipse(512, 918, 238, 40, (24, 84, 92))     # contact shadow on rug
    # tail curled round the right side, tip wagging, fluff stuck to it
    tail = [(640, 838), (724, 866), (792, 852), (830, 800), (840, 744)]
    c.polyline(tail, 64, INK)
    c.polyline(tail, 52, GOLD)
    c.polyline(tail[1:], 24, GOLD_L)
    for tx, ty in ((760, 872), (806, 838), (838, 788)):   # feathering
        c.line((tx, ty), (tx + 22, ty + 16), 5, GOLD_D)
    fluff(c, 838, 730, 34, rng)
    # haunches + splayed hind paws
    c.blob(376, 806, 104, 118, 18, GOLD, INK, 6)
    c.blob(648, 806, 104, 118, -18, GOLD, INK, 6)
    c.blob(352, 820, 62, 84, 18, GOLD_D)
    c.blob(672, 820, 62, 84, -18, GOLD_D)
    for px, flip in ((318, -1), (706, 1)):
        c.ellipse(px, 912, 74, 36, GOLD_L, INK, 5)
        for t in (-34, 0, 34):
            c.line((px + t, 892), (px + t + flip * 4, 916), 4, GOLD_D)
    # torso: proud, upright, chest out
    c.polygon([(408, 596), (616, 596), (668, 856), (356, 856)], GOLD, INK, 6)
    c.ellipse(512, 726, 158, 152, GOLD)
    c.blob(606, 724, 52, 128, -8, GOLD_D)          # side shading
    c.blob(512, 730, 96, 138, 0, CREAM)            # cream chest bib
    for i in range(5):                             # chest fur zigzags
        y = 648 + i * 40
        c.polyline([(466, y), (492, y + 22), (512, y + 4), (532, y + 22),
                    (558, y)], 5, (238, 210, 160))
    # front legs planted straight, paws together like a good boy
    for lx in (446, 578):
        c.rrect(lx - 34, 726, 68, 168, 30, GOLD, INK, 5)
        c.rrect(lx - 34, 726, 24, 168, 12, GOLD_L)
        c.ellipse(lx, 902, 52, 30, GOLD_L, INK, 5)
        for t in (-20, 0, 20):
            c.line((lx + t, 886), (lx + t, 908), 4, GOLD_D)
    # collar + tag (a respectable citizen)
    c.arc(512, 566, 104, 62, 18, 162, 26, INK)
    c.arc(512, 566, 104, 62, 18, 162, 18, RED)
    c.ellipse(512, 640, 20, 20, HALO, INK, 4)
    star(c, 512, 640, 11, (198, 140, 40))
    # ears first (behind head), long and silky
    c.blob(382, 512, 56, 128, 14, EAR, INK, 6)
    c.blob(642, 512, 56, 128, -14, EAR, INK, 6)
    c.blob(392, 540, 30, 92, 14, GOLD_D)
    c.blob(632, 540, 30, 92, -14, GOLD_D)
    # head, chin high
    c.ellipse(512, 478, 146, 132, GOLD, INK, 6)
    c.blob(512, 408, 104, 62, 0, GOLD_L)           # forehead light
    c.blob(420, 540, 52, 44, 0, GOLD_L)            # cheeks
    c.blob(604, 540, 52, 44, 0, GOLD_L)
    c.ellipse(404, 556, 30, 17, PINK)              # blush: caught, but cute
    c.ellipse(620, 556, 30, 17, PINK)
    # muzzle
    c.ellipse(512, 552, 84, 62, CREAM, INK, 5)
    c.ellipse(512, 516, 42, 30, NOSE, INK, 4)
    c.ellipse(496, 504, 15, 9, (140, 104, 98))     # nose shine
    c.line((512, 546), (512, 566), 5, INK)
    c.arc(478, 552, 34, 26, 8, 96, 6, INK)         # smug little smile
    c.arc(546, 552, 34, 26, 84, 172, 6, INK)
    c.polygon([(496, 580), (528, 580), (522, 614), (502, 614)], TONGUE, INK, 4)
    c.line((512, 586), (512, 606), 4, (206, 92, 104))
    # eyes looking pointedly UP and AWAY from the evidence
    for ex in (448, 576):
        c.ellipse(ex, 462, 31, 36, WHITE, INK, 5)
        c.ellipse(ex + 13, 446, 16, 19, (52, 34, 28))   # pupil: up-right
        c.ellipse(ex + 18, 439, 6, 6, WHITE)
        c.arc(ex, 452, 34, 34, 196, 322, 7, INK)         # heavy innocent lid
    c.arc(448, 412, 40, 20, 198, 330, 8, EAR)      # raised brows: "who, me?"
    c.arc(576, 412, 40, 20, 210, 342, 8, EAR)
    # halo, tilted — it slipped during the totally unrelated incident
    pts = []
    for i in range(49):
        a = 2 * math.pi * i / 48
        ex, ey = 92 * math.cos(a), 26 * math.sin(a)
        rot = math.radians(-9)
        pts.append((512 + ex * math.cos(rot) - ey * math.sin(rot),
                    318 + ex * math.sin(rot) + ey * math.cos(rot)))
    c.polyline(pts, 17, (198, 140, 40))
    c.polyline(pts, 10, HALO)
    for sx, sy, sr in ((372, 300, 20), (656, 286, 24), (700, 356, 15),
                       (330, 372, 14)):
        star(c, sx, sy, sr)
    # the giveaway: fluff on his head, and one piece ON his nose
    fluff(c, 448, 362, 40, rng)
    fluff(c, 548, 500, 20, rng)


def foreground(c, rng):
    # toppled plant at left, lamp leaning at right: collateral innocence
    c.polygon([(38, 724), (112, 724), (98, 792), (52, 792)], (188, 96, 62), INK, 5)
    c.rect(32, 706, 86, 24, (206, 112, 72))
    for a, ln in ((-70, 96), (-38, 122), (-6, 132), (26, 112), (56, 88)):
        rad = math.radians(a - 90)
        tip = (75 + ln * math.cos(rad), 712 + ln * math.sin(rad))
        c.line((75, 712), tip, 9, LEAF_D)
        c.blob(tip[0], tip[1], 17, 34, a, LEAF, INK, 3.5)
    c.line((948, 796), (918, 560), 12, INK)        # leaning floor lamp
    c.polygon([(856, 560), (972, 528), (1002, 618), (886, 652)],
              (250, 206, 110), INK, 5)
    c.polygon([(886, 652), (1002, 618), (986, 600), (900, 628)],
              (252, 228, 160), INK, 3.5)           # shade underside glow
    c.ellipse(944, 622, 17, 13, (255, 244, 196), INK, 3.5)   # bulb
    c.line((880, 566), (896, 646), 4, (214, 164, 74))
    c.line((948, 546), (964, 626), 4, (214, 164, 74))
    c.ellipse(948, 800, 52, 14, INK)
    fluff(c, 928, 540, 30, rng)                    # fluff landed on the shade
    # paw-print trail in spilled stuffing, sofa -> suspect
    for px, py, s in ((196, 776, 14), (240, 824, 16), (272, 876, 18)):
        c.ellipse(px, py, s, s * 0.82, FLUFF_SH)
        for t in (-1, 0, 1):
            c.ellipse(px + t * s * 0.85, py - s * 1.05, s * 0.42, s * 0.5,
                      FLUFF_SH)
    # fluff EVERYWHERE: floor piles, drifting puffs, one mid-air explosion
    piles = [(150, 952, 74), (330, 972, 62), (700, 966, 70), (884, 946, 78),
             (96, 852, 52), (936, 856, 56), (512, 978, 58), (238, 884, 44),
             (792, 884, 46)]
    for px, py, ps in piles:
        fluff(c, px, py, ps, rng)
    drifting = [(128, 300, 30), (206, 196, 24), (884, 330, 34), (796, 120, 26),
                (640, 210, 22), (372, 150, 20), (96, 470, 28), (940, 452, 30),
                (512, 120, 24), (700, 420, 24), (300, 330, 22)]
    for px, py, ps in drifting:
        fluff(c, px, py, ps, rng, flat=0.8)
    for px, py in ((168, 386), (856, 404), (612, 140)):   # drift motion arcs
        c.arc(px, py, 44, 20, 150, 300, 4, FLUFF_LINE)
    # a few loose feathers of stuffing still falling
    for px, py in ((430, 250), (596, 268), (250, 540), (770, 560), (150, 620)):
        c.blob(px, py, 22, 10, rng.randint(-40, 40), FLUFF, FLUFF_LINE, 3)


def write_png(c, path):
    """Box-downsample 2048->1024 and encode PNG (zlib + struct, stdlib)."""
    raw = bytearray()
    buf = c.buf
    row = S * 3
    for y in range(W):
        raw.append(0)                              # filter: none
        top = (2 * y) * row
        bot = top + row
        line = bytearray(W * 3)
        for x in range(W):
            i = top + x * 6
            j = bot + x * 6
            o = x * 3
            line[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            line[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
            line[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
        raw += line

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    rng = random.Random(20261216)                  # deterministic scene
    c = Canvas()
    room(c, rng)
    sofa(c, rng)
    dog(c, rng)
    foreground(c, rng)
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
    except OSError:
        out = "entry.png"                          # local preview fallback
    size = write_png(c, out)
    print(f"wrote {out}: {W}x{W}, {size} bytes")


if __name__ == "__main__":
    main()
