#!/usr/bin/env python3
"""The Fridge at 3 A.M. -- a farewell party for the milk.

One frame, one joke: it is 3 a.m. inside the fridge and the other food is
throwing a farewell party for the milk carton, because its label says
EXP TOMORROW. The milk wears a party hat, clutches a tiny suitcase and
smiles nervously while the cheese cheers, the pickle blows a party horn
and the onion sobs (for once, the onion is the one crying).

Pure standard library: a small scanline rasteriser drawn at 2x and box
downsampled for antialiasing, then written out as a PNG with zlib.
Deterministic: the confetti uses a fixed seed.
"""

import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor
INK = (24, 32, 56)  # outline colour


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w * SS, h * SS
        self.px = bytearray(self.w * self.h * 3)

    # -- low level ------------------------------------------------------
    def _span(self, y, x0, x1, colour):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        row = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.px[row:row + n * 3] = bytes(colour) * n

    # -- shapes (coordinates in final-image pixels) ---------------------
    def rect(self, x, y, w, h, colour):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, int(x * SS), int((x + w) * SS) - 1, colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, int((cx - dx) * SS), int((cx + dx) * SS), colour)

    def circle(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def rrect(self, x, y, w, h, r, colour):
        self.rect(x + r, y, w - 2 * r, h, colour)
        self.rect(x, y + r, w, h - 2 * r, colour)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, colour)

    def poly(self, pts, colour):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, int(nodes[i] * SS), int(nodes[i + 1] * SS), colour)

    def line(self, x0, y0, x1, y1, width, colour):
        """Thick line with round caps, tested per pixel in its bbox."""
        r = width / 2
        for yy in range(int((min(y0, y1) - r) * SS), int((max(y0, y1) + r) * SS) + 1):
            y = yy / SS
            for xx in range(int((min(x0, x1) - r) * SS),
                            int((max(x0, x1) + r) * SS) + 1):
                x = xx / SS
                dx, dy = x1 - x0, y1 - y0
                t = 0 if dx == dy == 0 else max(
                    0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)))
                if math.hypot(x - (x0 + t * dx), y - (y0 + t * dy)) <= r:
                    self._span(yy, xx, xx, colour)

    def stroke(self, pts, width, colour, close=False):
        seq = pts + [pts[0]] if close else pts
        for a, b in zip(seq, seq[1:]):
            self.line(a[0], a[1], b[0], b[1], width, colour)

    def arc(self, cx, cy, r, a0, a1, width, colour):
        pts = [(cx + r * math.cos(math.radians(a)),
                cy + r * math.sin(math.radians(a)))
               for a in range(int(a0), int(a1) + 1, 6)]
        self.stroke(pts, width, colour)

    def outlined_ellipse(self, cx, cy, rx, ry, fill, ow=5):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK)
        self.ellipse(cx, cy, rx, ry, fill)

    def outlined_rrect(self, x, y, w, h, r, fill, ow=5):
        self.rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, INK)
        self.rrect(x, y, w, h, r, fill)

    def outlined_poly(self, pts, fill, ow=6):
        self.poly(pts, fill)
        self.stroke(pts, ow, INK, close=True)

    # -- output ---------------------------------------------------------
    def downsample(self):
        """Box-average SS x SS blocks down to the final size."""
        out = bytearray(W * H * 3)
        src, sw = self.px, self.w
        for y in range(H):
            for x in range(W):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * sw + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += src[i]
                        g += src[i + 1]
                        b += src[i + 2]
                o = (y * W + x) * 3
                out[o], out[o + 1], out[o + 2] = r // 4, g // 4, b // 4
        return bytes(out)


# Tiny 5x7 bitmap font, only the glyphs the labels need.
FONT = {
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "X": ("10001", "01010", "00100", "00100", "00100", "01010", "10001"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    ":": ("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    " ": ("00000",) * 7,
}


def text(c, s, cx, y, scale, colour):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    c.rect(x + gx * scale, y + gy * scale, scale, scale, colour)
        x += 6 * scale


def face(c, cx, cy, eye_dx=26, eye_r=7, mood="happy", look=0):
    """Two eyes and a mouth; mood picks the expression."""
    for sx in (-1, 1):
        ex = cx + sx * eye_dx
        if mood == "cry":  # squeezed-shut eyes
            c.arc(ex, cy + 4, eye_r + 3, 200, 340, 5, INK)
        else:
            c.circle(ex, cy, eye_r + 3, (255, 255, 255))
            c.circle(ex + look, cy + 1, eye_r, INK)
            c.circle(ex + look + 2, cy - 2, 2.4, (255, 255, 255))
    if mood == "happy":
        c.arc(cx, cy + 12, 20, 25, 155, 6, INK)
    elif mood == "laugh":
        c.ellipse(cx, cy + 26, 17, 13, INK)
        c.ellipse(cx, cy + 31, 10, 6, (232, 105, 120))
    elif mood == "nervous":  # wobbly flat smile
        pts = [(cx - 22 + i * 5.5, cy + 26 + (4 if i % 2 else -2)) for i in range(9)]
        c.stroke(pts, 5, INK)
    elif mood == "cry":
        c.arc(cx, cy + 40, 13, 205, 335, 6, INK)  # downturned mouth
    elif mood == "ooh":
        c.circle(cx, cy + 26, 9, INK)


def party_hat(c, cx, cy, colour, tilt=0):
    """Striped cone hat; (cx, cy) is the centre of its base."""
    tip = (cx + tilt, cy - 78)
    c.outlined_poly([(cx - 34, cy), (cx + 34, cy), tip], colour)
    for t in (0.32, 0.62):  # stripes across the cone
        y = cy - 78 * t
        half = 34 * (1 - t)
        mid = cx + tilt * t
        c.line(mid - half, y, mid + half, y, 9, (255, 255, 255))
    c.circle(tip[0], tip[1], 13, (255, 209, 60))
    c.circle(tip[0], tip[1], 13, (255, 209, 60))


def arm(c, x0, y0, x1, y1, colour=(70, 60, 60)):
    c.line(x0, y0, x1, y1, 13, INK)
    c.line(x0, y0, x1, y1, 7, colour)
    c.circle(x1, y1, 11, colour)
    c.arc(x1, y1, 11, 0, 360, 4, INK)


def draw():
    c = Canvas(W, H)

    # ---- dark kitchen around the fridge -------------------------------
    for i in range(32):
        t = i / 31
        c.rect(0, i * 32, W, 32, (int(13 + 10 * t), int(18 + 12 * t), int(38 + 22 * t)))

    # ---- fridge body and cavity ---------------------------------------
    c.outlined_rrect(62, 34, 900, 956, 42, (196, 216, 232), ow=7)
    # interior, cool gradient
    for i in range(28):
        t = i / 27
        c.rect(112, 84 + i * 31, 706, 31,
               (int(238 - 34 * t), int(248 - 26 * t), int(250 - 18 * t)))
    c.stroke([(112, 84), (818, 84), (818, 952), (112, 952)], 6, INK, close=True)

    # warm bulb glow, layered bands behind everything
    for r, col in ((285, (246, 242, 214)), (215, (250, 245, 220)),
                   (150, (253, 248, 228)), (95, (255, 251, 238))):
        c.ellipse(465, 270, r, r * 0.82, col)

    # shelves
    for sy in (700, 952):
        c.rect(112, sy, 706, 16, (170, 198, 216))
        c.line(112, sy, 818, sy, 5, INK)

    # ---- door panel with bins (right) ----------------------------------
    c.rect(818, 84, 94, 868, (214, 230, 242))
    c.line(818, 84, 818, 952, 6, INK)
    for by, items in ((300, ("ketchup", "jar")), (560, ("mustard", "jar")),
                      (820, ("jar", "ketchup"))):
        c.rect(826, by, 78, 12, (160, 190, 210))
        c.line(826, by, 904, by, 4, INK)
        for j, kind in enumerate(items):
            bx = 838 + j * 38
            if kind == "jar":
                c.outlined_rrect(bx, by - 58, 30, 58, 7, (244, 176, 92), ow=4)
                c.rect(bx + 2, by - 70, 26, 13, (196, 60, 60))
            else:
                body = (214, 48, 49) if kind == "ketchup" else (240, 190, 40)
                c.outlined_rrect(bx, by - 66, 28, 66, 9, body, ow=4)
                c.poly([(bx + 6, by - 66), (bx + 22, by - 66), (bx + 14, by - 88)], body)
                c.circle(bx + 14, by - 34, 7, (255, 255, 255))

    # ---- clock: 3:00 sharp ---------------------------------------------
    c.outlined_ellipse(196, 178, 54, 54, (255, 255, 255), ow=6)
    for a in range(0, 360, 30):
        c.circle(196 + 42 * math.cos(math.radians(a)),
                 178 + 42 * math.sin(math.radians(a)), 3.5, INK)
    c.line(196, 178, 196, 142, 7, INK)          # minute hand up
    c.line(196, 178, 228, 178, 8, INK)          # hour hand on 3
    c.circle(196, 178, 7, (214, 48, 49))

    # ---- bulb ------------------------------------------------------------
    c.rect(448, 84, 34, 22, (120, 130, 145))
    c.circle(465, 128, 34, (255, 226, 130))
    c.arc(465, 128, 34, 0, 360, 5, INK)
    c.circle(465, 128, 17, (255, 244, 190))

    # ---- bunting ---------------------------------------------------------
    flags = [(230, 62, 62), (255, 180, 60), (70, 180, 120),
             (70, 140, 230), (170, 110, 220), (240, 110, 170)]
    for (x0, x1, sag) in ((130, 465, 56), (465, 800, 56)):
        pts = [(x0 + (x1 - x0) * t / 24,
                196 + sag * math.sin(math.pi * t / 24)) for t in range(25)]
        c.stroke(pts, 4, INK)
        for i in range(7):
            t = (i + 0.5) / 7
            fx = x0 + (x1 - x0) * t
            fy = 196 + sag * math.sin(math.pi * t)
            c.outlined_poly([(fx - 24, fy), (fx + 24, fy), (fx, fy + 46)],
                            flags[i % len(flags)], ow=4)

    # ---- balloons ---------------------------------------------------------
    for bx, by, col in ((168, 372, (230, 70, 80)), (762, 356, (255, 190, 60))):
        c.stroke([(bx, by + 62), (bx - 12, by + 120), (bx + 6, by + 180)], 3, INK)
        c.outlined_ellipse(bx, by, 46, 58, col, ow=5)
        c.ellipse(bx - 16, by - 22, 12, 20, (255, 255, 255))
        c.poly([(bx - 8, by + 56), (bx + 8, by + 56), (bx, by + 70)], col)

    # shadows on the party shelf
    for sx, sr in ((248, 84), (470, 108), (698, 64), (772, 40)):
        c.ellipse(sx, 706, sr, 13, (178, 205, 220))

    # ---- carrot, cheering behind the cheese ------------------------------
    c.stroke([(268, 470), (246, 408)], 11, (60, 160, 80))
    c.stroke([(282, 466), (282, 398)], 11, (60, 160, 80))
    c.stroke([(296, 470), (318, 410)], 11, (60, 160, 80))
    c.outlined_poly([(238, 462), (326, 462), (282, 640)], (245, 130, 40))
    for yy, hw in ((510, 34), (552, 24), (592, 15)):
        c.line(282 - hw, yy, 282 + hw, yy - 6, 6, (205, 95, 25))
    face(c, 282, 492, eye_dx=20, eye_r=6, mood="laugh", look=3)
    arm(c, 316, 520, 366, 462, (245, 130, 40))

    # ---- cheese wedge ------------------------------------------------------
    c.outlined_poly([(158, 700), (338, 700), (338, 556)], (255, 201, 60))
    for hx, hy, hr in ((300, 640, 22), (252, 672, 15), (322, 586, 13), (206, 688, 10)):
        c.circle(hx, hy, hr, (232, 168, 32))
        c.arc(hx, hy, hr, 0, 360, 4, (190, 130, 20))
    face(c, 272, 626, eye_dx=24, eye_r=7, mood="laugh", look=4)
    party_hat(c, 322, 566, (70, 140, 230), tilt=14)
    arm(c, 330, 648, 378, 588, (255, 201, 60))

    # ---- THE MILK, guest of honour ------------------------------------------
    # waving arm behind the carton
    arm(c, 392, 500, 322, 420, (240, 244, 248))
    # carton body and gable
    c.outlined_rrect(386, 392, 176, 308, 10, (250, 252, 255), ow=6)
    c.outlined_poly([(386, 396), (474, 318), (562, 396)], (250, 252, 255))
    c.line(474, 318, 474, 396, 5, (180, 200, 220))
    c.rect(386, 392, 176, 20, (70, 140, 230))           # blue shoulder band
    text(c, "MILK", 474, 422, 5, (70, 140, 230))
    # nervous face
    c.line(422, 474, 450, 460, 6, INK)                  # worried brows, inner ends up
    c.line(526, 474, 498, 460, 6, INK)
    face(c, 474, 492, eye_dx=32, eye_r=8, mood="nervous")
    c.ellipse(420, 522, 15, 9, (250, 190, 190))         # cheeks
    c.ellipse(528, 522, 15, 9, (250, 190, 190))
    # sweat drop
    c.poly([(556, 452), (542, 484), (570, 484)], (110, 190, 240))
    c.circle(556, 486, 14, (110, 190, 240))
    c.arc(556, 486, 14, 0, 360, 4, (60, 130, 190))
    # the label that started all this
    c.rrect(402, 540, 144, 92, 10, (214, 48, 49))
    c.stroke([(402, 540), (546, 540), (546, 632), (402, 632)], 5, INK, close=True)
    text(c, "EXP", 474, 552, 5, (255, 255, 255))
    text(c, "TOMORROW", 474, 596, 2.6, (255, 255, 255))
    # party hat perched on the gable
    party_hat(c, 500, 330, (230, 70, 80), tilt=18)
    # arm down to the suitcase
    arm(c, 556, 520, 606, 606, (240, 244, 248))
    # tiny suitcase, packed and ready
    c.outlined_rrect(572, 610, 94, 90, 12, (160, 100, 60), ow=5)
    c.line(572, 654, 666, 654, 6, (120, 70, 40))
    c.stroke([(598, 610), (598, 588), (642, 588), (642, 610)], 8, INK)
    c.circle(598, 678, 12, (255, 209, 60))              # travel stickers
    c.rrect(622, 624, 32, 20, 4, (110, 190, 240))

    # ---- onion, sobbing -------------------------------------------------------
    c.stroke([(698, 570), (684, 524)], 9, (110, 170, 90))
    c.stroke([(712, 568), (720, 522)], 9, (110, 170, 90))
    c.outlined_ellipse(698, 636, 58, 66, (248, 230, 200), ow=5)
    for rr in (42, 26):
        c.arc(698, 636, rr, 110, 430, 4, (222, 190, 150))
    face(c, 698, 622, eye_dx=24, eye_r=7, mood="cry")
    for sx in (-1, 1):  # tears flying
        for dx, dy in ((48, 2), (68, 26), (58, 54)):
            tx, ty = 698 + sx * dx, 618 + dy
            c.poly([(tx, ty - 14), (tx - 9, ty + 8), (tx + 9, ty + 8)], (110, 190, 240))
            c.circle(tx, ty + 9, 9, (110, 190, 240))
    party_hat(c, 698, 576, (70, 180, 120), tilt=-12)

    # ---- pickle with a party horn ----------------------------------------------
    c.outlined_rrect(744, 470, 56, 230, 28, (90, 170, 80), ow=5)
    for px, py in ((762, 520), (784, 566), (760, 618), (786, 664)):
        c.circle(px, py, 6, (70, 140, 62))
    face(c, 772, 516, eye_dx=16, eye_r=6, mood="ooh", look=-3)
    c.poly([(758, 546), (696, 560), (696, 576), (758, 556)], (255, 180, 60))
    c.stroke([(758, 546), (696, 560), (696, 576), (758, 556)], 4, INK, close=True)
    party_hat(c, 772, 478, (170, 110, 220), tilt=10)
    arm(c, 750, 600, 700, 540, (90, 170, 80))

    # ---- party cake on the shelf, front and centre-left -------------------------
    c.ellipse(474, 706, 96, 14, (200, 214, 228))
    c.outlined_rrect(402, 668, 144, 40, 8, (250, 240, 225), ow=4)
    c.rect(402, 668, 144, 15, (240, 110, 170))          # icing
    for cx in (432, 474, 516):                          # three candles
        c.rect(cx - 5, 640, 10, 30, (255, 255, 255))
        c.line(cx - 5, 652, cx + 5, 646, 4, (230, 70, 80))
        c.ellipse(cx, 629, 8, 12, (255, 180, 60))
        c.ellipse(cx, 632, 4, 6, (255, 226, 130))

    # ---- confetti ---------------------------------------------------------------
    rng = random.Random(3)
    for _ in range(110):
        x = rng.uniform(140, 790)
        y = rng.uniform(250, 660)
        if 375 < x < 575 and 300 < y < 710:
            continue  # keep the guest of honour confetti-free
        col = flags[rng.randrange(len(flags))]
        if rng.random() < 0.5:
            c.circle(x, y, rng.uniform(3, 6), col)
        else:
            a = rng.uniform(0, math.pi)
            c.line(x - 7 * math.cos(a), y - 7 * math.sin(a),
                   x + 7 * math.cos(a), y + 7 * math.sin(a), 5, col)

    # ---- bottom shelf: the rest of the fridge, watching --------------------------
    # broccoli
    c.outlined_rrect(196, 884, 34, 68, 10, (150, 200, 130), ow=4)
    for bx, by, br in ((178, 862, 34), (222, 848, 40), (258, 866, 32), (216, 880, 36)):
        c.outlined_ellipse(bx, by, br, br, (70, 160, 85), ow=4)
    face(c, 218, 862, eye_dx=18, eye_r=6, mood="happy", look=0)
    # jam jar
    c.outlined_rrect(316, 850, 76, 102, 12, (200, 50, 80), ow=5)
    c.rect(310, 826, 88, 26, (255, 209, 60))
    c.stroke([(310, 826), (398, 826), (398, 852), (310, 852)], 4, INK, close=True)
    face(c, 354, 896, eye_dx=20, eye_r=6, mood="laugh")
    party_hat(c, 354, 832, (70, 140, 230), tilt=8)
    # egg carton with sleepy eggs
    c.outlined_rrect(438, 898, 150, 54, 10, (196, 168, 130), ow=5)
    for ex in (472, 513, 554):
        c.outlined_ellipse(ex, 890, 27, 34, (255, 250, 238), ow=4)
        c.arc(ex - 10, 888, 7, 200, 340, 4, INK)        # closed eyes
        c.arc(ex + 10, 888, 7, 200, 340, 4, INK)
    # tomato
    c.stroke([(668, 838), (668, 812)], 8, (60, 140, 70))
    c.outlined_ellipse(668, 892, 56, 52, (232, 70, 60), ow=5)
    c.ellipse(646, 868, 14, 9, (255, 160, 150))
    face(c, 668, 888, eye_dx=20, eye_r=6, mood="happy")
    party_hat(c, 668, 846, (255, 180, 60), tilt=-8)
    # ketchup bottle, tall at the back
    c.outlined_rrect(748, 828, 52, 124, 14, (214, 48, 49), ow=5)
    c.poly([(758, 828), (790, 828), (774, 792)], (214, 48, 49))
    c.circle(774, 784, 10, (255, 255, 255))
    face(c, 774, 880, eye_dx=15, eye_r=5, mood="happy", look=-3)

    # dim the bottom shelf a touch so the party shelf stays the hero
    # (drawn as translucent bands via direct pixel blending)
    for yy in range(716 * SS, 952 * SS):
        base = yy * c.w
        for xx in range(112 * SS, 818 * SS):
            i = (base + xx) * 3
            c.px[i] = c.px[i] * 7 // 8
            c.px[i + 1] = c.px[i + 1] * 7 // 8
            c.px[i + 2] = c.px[i + 2] * 7 // 8 + 8

    return c


def write_png(path, rgb):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += rgb[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    canvas = draw()
    write_png(os.path.join(out_dir, "entry.png"), canvas.downsample())


if __name__ == "__main__":
    main()
