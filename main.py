#!/usr/bin/env python3
"""Summit of Mount Cat, Still Asleep.

A caption-free cartoon rendered with the Python standard library only:
a tiny red alarm-clock mountaineer has climbed a rope up a giant sleeping
orange cat, planted a flag in its fur, and is screaming through a megaphone
into its ear while its bells ring. The cat drools a bubble, blissfully asleep.
No text, letters or numerals anywhere (the clock face has ticks and hands only).
Writes a 1024x1024 PNG to /output/entry.png (or ./output/entry.png locally).
"""
import math
import os
import random
import struct
import sys
import zlib

W = H = 1024
rng = random.Random(20261219)

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, color, a=1.0):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            if a >= 1.0:
                self.px[i], self.px[i + 1], self.px[i + 2] = color
            else:
                b = 1.0 - a
                self.px[i] = int(self.px[i] * b + color[0] * a)
                self.px[i + 1] = int(self.px[i + 1] * b + color[1] * a)
                self.px[i + 2] = int(self.px[i + 2] * b + color[2] * a)

    def vgrad(self, top, mid, bot, split=0.55):
        for y in range(self.h):
            t = y / (self.h - 1)
            if t < split:
                k = t / split
                c = tuple(int(top[i] + (mid[i] - top[i]) * k) for i in range(3))
            else:
                k = (t - split) / (1 - split)
                c = tuple(int(mid[i] + (bot[i] - mid[i]) * k) for i in range(3))
            row = bytes(c) * self.w
            self.px[y * self.w * 3:(y + 1) * self.w * 3] = row

    def ellipse(self, cx, cy, rx, ry, color, a=1.0):
        x0, x1 = max(0, int(cx - rx)), min(self.w - 1, int(cx + rx))
        y0, y1 = max(0, int(cy - ry)), min(self.h - 1, int(cy + ry))
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            half = rx * math.sqrt(1 - dy * dy)
            xa, xb = max(0, int(cx - half)), min(self.w - 1, int(cx + half))
            if a >= 1.0:
                seg = bytes(color) * (xb - xa + 1)
                i = (y * self.w + xa) * 3
                self.px[i:i + len(seg)] = seg
            else:
                for x in range(xa, xb + 1):
                    self.blend(x, y, color, a)

    def circle(self, cx, cy, r, color, a=1.0):
        self.ellipse(cx, cy, r, r, color, a)

    def polygon(self, pts, color, a=1.0):
        ys = [p[1] for p in pts]
        y0, y1 = max(0, int(min(ys))), min(self.h - 1, int(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    nodes.append(x1 + (y - y1p) / (y2p - y1p) * (x2 - x1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                xa, xb = max(0, int(nodes[i])), min(self.w - 1, int(nodes[i + 1]))
                if a >= 1.0 and xb >= xa:
                    seg = bytes(color) * (xb - xa + 1)
                    j = (y * self.w + xa) * 3
                    self.px[j:j + len(seg)] = seg
                else:
                    for x in range(xa, xb + 1):
                        self.blend(x, y, color, a)

    def capsule(self, x1, y1, x2, y2, r, color, a=1.0):
        x0 = max(0, int(min(x1, x2) - r - 1)); x3 = min(self.w - 1, int(max(x1, x2) + r + 1))
        y0 = max(0, int(min(y1, y2) - r - 1)); y3 = min(self.h - 1, int(max(y1, y2) + r + 1))
        dx, dy = x2 - x1, y2 - y1
        ll = dx * dx + dy * dy or 1.0
        for y in range(y0, y3 + 1):
            for x in range(x0, x3 + 1):
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / ll))
                ddx, ddy = x - (x1 + t * dx), y - (y1 + t * dy)
                d = math.sqrt(ddx * ddx + ddy * ddy)
                if d <= r:
                    self.blend(x, y, color, a)
                elif d <= r + 1.2:  # soft edge
                    self.blend(x, y, color, a * (r + 1.2 - d) / 1.2)

    def polyline(self, pts, r, color, a=1.0):
        for i in range(len(pts) - 1):
            self.capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, color, a)

    def arc(self, cx, cy, rx, ry, a0, a1, r, color, alpha=1.0, steps=48):
        pts = []
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.polyline(pts, r, color, alpha)

    def bezier(self, p0, p1, p2, p3, r, color, a=1.0, steps=40):
        pts = []
        for i in range(steps + 1):
            t = i / steps; u = 1 - t
            x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
            y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
            pts.append((x, y))
        self.polyline(pts, r, color, a)

    def ring(self, cx, cy, r, width, color, a=1.0):
        self.arc(cx, cy, r, r, 0, math.tau, width / 2, color, a, steps=72)

    def save_png(self, path):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]
        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        png += chunk(b"IEND", b"")
        with open(path, "wb") as f:
            f.write(png)
        return len(png)

# ---------------------------------------------------------------- palette
INK    = (62, 32, 18)      # warm dark outline
CAT    = (244, 150, 52)    # orange
CAT_L  = (255, 183, 92)
CAT_D  = (214, 110, 30)
STRIPE = (186, 84, 22)
CREAM  = (255, 238, 205)
PINK   = (244, 130, 140)
RED    = (216, 44, 44)
RED_D  = (158, 26, 30)
GOLD   = (250, 196, 60)
TEAL   = (24, 116, 132)
TEAL_D = (14, 82, 98)
WHITE  = (255, 252, 244)

def outlined_ellipse(cv, cx, cy, rx, ry, fill, ow=7):
    cv.ellipse(cx, cy, rx + ow, ry + ow, INK)
    cv.ellipse(cx, cy, rx, ry, fill)

def outlined_circle(cv, cx, cy, r, fill, ow=7):
    outlined_ellipse(cv, cx, cy, r, r, fill, ow)

def outlined_poly(cv, pts, fill, ow=7):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    big = []
    for x, y in pts:
        d = math.hypot(x - cx, y - cy) or 1
        big.append((x + (x - cx) / d * ow, y + (y - cy) / d * ow))
    cv.polygon(big, INK)
    cv.polygon(pts, fill)

def star(cv, cx, cy, r, color):
    # four-point sparkle diamond (never a plus sign)
    k = r * 0.32
    cv.polygon([(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k),
                (cx, cy + r), (cx - k, cy + k), (cx - r, cy), (cx - k, cy - k)],
               color, 0.9)
    cv.circle(cx, cy, 2.4, WHITE, 0.9)

def sweat(cv, cx, cy, s, ang):
    # teardrop: circle + triangle tip, pale blue with white glint
    tip = (cx + s * 1.7 * math.cos(ang), cy + s * 1.7 * math.sin(ang))
    px, py = -math.sin(ang), math.cos(ang)
    outlined_poly(cv, [tip, (cx + px * s * 0.75, cy + py * s * 0.75),
                       (cx - px * s * 0.75, cy - py * s * 0.75)], (120, 205, 245), 3)
    cv.circle(cx, cy, s * 0.8, (120, 205, 245))
    cv.circle(cx - s * 0.25, cy - s * 0.25, s * 0.28, WHITE, 0.9)

# ---------------------------------------------------------------- scene
def draw():
    cv = Canvas(W, H)
    # dawn sky
    cv.vgrad((38, 42, 92), (146, 92, 140), (252, 178, 110), split=0.62)
    # rising sun, top right, with halo rings
    for r, a in ((150, 0.16), (118, 0.22)):
        cv.circle(884, 158, r, (255, 214, 140), a)
    for i in range(8):  # short sun rays
        a = i * math.tau / 8 + 0.4
        cv.capsule(884 + 98 * math.cos(a), 158 + 98 * math.sin(a),
                   884 + 122 * math.cos(a), 158 + 122 * math.sin(a),
                   7, (255, 214, 140), 0.85)
    outlined_circle(cv, 884, 158, 84, (255, 222, 130), 6)
    cv.circle(856, 130, 26, (255, 240, 190), 0.8)
    # fading stars, top left
    for _ in range(46):
        x, y = rng.uniform(20, 620), rng.uniform(24, 330)
        fade = max(0.15, 1 - y / 380)
        star(cv, x, y, rng.uniform(4, 9), (255, 244, 200))
        cv.circle(x, y, 1.6, WHITE, fade)
    # soft clouds
    for cx, cy, s in ((150, 210, 1.0), (700, 96, 0.7), (330, 120, 0.55)):
        for dx, dy, rx, ry in ((-70, 8, 78, 30), (0, -12, 92, 38), (74, 10, 72, 28)):
            cv.ellipse(cx + dx * s, cy + dy * s, rx * s, ry * s, (255, 226, 205), 0.5)
    # distant rooftops silhouette
    cv.polygon([(0, 1024), (0, 856), (120, 856), (120, 812), (250, 812),
                (250, 872), (1024, 872), (1024, 1024)], (52, 44, 86), 0.55)

    # ---- blanket mound the cat sleeps on
    outlined_ellipse(cv, 512, 1010, 620, 300, TEAL, 8)
    cv.ellipse(512, 985, 600, 285, TEAL)
    for i in range(7):  # blanket fold stripes
        x = 60 + i * 150
        cv.bezier((x, 900), (x + 40, 950), (x - 30, 1000), (x + 20, 1050),
                  7, TEAL_D, 0.55)
    for _ in range(260):  # blanket speckle
        x, y = rng.uniform(0, 1024), rng.uniform(800, 1024)
        cv.circle(x, y, rng.uniform(1.5, 3.5), (70, 170, 185), 0.35)

    # soft shadow under the cat
    cv.ellipse(545, 905, 430, 74, (10, 50, 66), 0.45)

    # ================= THE CAT (giant loaf, head left) =================
    # tail curling around the front, striped
    cv.bezier((905, 700), (1010, 830), (880, 960), (640, 945), 52, INK)
    cv.bezier((905, 700), (1010, 830), (880, 960), (640, 945), 44, CAT)
    for t in (0.25, 0.45, 0.65, 0.85):
        # stripe ticks across the tail
        x = 905 + (640 - 905) * t + 60 * math.sin(t * math.pi)
        y = 700 + (945 - 700) * t
        cv.capsule(x - 8, y - 34, x + 14, y + 30, 11, STRIPE, 0.9)

    # body
    outlined_ellipse(cv, 625, 685, 375, 252, CAT, 9)
    cv.ellipse(600, 640, 330, 205, CAT_L, 0.55)          # top light
    cv.ellipse(640, 800, 290, 130, CAT_D, 0.35)          # bottom shade
    # cream belly patch
    cv.ellipse(585, 795, 235, 118, CREAM, 0.95)
    # back stripes (curved bands over the loaf)
    for i, x in enumerate((520, 620, 720, 815)):
        cv.bezier((x, 462 + abs(i - 1.5) * 26), (x + 26, 560),
                  (x + 10, 640), (x - 6, 712), 17, STRIPE, 0.92)
    # haunch curve on the right flank
    cv.arc(800, 730, 150, 165, math.radians(-70), math.radians(95), 8, CAT_D, 0.65)
    # fur texture strokes on body (kept off the cream belly)
    for _ in range(420):
        x, y = rng.uniform(300, 980), rng.uniform(470, 900)
        in_body = ((x - 625) / 375) ** 2 + ((y - 685) / 252) ** 2 < 0.92
        in_belly = ((x - 585) / 245) ** 2 + ((y - 795) / 128) ** 2 < 1.0
        if in_body and not in_belly:
            a = rng.uniform(-0.5, 0.5)
            cv.capsule(x, y, x + 16 * math.cos(a), y + 16 * math.sin(a) + 4,
                       2.4, CAT_D if rng.random() < 0.5 else CAT_L, 0.4)
    for _ in range(90):  # faint strokes on the belly only
        x, y = rng.uniform(390, 790), rng.uniform(700, 890)
        if ((x - 585) / 225) ** 2 + ((y - 795) / 110) ** 2 < 0.9:
            cv.capsule(x, y, x + 13, y + 3, 2.0, (238, 205, 160), 0.5)

    # front paw stretched out, toe beans up
    outlined_ellipse(cv, 330, 880, 150, 62, CAT, 8)
    cv.ellipse(315, 862, 120, 42, CAT_L, 0.6)
    for dx in (-78, -26, 26, 78):
        cv.ellipse(330 + dx, 862, 17, 13, PINK)
        cv.arc(330 + dx, 862, 17, 13, 0, math.tau, 2.5, INK, 0.55)
    cv.ellipse(330, 902, 30, 17, PINK)
    # hind paw peeking right
    outlined_ellipse(cv, 905, 878, 96, 52, CAT, 8)
    for dx in (-40, 0, 40):
        cv.ellipse(905 + dx, 862, 14, 11, PINK)

    # head
    hx, hy, hr = 345, 545, 205
    # ears (far ear first)
    outlined_poly(cv, [(hx + 78, hy - 150), (hx + 168, hy - 268), (hx + 196, hy - 96)], CAT_D, 8)
    outlined_poly(cv, [(hx - 168, hy - 118), (hx - 128, hy - 282), (hx - 18, hy - 178)], CAT, 9)
    outlined_poly(cv, [(hx - 138, hy - 140), (hx - 118, hy - 238), (hx - 52, hy - 168)], PINK, 4)
    # ear the clock shouts into (near, top right of head)
    outlined_poly(cv, [(hx + 30, hy - 182), (hx + 128, hy - 300), (hx + 178, hy - 128)], CAT, 9)
    outlined_poly(cv, [(hx + 66, hy - 184), (hx + 124, hy - 262), (hx + 150, hy - 152)], PINK, 4)
    outlined_circle(cv, hx, hy, hr, CAT, 9)
    cv.circle(hx - 55, hy - 70, 140, CAT_L, 0.5)
    # forehead stripes
    for dx in (-62, 0, 62):
        cv.bezier((hx + dx, hy - 196), (hx + dx + 8, hy - 150),
                  (hx + dx - 6, hy - 118), (hx + dx, hy - 88), 12, STRIPE, 0.95)
    # cheek stripes
    for sgn in (-1, 1):
        for i in range(3):
            y = hy + 28 + i * 42
            cv.capsule(hx + sgn * 196, y, hx + sgn * 138, y + 14, 10, STRIPE, 0.9)
    # cream muzzle
    cv.ellipse(hx - 8, hy + 108, 118, 78, CREAM, 0.97)
    # closed blissful eyes: thick downward curves
    cv.arc(hx - 92, hy - 18, 46, 34, math.radians(15), math.radians(165), 9, INK)
    cv.arc(hx + 88, hy - 18, 46, 34, math.radians(15), math.radians(165), 9, INK)
    # happy cheek blush
    cv.ellipse(hx - 140, hy + 62, 34, 19, PINK, 0.75)
    cv.ellipse(hx + 138, hy + 62, 34, 19, PINK, 0.75)
    # nose + contented mouth
    outlined_poly(cv, [(hx - 26, hy + 66), (hx + 26, hy + 66), (hx, hy + 94)], PINK, 4)
    cv.arc(hx - 30, hy + 96, 32, 26, math.radians(10), math.radians(160), 7, INK)
    cv.arc(hx + 30, hy + 96, 32, 26, math.radians(20), math.radians(170), 7, INK)
    # whiskers
    for sgn in (-1, 1):
        for i, dy in enumerate((-14, 12, 38)):
            cv.bezier((hx + sgn * 92, hy + 78 + dy * 0.4),
                      (hx + sgn * 190, hy + 62 + dy),
                      (hx + sgn * 255, hy + 70 + dy * 1.3),
                      (hx + sgn * 300, hy + 88 + dy * 1.5), 3.2, WHITE, 0.9)
    # drool / snot bubble at the nose — deep sleep
    bx, by = hx + 58, hy + 108
    cv.circle(bx, by, 34, (170, 225, 250), 0.55)
    cv.ring(bx, by, 34, 4, (120, 195, 235), 0.9)
    cv.circle(bx - 12, by - 13, 9, WHITE, 0.95)
    cv.circle(bx + 14, by + 16, 5, WHITE, 0.7)
    # dream bubbles drifting up-left (no letters, just bubbles + tiny fish)
    for cx, cy, r in ((150, 300, 17), (108, 238, 27), (168, 150, 46)):
        cv.circle(cx, cy, r, (255, 244, 220), 0.5)
        cv.ring(cx, cy, r, 4, WHITE, 0.85)
        cv.circle(cx - r * 0.35, cy - r * 0.35, r * 0.22, WHITE, 0.9)
    # tiny dream fish inside the big bubble
    fx, fy = 168, 150
    outlined_ellipse(cv, fx, fy, 26, 14, (90, 180, 230), 3)
    outlined_poly(cv, [(fx + 22, fy), (fx + 40, fy - 14), (fx + 40, fy + 14)], (90, 180, 230), 3)
    cv.circle(fx - 13, fy - 3, 3.5, INK)

    # ================= discarded tools at the base =================
    # tipped bucket (water already tried)
    outlined_poly(cv, [(96, 918), (196, 918), (178, 1002), (114, 1002)], (140, 160, 180), 7)
    cv.ellipse(146, 918, 50, 13, (190, 210, 228))
    cv.ellipse(146, 918, 38, 9, (110, 190, 235))
    cv.arc(146, 912, 52, 40, math.radians(180), math.radians(360), 6, INK)
    cv.ellipse(232, 1006, 52, 12, (110, 190, 235), 0.8)   # spilt puddle
    # hammer lying in the blanket, clear of the paw
    cv.capsule(520, 1006, 596, 952, 13, INK)
    cv.capsule(520, 1006, 596, 952, 9, (176, 120, 70))
    outlined_poly(cv, [(562, 916), (642, 940), (628, 986), (548, 962)], (120, 128, 142), 7)
    # bent cymbal / gong
    outlined_ellipse(cv, 452, 972, 62, 20, GOLD, 6)
    cv.ellipse(452, 964, 22, 10, (255, 226, 130))
    cv.polyline([(412, 958), (434, 972), (448, 960), (472, 974), (492, 962)],
                4, INK, 0.7)                               # zigzag crack

    # ================= climbing rope up the cat =================
    rope = [(948, 952), (962, 800), (930, 640), (856, 520), (768, 452), (700, 420)]
    cv.polyline(rope, 9, INK)
    cv.polyline(rope, 6, (232, 205, 160))
    for i in range(len(rope) - 1):  # rope twist ticks
        for t in (0.25, 0.5, 0.75):
            x = rope[i][0] + (rope[i + 1][0] - rope[i][0]) * t
            y = rope[i][1] + (rope[i + 1][1] - rope[i][1]) * t
            cv.capsule(x - 7, y - 7, x + 7, y + 7, 3, (170, 140, 95))
    for x, y in ((962, 800), (930, 640), (856, 520)):  # pitons in the fur
        cv.circle(x, y, 10, (150, 158, 172))
        cv.ring(x, y, 10, 4, INK)
    # coiled rope at the base
    for r in (46, 33, 20):
        cv.ring(948, 962, r, 9, (232, 205, 160))
        cv.ring(948, 962, r + 5, 3, INK, 0.6)

    # flag planted in the fur (summit!)
    cv.capsule(812, 478, 812, 300, 7, INK)
    cv.capsule(812, 478, 812, 300, 4, (200, 200, 208))
    outlined_poly(cv, [(812, 302), (916, 332), (812, 372)], RED, 6)
    cv.circle(812, 296, 11, GOLD)
    cv.ring(812, 296, 11, 4, INK)

    # ================= THE CLOCK (mountaineer, on the cat's back) =================
    kx, ky, kr = 648, 330, 104
    # rattle motion arcs around the whole clock
    for r, a0, a1 in ((150, -2.6, -1.7), (150, -1.35, -0.45), (172, -2.45, -1.85),
                      (172, -1.2, -0.6), (150, 0.5, 1.25), (172, 0.65, 1.1)):
        cv.arc(kx, ky, r, r, a0, a1, 7, WHITE, 0.85)
    # fur dents where the boots dig in
    cv.ellipse(kx - 88, ky + 168, 52, 16, CAT_D, 0.55)
    cv.ellipse(kx + 104, ky + 162, 52, 16, CAT_D, 0.55)
    # legs braced on the fur, boots
    cv.capsule(kx - 44, ky + 88, kx - 78, ky + 148, 15, INK)
    cv.capsule(kx + 48, ky + 88, kx + 92, ky + 142, 15, INK)
    outlined_ellipse(cv, kx - 88, ky + 154, 34, 17, RED_D, 6)
    outlined_ellipse(cv, kx + 104, ky + 148, 34, 17, RED_D, 6)
    # little backpack
    outlined_ellipse(cv, kx + 104, ky + 30, 34, 52, TEAL, 7)
    cv.ellipse(kx + 104, ky + 2, 30, 20, (70, 170, 185))
    cv.capsule(kx + 82, ky - 18, kx + 126, ky - 18, 6, INK)

    # bells (gold domes) + ringing hammer
    for sgn in (-1, 1):
        bx2, by2 = kx + sgn * 88, ky - 108
        cv.capsule(kx + sgn * 52, ky - 78, bx2, by2 + 18, 10, INK)
        cv.arc(bx2, by2 + 16, 46, 44, math.radians(180), math.radians(360), 30, INK)
        cv.arc(bx2, by2 + 16, 46, 44, math.radians(180), math.radians(360), 22, GOLD)
        cv.circle(bx2 - 14, by2 - 16, 10, (255, 240, 180), 0.9)
        cv.capsule(bx2 - 46, by2 + 16, bx2 + 46, by2 + 16, 8, INK)
    cv.capsule(kx, ky - 92, kx - 26, ky - 150, 8, INK)     # hammer arm
    outlined_circle(cv, kx - 32, ky - 158, 17, (150, 158, 172), 5)
    for sgn in (-1, 1):                                     # bell sound ticks
        for i, r in enumerate((66, 88)):
            cv.arc(kx + sgn * 88, ky - 108, r, r,
                   math.radians(200 if sgn < 0 else 290),
                   math.radians(250 if sgn < 0 else 340), 6, GOLD, 0.95)

    # body + face
    outlined_circle(cv, kx, ky, kr, RED, 9)
    cv.circle(kx - 34, ky - 44, 62, (240, 110, 90), 0.55)
    outlined_circle(cv, kx, ky, kr - 24, CREAM, 6)
    # ticks only — NO numerals
    for i in range(12):
        a = i * math.tau / 12
        r1 = kr - 38 if i % 3 == 0 else kr - 34
        cv.capsule(kx + r1 * math.sin(a), ky - r1 * math.cos(a),
                   kx + (kr - 27) * math.sin(a), ky - (kr - 27) * math.cos(a),
                   5 if i % 3 == 0 else 3, INK)
    # hands (dawn, about seven) kept short and clear of the face features
    cv.capsule(kx, ky + 6, kx - 32, ky + 30, 7, INK)
    cv.capsule(kx, ky + 6, kx + 4, ky - 34, 5, INK)
    # frantic face: squeezed-shut shouting eyes, wide open mouth
    cv.polyline([(kx - 56, ky - 36), (kx - 34, ky - 22), (kx - 56, ky - 8)], 9, INK)
    cv.polyline([(kx + 56, ky - 36), (kx + 34, ky - 22), (kx + 56, ky - 8)], 9, INK)
    # angry brows
    cv.capsule(kx - 56, ky - 52, kx - 26, ky - 38, 8, INK)
    cv.capsule(kx + 56, ky - 52, kx + 26, ky - 38, 8, INK)
    # screaming mouth with tongue
    outlined_ellipse(cv, kx, ky + 42, 30, 36, (120, 24, 30), 6)
    cv.ellipse(kx, ky + 60, 19, 15, PINK)
    cv.ellipse(kx, ky + 20, 24, 10, WHITE)                  # teeth
    # flushed cheeks
    cv.ellipse(kx - 62, ky + 26, 15, 10, PINK, 0.8)
    cv.ellipse(kx + 62, ky + 26, 15, 10, PINK, 0.8)
    cv.circle(kx, ky + 6, 9, RED_D)                         # centre pin
    cv.ring(kx, ky + 6, 9, 3, INK)

    # arm 1: megaphone aimed at the cat's ear
    cv.capsule(kx - 92, ky + 30, kx - 140, ky + 2, 14, INK)
    cv.circle(kx - 144, ky, 15, WHITE)
    cv.ring(kx - 144, ky, 15, 5, INK)
    # megaphone cone pointing left-down toward the ear (hx+128, hy-262)
    mx, my = kx - 150, ky - 6
    outlined_poly(cv, [(mx, my - 16), (mx - 128, my - 72), (mx - 128, my + 52), (mx, my + 20)], GOLD, 7)
    outlined_ellipse(cv, mx - 128, my - 10, 20, 62, (255, 226, 130), 7)
    cv.ellipse(mx - 128, my - 10, 11, 46, RED_D)
    cv.capsule(mx - 6, my + 18, mx - 2, my + 52, 9, INK)    # handle
    # sound arcs blasting from megaphone to the ear, bouncing off
    for r in (34, 62, 92):
        cv.arc(mx - 150, my - 10, r, r * 1.15,
               math.radians(128), math.radians(232), 8, WHITE, 0.95)
    # arm 2: fist shaking at the sky
    cv.capsule(kx + 94, ky - 6, kx + 150, ky - 74, 14, INK)
    cv.circle(kx + 156, ky - 84, 19, WHITE)
    cv.ring(kx + 156, ky - 84, 19, 5, INK)
    for dx in (-12, 0, 12):
        cv.capsule(kx + 156 + dx, ky - 100, kx + 156 + dx, ky - 88, 4, INK, 0.7)

    # sweat flying off the clock
    sweat(cv, kx - 128, ky - 118, 15, math.radians(215))
    sweat(cv, kx + 138, ky - 140, 13, math.radians(325))
    sweat(cv, kx + 168, ky - 30, 12, math.radians(355))
    sweat(cv, kx - 160, ky + 74, 12, math.radians(160))
    sweat(cv, kx + 60, ky - 196, 11, math.radians(280))

    # gentle dawn sparkles near the cat (peace) vs clock chaos
    for x, y in ((120, 470), (90, 620), (950, 330)):
        star(cv, x, y, 13, (255, 240, 190))

    # paper-grain dither for craft / file richness
    for _ in range(26000):
        x, y = rng.randrange(W), rng.randrange(H)
        i = (y * W + x) * 3
        d = rng.choice((-7, -4, 4, 7))
        for c in range(3):
            cv.px[i + c] = max(0, min(255, cv.px[i + c] + d))
    return cv

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else None
    if out is None:
        out = "/output/entry.png" if os.path.isdir("/output") else "output/entry.png"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    n = draw().save_png(out)
    print(f"wrote {out} {W}x{H} {n} bytes")

if __name__ == "__main__":
    main()
