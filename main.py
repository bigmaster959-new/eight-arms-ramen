#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot.

A wordless, original illustration drawn entirely with the Python standard
library: a focused octopus chef in a headband runs a busy ramen counter,
every one of its eight arms doing a different job at the same time --
holding a pot lid, fanning the flames, serving a bowl, stirring the big
pot, lifting noodles with chopsticks, sprinkling spring onions, pouring
chilli oil, and wiping sweat away with a towel.

The picture is rendered at twice the final size and box-downscaled for
clean edges, then encoded as a PNG by hand (zlib + struct only).
"""

import math
import os
import struct
import zlib

W = 1024          # final image size (square)
SS = 2            # supersampling factor
S = W * SS        # working canvas size

buf = bytearray(S * S * 3)


# --------------------------------------------------------------------------
# low level raster helpers (all coordinates are in final-image units)
# --------------------------------------------------------------------------

def _span(y, x0, x1, rgb, alpha=255):
    """Fill one horizontal run on working-canvas row y (already scaled)."""
    if y < 0 or y >= S:
        return
    x0 = max(0, x0)
    x1 = min(S - 1, x1)
    if x1 < x0:
        return
    i = (y * S + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        buf[i:i + n * 3] = bytes(rgb) * n
    else:
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = rgb
        for k in range(i, i + n * 3, 3):
            buf[k] = int(buf[k] * ia + r * a)
            buf[k + 1] = int(buf[k + 1] * ia + g * a)
            buf[k + 2] = int(buf[k + 2] * ia + b * a)


def rect(x, y, w, h, rgb, alpha=255):
    x0, x1 = int(x * SS), int((x + w) * SS) - 1
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, x0, x1, rgb, alpha)


def ellipse(cx, cy, rx, ry, rgb, alpha=255):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0, y1 = int(cy - ry), int(cy + ry)
    for yy in range(y0, y1 + 1):
        t = (yy - cy) / ry if ry else 0.0
        if abs(t) > 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        _span(yy, int(cx - dx), int(cx + dx), rgb, alpha)


def circle(cx, cy, r, rgb, alpha=255):
    ellipse(cx, cy, r, r, rgb, alpha)


def polygon(points, rgb, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for yy in range(y0, y1 + 1):
        nodes = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= yy < y2p) or (y2p <= yy < y1p):
                nodes.append(x1 + (yy - y1p) / (y2p - y1p) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(yy, int(nodes[i]), int(nodes[i + 1]), rgb, alpha)


def thick_line(p1, p2, width, rgb, alpha=255):
    """A capsule from p1 to p2."""
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
    polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
             (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], rgb, alpha)
    circle(x1, y1, width / 2.0, rgb, alpha)
    circle(x2, y2, width / 2.0, rgb, alpha)


def bezier(p0, p1, p2, p3, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def curve(points, width, rgb, alpha=255, taper=1.0):
    """Stroke a polyline; taper<1 shrinks the width toward the end."""
    n = len(points) - 1
    for i in range(n):
        w = width * (1.0 - (1.0 - taper) * i / max(n, 1))
        thick_line(points[i], points[i + 1], w, rgb, alpha)


def arc(cx, cy, r, a0, a1, width, rgb, alpha=255, ry=None):
    steps = max(12, int(abs(a1 - a0) * r / 4))
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + r * math.cos(a), cy + (ry or r) * math.sin(a)))
    curve(pts, width, rgb, alpha)


def lerp(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


# --------------------------------------------------------------------------
# palette
# --------------------------------------------------------------------------

WALL_TOP = (94, 44, 34)
WALL_BOT = (168, 92, 52)
WOOD_DARK = (92, 52, 30)
WOOD = (138, 84, 46)
WOOD_LIGHT = (186, 124, 70)
CREAM = (250, 238, 214)
LANTERN = (255, 176, 72)
LANTERN_RED = (214, 64, 44)
SKIN = (244, 124, 96)        # octopus coral
SKIN_DARK = (198, 82, 66)
SKIN_LIGHT = (255, 170, 138)
SUCKER = (255, 214, 190)
INK = (52, 30, 28)
BROTH = (246, 178, 84)
BROTH_DEEP = (224, 132, 52)
NOODLE = (252, 214, 128)
NOODLE_DARK = (232, 178, 92)
GREEN = (84, 168, 84)
GREEN_DARK = (52, 128, 66)
EGG_WHITE = (255, 248, 232)
YOLK = (250, 166, 40)
CHILLI = (206, 48, 36)
STEEL = (196, 202, 210)
STEEL_DARK = (120, 128, 140)
BOWL_BLUE = (44, 84, 140)
BOWL_RED = (178, 52, 44)


# --------------------------------------------------------------------------
# scene pieces
# --------------------------------------------------------------------------

def background():
    # warm wall gradient
    for y in range(0, 1024, 4):
        rect(0, y, 1024, 4, lerp(WALL_TOP, WALL_BOT, y / 1024.0))
    # vertical wooden slats on the wall
    for x in range(0, 1024, 86):
        rect(x, 0, 5, 720, (0, 0, 0), alpha=46)
        rect(x + 5, 0, 3, 720, (255, 220, 170), alpha=26)
    # big soft warm glow behind the chef
    for r, a in ((480, 15), (412, 17), (344, 19), (276, 21), (208, 23)):
        ellipse(512, 430, r, r * 0.82, (255, 196, 110), alpha=a)
    # noren-style curtain band across the top (plain cloth, no lettering)
    for i, x in enumerate(range(-10, 1030, 148)):
        shade = (146, 52, 44) if i % 2 == 0 else (162, 62, 48)
        rect(x, 0, 140, 108, shade)
        rect(x, 100, 140, 8, (110, 36, 32))
        ellipse(x + 70, 52, 26, 26, (250, 226, 190), alpha=90)
    rect(0, 108, 1024, 10, WOOD_DARK)
    # hanging paper lanterns
    for cx, cy, r, col in ((120, 205, 52, LANTERN), (905, 195, 58, LANTERN),
                           (770, 150, 38, LANTERN_RED)):
        thick_line((cx, 112), (cx, cy - r), 4, INK)
        for rr, a in ((r * 2.1, 22), (r * 1.55, 30)):
            circle(cx, cy, rr, (255, 190, 96), alpha=a)
        ellipse(cx, cy, r, r * 0.88, col)
        for t in (-0.55, -0.28, 0.0, 0.28, 0.55):
            arc(cx, cy, r * math.cos(t * 1.2), -1.25, 1.25, 3,
                lerp(col, (120, 40, 20), 0.45), ry=r * 0.88)
        rect(cx - 16, cy - r * 0.88 - 8, 32, 12, WOOD_DARK)
        rect(cx - 16, cy + r * 0.88 - 4, 32, 12, WOOD_DARK)
    # back shelf with jars and stacked bowls (left) and bottles (right)
    rect(28, 392, 210, 14, WOOD_DARK)
    for i, (jx, col) in enumerate(((52, (214, 150, 84)), (108, (168, 96, 60)),
                                   (164, (226, 176, 104)))):
        rect(jx, 330, 42, 62, col)
        ellipse(jx + 21, 330, 21, 8, lerp(col, (255, 255, 255), 0.25))
        rect(jx + 6, 316, 30, 14, WOOD_DARK)
    rect(792, 392, 204, 14, WOOD_DARK)
    for bx, col in ((812, CHILLI), (856, (70, 130, 70)), (900, (240, 190, 80)),
                    (944, (90, 90, 150))):
        rect(bx, 332, 30, 60, col)
        rect(bx + 9, 312, 12, 22, col)
        rect(bx + 7, 304, 16, 10, INK)
        rect(bx + 5, 350, 20, 26, CREAM)


def steam(cx, cy, height, width, sway=26, alpha=58):
    """One curling ribbon of steam rising from (cx, cy).

    Kept translucent and strongly tapered so it reads as vapour rather
    than a solid white worm.
    """
    pts = bezier((cx, cy), (cx - sway, cy - height * 0.35),
                 (cx + sway, cy - height * 0.65), (cx - sway * 0.4, cy - height),
                 steps=30)
    curve(pts, width * 0.72, (255, 250, 240), alpha=alpha, taper=0.22)


def tentacle(p0, p1, p2, p3, w0=54, w1=30):
    """One octopus arm along a cubic bezier, tapering, with suckers."""
    pts = bezier(p0, p1, p2, p3, steps=44)
    # darker under-stroke gives a clean outline
    curve(pts, w0 + 13, SKIN_DARK, taper=(w1 + 13) / (w0 + 13))
    curve(pts, w0, SKIN, taper=w1 / w0)
    # glossy highlight along the upper side
    hi = [(x - 6, y - 9) for x, y in pts[4:-6]]
    curve(hi, w0 * 0.34, SKIN_LIGHT, alpha=150, taper=0.6)
    # suckers marching toward the tip
    for i in range(8, 42, 6):
        x, y = pts[i]
        r = 9.5 - i * 0.11
        circle(x + 7, y + 10, r, SUCKER)
        circle(x + 7, y + 10, r * 0.45, SKIN_DARK, alpha=140)
    return pts[-1]


def egg(cx, cy, r=26, tilt=0.0):
    ellipse(cx, cy, r, r * 0.78, EGG_WHITE)
    ellipse(cx, cy, r, r * 0.78, (0, 0, 0), alpha=0)  # keep shape simple
    circle(cx + tilt, cy - 2, r * 0.46, YOLK)
    circle(cx + tilt - r * 0.14, cy - r * 0.2, r * 0.15, (255, 214, 120))


def narutomaki(cx, cy, r=24):
    circle(cx, cy, r, (255, 246, 238))
    circle(cx, cy, r, (0, 0, 0), alpha=0)
    pts = []
    for i in range(61):
        t = i / 60.0
        a = t * math.pi * 5.0
        rr = r * 0.82 * t
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    curve(pts, 6.5, (244, 120, 150))


def bowl(cx, cy, r, body, rim=(250, 244, 228)):
    """A ramen bowl seen slightly from above; cy is the broth surface."""
    # foot and body
    polygon([(cx - r * 0.42, cy + r * 0.72), (cx + r * 0.42, cy + r * 0.72),
             (cx + r * 0.34, cy + r * 0.92), (cx - r * 0.34, cy + r * 0.92)],
            lerp(body, (0, 0, 0), 0.25))
    pts = []
    for i in range(41):
        a = math.pi * i / 40.0
        pts.append((cx + r * math.cos(a), cy + r * 0.78 * math.sin(a)))
    polygon([(cx - r, cy)] + pts + [(cx + r, cy)], body)
    # painted band + dots on the body
    arc(cx, cy, r * 0.86, 0.25, math.pi - 0.25, 7, rim, ry=r * 0.66)
    for t in (0.35, 0.5, 0.65):
        a = math.pi * t
        circle(cx + r * 0.68 * math.cos(a), cy + r * 0.52 * math.sin(a), 7, rim)
    # rim and broth
    ellipse(cx, cy, r, r * 0.30, rim)
    ellipse(cx, cy, r * 0.90, r * 0.255, BROTH)
    ellipse(cx - r * 0.3, cy - r * 0.05, r * 0.42, r * 0.11,
            (255, 214, 140), alpha=170)
    # toppings: egg, narutomaki, onion rings, oil drops
    egg(cx - r * 0.42, cy - r * 0.04, r * 0.24)
    narutomaki(cx + r * 0.45, cy + r * 0.03, r * 0.21)
    for dx, dy in ((-0.05, -0.10), (0.16, 0.08), (-0.18, 0.10), (0.02, 0.02)):
        arc(cx + r * dx, cy + r * dy, 8, 0, math.pi * 2, 5, GREEN)
    for dx, dy in ((-0.62, 0.10), (0.66, -0.08), (0.28, -0.13)):
        circle(cx + r * dx, cy + r * dy, 6, CHILLI, alpha=200)


def counter():
    # counter top slab
    polygon([(0, 706), (1024, 706), (1024, 752), (0, 752)], WOOD_LIGHT)
    rect(0, 706, 1024, 7, (232, 176, 112))
    for x in range(40, 1024, 128):
        rect(x, 713, 4, 36, WOOD, alpha=120)
    # front face with vertical boards and a warm shadow under the slab
    rect(0, 752, 1024, 272, WOOD)
    rect(0, 752, 1024, 26, (0, 0, 0), alpha=70)
    for x in range(0, 1024, 104):
        rect(x, 752, 6, 272, WOOD_DARK, alpha=150)
        rect(x + 6, 752, 3, 272, WOOD_LIGHT, alpha=70)
    # two round stools hinted at the very bottom corners
    for cx in (150, 874):
        ellipse(cx, 1006, 118, 30, (120, 62, 38))
        ellipse(cx, 996, 118, 30, (164, 92, 54))
        ellipse(cx, 992, 92, 21, (196, 122, 72))


def big_pot(cx, cy, r):
    """The steaming stock pot on the counter; cy is the broth surface."""
    # burner flame peeking under the pot
    for dx in (-0.55, -0.28, 0.0, 0.28, 0.55):
        fx = cx + r * dx
        polygon([(fx - 15, cy + r * 0.86), (fx, cy + r * 0.60),
                 (fx + 15, cy + r * 0.86)], (250, 140, 44))
        polygon([(fx - 8, cy + r * 0.86), (fx, cy + r * 0.68),
                 (fx + 8, cy + r * 0.86)], (255, 204, 92))
    # body
    polygon([(cx - r, cy), (cx + r, cy), (cx + r * 0.88, cy + r * 0.82),
             (cx - r * 0.88, cy + r * 0.82)], STEEL_DARK)
    polygon([(cx - r, cy), (cx - r * 0.25, cy), (cx - r * 0.34, cy + r * 0.82),
             (cx - r * 0.88, cy + r * 0.82)], STEEL)
    rect(cx - r * 0.93, cy + r * 0.30, r * 1.86, 9, (90, 98, 110), alpha=160)
    # side handles
    arc(cx - r - 4, cy + r * 0.30, 30, math.pi * 0.5, math.pi * 1.5, 13, STEEL_DARK)
    arc(cx + r + 4, cy + r * 0.30, 30, -math.pi * 0.5, math.pi * 0.5, 13, STEEL_DARK)
    # rim and bubbling broth
    ellipse(cx, cy, r, r * 0.27, (228, 232, 238))
    ellipse(cx, cy, r * 0.92, r * 0.235, BROTH_DEEP)
    ellipse(cx, cy - 3, r * 0.84, r * 0.20, BROTH)
    ellipse(cx - r * 0.34, cy - r * 0.05, r * 0.36, r * 0.075,
            (255, 222, 150), alpha=180)
    for dx, dy, rr in ((-0.55, 0.05, 13), (-0.2, -0.09, 10), (0.3, 0.08, 15),
                       (0.58, -0.04, 11), (0.05, 0.10, 9)):
        circle(cx + r * dx, cy + r * dy, rr, (255, 226, 160), alpha=210)
        circle(cx + r * dx - rr * 0.3, cy + r * dy - rr * 0.3, rr * 0.35,
                (255, 248, 220))
    egg(cx + r * 0.52, cy + r * 0.02, 30)
    narutomaki(cx - r * 0.62, cy - r * 0.02, 27)


def octopus_head(cx, cy):
    # body mass behind the counter
    ellipse(cx, cy + 210, 205, 190, SKIN)
    ellipse(cx, cy + 210, 205, 190, SKIN_DARK, alpha=0)
    # head dome
    ellipse(cx, cy, 196, 182, SKIN)
    ellipse(cx - 62, cy - 74, 104, 76, SKIN_LIGHT, alpha=150)
    # speckles
    for dx, dy, r in ((-150, -30, 13), (158, -52, 11), (-128, 66, 10),
                      (146, 44, 14), (96, -128, 9), (-84, -140, 8)):
        circle(cx + dx, cy + dy, r, SKIN_DARK, alpha=110)
    # chef headband (hachimaki): a band that follows the dome's curve,
    # red disc in the middle, knot and short tails flying on the right
    band_top, band_bot = [], []
    for i in range(25):
        t = i / 24.0
        x = cx - 192 + 384 * t
        lift = 34 * math.sin(math.pi * t)
        band_top.append((x, cy - 92 - lift))
        band_bot.append((x, cy - 30 - lift * 0.72))
    polygon(band_top + band_bot[::-1], CREAM)
    curve([(x, y + 7) for x, y in band_top], 9, (255, 252, 244))
    curve([(x, y - 5) for x, y in band_bot], 7, (216, 196, 168))
    circle(cx, cy - 88, 27, CHILLI)
    circle(cx - 8, cy - 96, 8, (238, 110, 88))
    circle(cx + 190, cy - 72, 19, CREAM)
    polygon([(cx + 196, cy - 84), (cx + 248, cy - 104), (cx + 238, cy - 64),
             (cx + 252, cy - 38), (cx + 202, cy - 48)], CREAM)
    polygon([(cx + 196, cy - 56), (cx + 240, cy - 44), (cx + 218, cy - 12),
             (cx + 200, cy - 34)], (240, 226, 200))
    # white apron over the body so the chef's outfit reads at a glance
    polygon([(cx - 118, cy + 168), (cx + 118, cy + 168),
             (cx + 152, cy + 348), (cx - 152, cy + 348)], (252, 246, 232))
    thick_line((cx - 118, cy + 168), (cx - 152, cy + 348), 8, (226, 210, 184))
    thick_line((cx + 118, cy + 168), (cx + 152, cy + 348), 8, (226, 210, 184))
    rect(cx - 118, cy + 160, 236, 16, CHILLI)
    polygon([(cx - 52, cy + 262), (cx + 52, cy + 262), (cx + 44, cy + 330),
             (cx - 44, cy + 330)], (244, 234, 214))
    thick_line((cx - 52, cy + 262), (cx + 52, cy + 262), 7, (216, 196, 168))
    # a spare pair of chopsticks tucked in the apron pocket
    thick_line((cx + 18, cy + 268), (cx + 44, cy + 214), 7, WOOD_DARK)
    thick_line((cx + 32, cy + 268), (cx + 58, cy + 216), 7, WOOD_DARK)
    # focused face: brows angled down toward the pot, eyes glancing right
    thick_line((cx - 108, cy - 6), (cx - 34, cy + 14), 15, INK)
    thick_line((cx + 116, cy - 10), (cx + 44, cy + 12), 15, INK)
    for ex in (cx - 70, cx + 80):
        ellipse(ex, cy + 44, 34, 40, (255, 252, 246))
        circle(ex + 13, cy + 50, 17, INK)
        circle(ex + 19, cy + 42, 6, (255, 255, 255))
    # determined little open mouth + blush
    ellipse(cx + 8, cy + 122, 26, 20, (120, 44, 40))
    ellipse(cx + 8, cy + 130, 17, 10, (226, 110, 100))
    ellipse(cx - 138, cy + 96, 34, 18, (250, 150, 128), alpha=170)
    ellipse(cx + 150, cy + 92, 34, 18, (250, 150, 128), alpha=170)
    # sweat drops flying off
    for dx, dy, r in ((-216, -30, 13), (-238, 34, 10), (226, -118, 11)):
        polygon([(cx + dx, cy + dy - r * 1.7), (cx + dx - r, cy + dy + r * 0.5),
                 (cx + dx + r, cy + dy + r * 0.5)], (168, 220, 248))
        circle(cx + dx, cy + dy + r * 0.45, r * 0.92, (168, 220, 248))
        circle(cx + dx - r * 0.3, cy + dy + r * 0.2, r * 0.3, (240, 252, 255))


def draw():
    background()

    head = (428, 372)

    # ---- back arms (behind the head / counter) ---------------------------
    # arm 1: holds the pot lid up on the left, steam escaping under it
    tentacle((268, 452), (150, 430), (96, 356), (150, 282))
    # arm 8: towel arm reaching up beside the headband
    tentacle((586, 300), (672, 252), (700, 196), (648, 150))
    # arm 6: sprinkling arm high on the right
    tentacle((596, 470), (760, 430), (866, 372), (884, 300))

    octopus_head(*head)

    # ---- front arms -------------------------------------------------------
    # arm 2: fanning the flames, reaching out over the serving bowl so
    # the whole arm stays visible against the wall
    tentacle((258, 528), (152, 492), (96, 548), (118, 632))
    # arm 5: chopsticks lifting noodles high out of the pot, routed to
    # the right of the noodle bundle so the grip is not hidden by it
    tentacle((598, 512), (724, 462), (806, 396), (786, 300))
    # arms 3, 4 and 7 are drawn later, in front of the counter and the
    # pot: they reach over the counter to serve, stir and season.

    counter()

    # arm 7 loops under the big pot (drawn before it, so the root stays
    # hidden behind the pot) and up the right side to the chilli bottle
    tentacle((600, 756), (752, 826), (884, 792), (908, 592), w0=50, w1=28)

    # ---- items in the arm tips -------------------------------------------
    # lid in arm 1
    ellipse(150, 268, 96, 30, STEEL)
    ellipse(150, 260, 96, 30, (226, 232, 240))
    ellipse(150, 252, 62, 20, STEEL)
    circle(150, 238, 15, WOOD_DARK)
    steam(104, 300, 120, 20, sway=20, alpha=62)
    steam(196, 302, 96, 16, sway=-16, alpha=54)

    # towel draped over arm 8's tip, hanging down mid-wipe
    polygon([(606, 138), (682, 102), (718, 172), (668, 232), (618, 204)],
            (250, 246, 236))
    polygon([(606, 138), (682, 102), (696, 140), (632, 182)], (226, 238, 248))
    polygon([(618, 204), (668, 232), (654, 196), (626, 176)], (232, 222, 204))
    thick_line((630, 196), (700, 152), 8, (120, 170, 220))
    thick_line((620, 172), (690, 128), 8, (120, 170, 220))

    # fan in arm 2 (uchiwa) with motion arcs; handle meets the arm tip
    thick_line((118, 632), (102, 598), 13, WOOD_DARK)
    ellipse(96, 540, 62, 76, (250, 232, 196))
    ellipse(96, 540, 62, 76, (0, 0, 0), alpha=0)
    arc(96, 540, 52, 0, math.pi * 2, 6, LANTERN_RED, ry=66)
    circle(96, 540, 17, LANTERN_RED)
    for r in (86, 112):
        arc(150, 600, r, -0.5, 0.75, 7, (255, 236, 200), alpha=150)

    # big pot centre-right, with the lifted noodle bundle above it
    big_pot(700, 648, 168)
    # noodles hanging from the chopsticks back into the broth
    for i, dx in enumerate(range(-52, 58, 13)):
        sway = 14 if i % 2 == 0 else -12
        pts = bezier((742 + dx * 0.35, 330), (742 + dx + sway, 440),
                     (742 + dx - sway, 540), (716 + dx, 640), steps=36)
        curve(pts, 9, NOODLE_DARK)
        curve([(x - 2, y) for x, y in pts], 5, NOODLE)
    # a spring onion ring and an egg slice caught in the lift
    arc(716, 470, 13, 0, math.pi * 2, 7, GREEN)
    egg(770, 520, 24)
    # rounded top of the lifted noodle bundle, strands draped over
    ellipse(742, 340, 58, 26, NOODLE)
    for dx in (-38, -14, 12, 36):
        arc(742 + dx, 344, 20, math.pi, math.pi * 2, 7, NOODLE_DARK, ry=15)
    # chopsticks gripped by arm 5 above, tips pinching into the bundle
    thick_line((786, 300), (728, 362), 11, WOOD_DARK)
    thick_line((802, 312), (752, 366), 11, WOOD_DARK)
    # steam from the pot, in front of the noodles
    steam(612, 636, 210, 30, sway=34, alpha=72)
    steam(792, 640, 250, 34, sway=-30, alpha=66)
    steam(700, 630, 300, 26, sway=22, alpha=52)

    # arm 4 reaches in front of the pot to stir; spoon dips into broth
    tentacle((518, 656), (588, 630), (636, 578), (668, 540), w0=50, w1=28)
    thick_line((668, 540), (628, 618), 13, WOOD)
    ellipse(622, 632, 30, 20, WOOD_LIGHT)
    ellipse(622, 628, 21, 13, BROTH)
    # broth splash where the spoon stirs
    for dx, dy, r in ((-44, -34, 8), (-18, -52, 6), (26, -40, 7)):
        circle(628 + dx, 640 + dy, r, BROTH)
        circle(628 + dx, 640 + dy, r * 0.4, (255, 230, 170))

    # sprinkled spring onions falling from arm 6
    for i in range(26):
        t = i / 25.0
        x = 884 - 120 * t + 46 * math.sin(i * 2.7)
        y = 318 + 300 * t
        arc(x, y, 8, 0, math.pi * 2, 5.5, GREEN if i % 3 else GREEN_DARK)

    # arm 3 slides a finished bowl along the counter, visible beneath it
    tentacle((336, 664), (268, 700), (196, 682), (168, 624), w0=52, w1=30)
    bowl(238, 592, 104, BOWL_RED)
    steam(206, 576, 130, 20, sway=18, alpha=64)
    steam(272, 578, 104, 16, sway=-14, alpha=56)
    bowl(120, 700, 84, BOWL_BLUE)
    steam(120, 684, 96, 16, sway=14, alpha=56)
    # chopsticks resting on the left bowl
    thick_line((66, 668), (176, 640), 8, WOOD_DARK)
    thick_line((72, 680), (182, 654), 8, WOOD_DARK)

    # right bowl receiving the chilli oil from arm 7
    bowl(896, 700, 92, BOWL_BLUE)
    steam(896, 684, 110, 18, sway=-16, alpha=60)
    # bottle tilted in the arm tip, red stream and droplets
    polygon([(872, 520), (922, 500), (946, 560), (896, 582)], CHILLI)
    polygon([(872, 520), (896, 512), (918, 572), (896, 582)], (236, 96, 72))
    thick_line((884, 516), (856, 556), 20, CHILLI)
    circle(852, 562, 13, INK)
    curve(bezier((852, 574), (846, 612), (858, 640), (880, 676), steps=24),
          7, CHILLI, taper=0.5)
    for dx, dy, r in ((-16, 30, 6), (12, 58, 5), (-4, 88, 6)):
        circle(852 + dx, 574 + dy, r, CHILLI)

    # small extras on the counter top: egg basket, onion pile, soy dish
    for dx in (-30, 0, 30):
        ellipse(318 + dx, 704, 18, 23, EGG_WHITE)
        ellipse(318 + dx - 5, 694, 6, 9, (255, 255, 255))
    polygon([(266, 716), (370, 716), (356, 750), (280, 750)], WOOD)
    for x in range(284, 364, 16):
        thick_line((x, 718), (x - 4, 748), 4, WOOD_DARK)
    thick_line((268, 732), (368, 732), 5, WOOD_DARK)
    # onion rings piled on a small plate so they read against the apron
    ellipse(486, 732, 52, 16, CREAM)
    ellipse(486, 729, 42, 12, (238, 226, 204))
    for i in range(6):
        arc(458 + (i % 3) * 26, 718 + (i // 3) * 15, 9, 0, math.pi * 2, 6,
            GREEN if i % 2 else GREEN_DARK)
    ellipse(556, 732, 32, 12, CREAM)
    ellipse(556, 730, 23, 8, (70, 36, 26))

    # gentle warm vignette: only the extreme corners darken, so the
    # counter front and stools stay readable
    for r, a in ((980, 14), (1080, 20)):
        arc(512, 500, r, 0, math.pi * 2, 90, (40, 16, 10), alpha=a, ry=r * 0.92)


# --------------------------------------------------------------------------
# output
# --------------------------------------------------------------------------

def downscale():
    """Box-downscale the SS working canvas to the final W x W image."""
    out = bytearray(W * W * 3)
    for y in range(W):
        row0 = (2 * y) * S * 3
        row1 = (2 * y + 1) * S * 3
        orow = y * W * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            o = orow + 3 * x
            out[o] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[o + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[o + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, pixels):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + pixels[y * W * 3:(y + 1) * W * 3]
                   for y in range(W))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw()
    write_png("/output/entry.png", downscale())


if __name__ == "__main__":
    main()
