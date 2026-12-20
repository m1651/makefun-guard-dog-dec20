#!/usr/bin/env python3
"""Wordless comedy picture: a proud guard dog boosts a raccoon to the cookie jar.

Stdlib only. Draws flat shapes on a 2x supersampled buffer, box-downscales
to 1024x1024, and writes a PNG with zlib/struct. No text anywhere.
"""
import math
import os
import struct
import zlib

W = 1024
SS = 2
SW = W * SS

# palette
INK = (58, 38, 32)
WALL = (255, 231, 196)
WALL2 = (255, 219, 168)
TILE = (247, 205, 155)
FLOOR = (196, 122, 74)
FLOOR2 = (176, 104, 60)
TEAL = (43, 128, 133)
TEAL_D = (31, 98, 104)
TEAL_L = (74, 158, 160)
WOOD = (146, 90, 52)
WOOD_L = (184, 122, 72)
DOG = (240, 178, 84)
DOG_D = (214, 144, 58)
DOG_EAR = (146, 88, 48)
CREAM = (255, 243, 214)
PINK = (244, 120, 140)
PINK_D = (214, 84, 108)
NAVY = (38, 62, 110)
NAVY_L = (58, 88, 146)
GOLD = (250, 196, 60)
RED = (214, 64, 64)
GREY = (150, 152, 160)
GREY_D = (96, 98, 110)
GREY_L = (205, 207, 214)
WHITE = (255, 252, 245)
BLACK = (35, 28, 30)
COOKIE = (222, 160, 88)
CHOC = (96, 54, 34)
GLASS = (196, 232, 236)
SACK = (122, 92, 150)
SACK_D = (94, 68, 120)


class Canvas:
    def __init__(self):
        self.buf = bytearray(SW * SW * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= SW:
            return
        x0 = max(0, x0)
        x1 = min(SW - 1, x1)
        if x1 < x0:
            return
        i = (y * SW + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(col) * n

    def rect(self, x, y, w, h, col):
        x0, y0 = int(x * SS), int(y * SS)
        x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
        for yy in range(y0, y1 + 1):
            self.span(yy, x0, x1, col)

    def ellipse(self, cx, cy, rx, ry, col):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for yy in range(y0, y1 + 1):
            t = (yy + 0.5 - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, int(cx - dx), int(cx + dx), col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def poly(self, pts, col):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for yy in range(y0, y1 + 1):
            yc = yy + 0.5
            xs = []
            for i in range(n):
                x1, y1e = pts[i]
                x2, y2e = pts[(i + 1) % n]
                if (y1e <= yc < y2e) or (y2e <= yc < y1e):
                    xs.append(x1 + (yc - y1e) * (x2 - x1) / (y2e - y1e))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, int(xs[i]), int(xs[i + 1]), col)

    def capsule(self, x1, y1, x2, y2, r, col):
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        px, py = -dy / ln * r, dx / ln * r
        self.poly([(x1 + px, y1 + py), (x2 + px, y2 + py),
                   (x2 - px, y2 - py), (x1 - px, y1 - py)], col)
        self.circle(x1, y1, r, col)
        self.circle(x2, y2, r, col)

    def line(self, x1, y1, x2, y2, w, col):
        self.capsule(x1, y1, x2, y2, w / 2, col)

    def ol_line(self, x1, y1, x2, y2, w, col, ow=7):
        self.capsule(x1, y1, x2, y2, w / 2 + ow, INK)
        self.capsule(x1, y1, x2, y2, w / 2, col)

    def ol_ellipse(self, cx, cy, rx, ry, col, ow=7):
        self.ellipse(cx, cy, rx + ow, ry + ow, INK)
        self.ellipse(cx, cy, rx, ry, col)

    def ol_circle(self, cx, cy, r, col, ow=7):
        self.ol_ellipse(cx, cy, r, r, col, ow)

    def ol_poly(self, pts, col, ow=7):
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            self.capsule(x1, y1, x2, y2, ow, INK)
        self.poly(pts, col)

    def rrect(self, x, y, w, h, r, col):
        self.rect(x + r, y, w - 2 * r, h, col)
        self.rect(x, y + r, w, h - 2 * r, col)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, col)

    def ol_rrect(self, x, y, w, h, r, col, ow=7):
        self.rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, INK)
        self.rrect(x, y, w, h, r, col)

    def arc(self, cx, cy, rx, ry, a0, a1, w, col):
        steps = max(8, int(abs(a1 - a0) * 40))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.capsule(prev[0], prev[1], p[0], p[1], w / 2, col)
            prev = p

    def heart(self, cx, cy, s, col):
        pts = []
        for i in range(40):
            t = 2 * math.pi * i / 40
            x = 16 * math.sin(t) ** 3
            y = (13 * math.cos(t) - 5 * math.cos(2 * t)
                 - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + x * s / 16, cy - y * s / 16))
        self.ol_poly(pts, col, 4)

    def star(self, cx, cy, r, col):
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        self.ol_poly(pts, col, 4)

    def cookie(self, cx, cy, r):
        self.ol_circle(cx, cy, r, COOKIE, 5)
        for dx, dy in ((-0.4, -0.3), (0.35, -0.45), (0.05, 0.1),
                       (-0.45, 0.4), (0.5, 0.35), (-0.05, -0.6)):
            self.circle(cx + dx * r, cy + dy * r, max(3, r * 0.16), CHOC)


def draw(c):
    # ---- room ----
    c.rect(0, 0, W, W, WALL)
    for x in range(0, W, 128):                      # faint wall tiles
        c.rect(x, 0, 4, 880, TILE)
    for y in range(0, 880, 128):
        c.rect(0, y, W, 4, TILE)
    c.rect(0, 880, W, 144, FLOOR)
    for x in range(-200, W, 220):
        c.line(x, 1024, x + 90, 880, 6, FLOOR2)
    c.rect(0, 872, W, 10, FLOOR2)

    # window with moon, top-left corner (night heist)
    c.ol_rrect(38, 36, 196, 196, 18, (44, 58, 96), 8)
    c.circle(165, 105, 34, (250, 230, 160))
    c.circle(148, 96, 30, (44, 58, 96))
    for sx, sy in ((80, 80), (105, 150), (70, 185), (195, 180)):
        c.star(sx, sy, 9, (255, 240, 190))
    c.rect(128, 36, 8, 196, WOOD)
    c.rect(38, 128, 196, 8, WOOD)

    # ---- kitchen counter (right) ----
    c.rect(452, 588, 572, 300, TEAL)
    c.rect(452, 588, 572, 26, TEAL_L)
    for dx in (486, 676, 866):                      # cabinet doors
        c.ol_rrect(dx, 640, 158, 216, 14, TEAL_D, 5)
        c.circle(dx + 132, 748, 9, GOLD)
    c.ol_rrect(438, 540, 600, 54, 16, WOOD_L, 8)   # counter top
    c.rect(438, 578, 600, 8, WOOD)

    # cookie jar on the counter, lid flipped open
    c.ol_rrect(812, 356, 176, 192, 34, GLASS, 8)
    for cx, cy, r in ((858, 470, 40), (932, 486, 42), (896, 418, 38),
                       (850, 528, 34), (940, 540, 30)):
        c.cookie(cx, cy, r)
    c.ellipse(900, 362, 92, 24, INK)
    c.ellipse(900, 358, 84, 19, (70, 44, 36))       # dark jar mouth
    c.line(836, 396, 836, 452, 9, WHITE)            # glass shine

    # cookies spilled across the counter toward the raccoon
    c.cookie(756, 520, 28)
    c.cookie(706, 534, 22)

    # ---- dog tail + wag arcs (behind body) ----
    for rr in (118, 162):
        c.arc(168, 700, rr, rr * 1.2, 3.65, 4.45, 11, DOG_D)
    c.ol_line(215, 790, 104, 652, 52, DOG, 8)        # tail up, wagging
    c.ol_circle(100, 640, 34, CREAM, 7)

    # ---- dog legs / feet ----
    c.ol_line(238, 820, 222, 934, 74, DOG, 8)
    c.ol_line(392, 820, 420, 934, 74, DOG, 8)
    c.ol_ellipse(216, 950, 74, 34, DOG, 8)
    c.ol_ellipse(438, 950, 74, 34, DOG, 8)
    for fx in (182, 216, 250, 404, 438, 472):
        c.line(fx, 932, fx, 958, 6, INK)

    # ---- dog body ----
    c.ol_ellipse(315, 700, 196, 238, DOG, 9)
    c.ol_ellipse(330, 740, 122, 168, CREAM, 0)
    c.ellipse(330, 740, 122, 168, CREAM)
    c.ellipse(212, 640, 42, 66, DOG_D)              # spot

    # collar + guard badge
    c.arc(322, 520, 138, 92, 0.25, math.pi - 0.25, 34, INK)
    c.arc(322, 520, 138, 92, 0.25, math.pi - 0.25, 22, RED)
    c.star(322, 622, 34, GOLD)
    c.circle(322, 622, 10, (214, 150, 30))

    # ---- dog head ----
    c.ol_ellipse(168, 392, 58, 128, DOG_EAR, 8)     # floppy ears
    c.ol_ellipse(486, 380, 58, 122, DOG_EAR, 8)
    c.ol_circle(326, 372, 178, DOG, 9)
    c.ellipse(238, 300, 54, 44, DOG_D)              # head spot
    # guard cap, tilted proudly
    c.ol_poly([(196, 268), (226, 168), (330, 128), (446, 172),
               (462, 262), (330, 226)], NAVY, 8)
    c.ol_ellipse(462, 254, 70, 24, NAVY_L, 7)       # brim toward raccoon
    c.star(332, 196, 26, GOLD)
    # muzzle
    c.ol_ellipse(352, 452, 118, 82, CREAM, 7)
    c.ol_ellipse(392, 414, 44, 32, BLACK, 5)        # nose
    c.ellipse(378, 402, 14, 9, WHITE)
    # huge open grin + tongue lolling out
    c.ol_poly([(256, 462), (306, 536), (420, 534), (472, 452),
               (404, 492), (314, 494)], (122, 44, 52), 7)
    c.ol_ellipse(404, 540, 36, 50, PINK, 6)
    c.line(404, 508, 404, 574, 7, PINK_D)
    # eyes: wide, gleeful, glancing up at the raccoon
    for ex in (262, 404):
        c.ol_ellipse(ex, 348, 34, 42, WHITE, 6)
        c.circle(ex + 13, 334, 17, BLACK)
        c.circle(ex + 19, 327, 6, WHITE)
    c.arc(262, 300, 42, 26, math.pi * 1.12, math.pi * 1.85, 13, INK)
    c.arc(404, 300, 42, 26, math.pi * 1.12, math.pi * 1.85, 13, INK)
    c.ellipse(212, 446, 30, 18, (248, 170, 150))    # blush
    c.ellipse(468, 438, 28, 17, (248, 170, 150))

    # ---- dog front legs: both paws raised as a platform ----
    c.ol_line(452, 660, 566, 556, 66, DOG, 8)
    c.ol_line(470, 760, 622, 566, 66, DOG, 8)
    c.ol_ellipse(584, 544, 62, 34, DOG, 8)          # paws under raccoon
    c.ol_ellipse(648, 552, 62, 34, DOG, 8)
    for fx in (552, 586, 620, 618, 652, 686):
        c.line(fx, 528, fx, 552, 6, INK)

    # ---- raccoon standing on the paws ----
    # striped tail curling out behind: one outlined path, bands across it
    tail = [(556, 488), (486, 532), (446, 470), (468, 398), (530, 380)]
    for wdt, col in ((78, INK), (62, GREY)):
        for i in range(len(tail) - 1):
            c.line(tail[i][0], tail[i][1], tail[i + 1][0], tail[i + 1][1],
                   wdt, col)
    for x1, y1, x2, y2 in ((508, 490, 534, 530), (446, 514, 486, 488),
                           (434, 427, 480, 441), (492, 368, 506, 410)):
        c.line(x1, y1, x2, y2, 19, GREY_D)
    # legs / feet planted on dog paws
    c.ol_line(596, 478, 586, 532, 40, GREY_D, 6)
    c.ol_line(664, 478, 656, 540, 40, GREY_D, 6)
    c.ol_ellipse(584, 536, 36, 17, GREY_D, 5)
    c.ol_ellipse(658, 544, 36, 17, GREY_D, 5)
    # chubby body
    c.ol_ellipse(628, 430, 92, 104, GREY, 8)
    c.ellipse(632, 458, 56, 66, GREY_L)
    # arm reaching deep toward the jar
    c.ol_line(694, 408, 806, 372, 38, GREY, 6)
    c.ol_circle(816, 368, 27, GREY_D, 5)
    # arm stuffing a cookie into its mouth
    c.ol_line(684, 428, 722, 356, 38, GREY, 6)
    # head
    c.ol_poly([(566, 268), (556, 196), (618, 226)], GREY, 7)   # ears
    c.ol_poly([(676, 224), (736, 192), (726, 268)], GREY, 7)
    c.poly([(576, 248), (572, 214), (602, 232)], PINK)
    c.poly([(694, 230), (722, 210), (718, 246)], PINK)
    c.ol_circle(646, 292, 92, GREY_L, 8)
    # bandit mask
    c.ol_ellipse(646, 282, 88, 40, GREY_D, 5)
    for ex in (612, 682):                           # sly, pleased eyes
        c.ellipse(ex, 282, 21, 24, WHITE)
        c.circle(ex + 8, 280, 11, BLACK)
        c.circle(ex + 12, 275, 4, WHITE)
        c.arc(ex, 272, 24, 14, math.pi * 1.15, math.pi * 1.85, 8, INK)
    # stuffed cheeks + smug grin
    c.ol_ellipse(576, 340, 40, 34, GREY_L, 5)
    c.ol_ellipse(718, 340, 40, 34, GREY_L, 5)
    c.ol_ellipse(647, 338, 42, 30, WHITE, 5)
    c.ol_ellipse(647, 322, 17, 12, BLACK, 4)
    c.arc(647, 336, 34, 24, 0.25, math.pi - 0.5, 9, INK)
    c.cookie(736, 356, 30)                          # cookie at its mouth
    c.ol_circle(720, 368, 20, GREY_D, 5)            # paw holding it in

    # flying cookies + sparkle of joy
    c.cookie(792, 214, 28)
    c.cookie(548, 236, 26)
    c.cookie(888, 252, 24)
    c.heart(512, 168, 34, PINK)
    c.heart(596, 108, 24, RED)
    c.star(478, 286, 18, GOLD)
    c.star(952, 150, 20, GOLD)
    for sx, sy in ((742, 150), (540, 330), (760, 420)):
        c.star(sx, sy, 12, GOLD)


def downscale(buf):
    out = bytearray(W * W * 3)
    for y in range(W):
        r0 = (2 * y) * SW * 3
        r1 = r0 + SW * 3
        o = y * W * 3
        for x in range(W):
            i = r0 + x * 6
            j = r1 + x * 6
            out[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            out[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4]) >> 2
            out[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5]) >> 2
            o += 3
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(W):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    c = Canvas()
    draw(c)
    data = png_bytes(downscale(c.buf))
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as f:
            f.write(data)
    except OSError:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "entry.png"), "wb") as f:
            f.write(data)


if __name__ == "__main__":
    main()
