#!/usr/bin/env python3
"""Sum up 6 December's world news in one image -- news-image-20261206.

Draws a 1024x1024 PNG front page for Sunday 6 December 2026: one lead
story plus five smaller stories, every story naming its source and the
date 6 December 2026.

Pure Python standard library at runtime. Text is drawn from a glyph atlas
(fontdata.py, DejaVu glyphs rendered at 64 px em) scaled with a box filter;
the PNG is encoded by hand with zlib. No network, no randomness, no clock:
two runs write byte-identical output.

Stories were verified against news reported on 6 December 2026
(The Straits Times, Agence France-Presse, Associated Press, The Manila Times).
"""

import base64
import json
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fontdata  # noqa: E402  (glyph atlas, generated from system DejaVu fonts)

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
PAPER = (250, 246, 238)
CARD = (255, 253, 248)
INK = (22, 22, 20)
NAVY = (18, 38, 66)
GOLD = (201, 162, 60)
RED = (150, 32, 28)
TEAL = (14, 84, 80)
OCHRE = (162, 112, 30)
MAROON = (108, 30, 38)
SKY = (66, 122, 170)
GRAY = (110, 106, 96)
WHITE = (255, 255, 255)
CREAM = (238, 226, 198)

# ---------------------------------------------------------------- stories
# (kicker, headline, body, source, scene, accent)
STORIES = [
    ("UNITED STATES  |  LEAD STORY",
     "Firing squad executes Fort Hood gunman",
     "Former US Army Major Nidal Hasan was executed on Saturday at Fort "
     "Hood, Texas, for the 2009 rampage that killed 13 people. It was "
     "the first execution of a US soldier in 65 years, the Army said.",
     "Source: The Straits Times  |  6 December 2026",
     "scales", RED),
    ("UNITED STATES",
     "Trump defends foreign policy at Reagan Library",
     "President Donald Trump used a speech at the Reagan Library to "
     "defend his foreign policy after a run of electoral setbacks.",
     "Source: Associated Press  |  6 December 2026",
     "library", MAROON),
    ("THE GULF",
     "F-16 lost over Strait of Hormuz",
     "An F-16 fighter jet went down over the Strait of Hormuz, and a "
     "drone boat helped rescue the pilot.",
     "Source: The Manila Times  |  6 December 2026",
     "rescue", SKY),
    ("CHINA",
     "26 die in China tunnel fire",
     "A fire in an expressway tunnel in eastern China killed 26 people "
     "— the world's deadliest road tunnel fire.",
     "Source: Agence France-Presse  |  6 December 2026",
     "tunnel", OCHRE),
    ("PAKISTAN",
     "Gunmen kill eight at Pakistan mine",
     "Militants attacked Barrick's Reko Diq copper-gold mine, killing "
     "an Australian, two South Africans and five Pakistanis.",
     "Source: The Straits Times  |  6 December 2026",
     "headframe", NAVY),
    ("MIDDLE EAST",
     "Missile for Riyadh intercepted",
     "The Saudi-led coalition said it shot down a missile bound for "
     "Riyadh after Houthi threats, and launched a response.",
     "Source: The Manila Times  |  6 December 2026",
     "radar", TEAL),
]

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)
        self.rect(0, 0, w, h, bg)

    def rect(self, x, y, w, h, c):
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.w, x + w), min(self.h, y + h)
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(c) * (x1 - x0)
        for yy in range(y0, y1):
            o = (yy * self.w + x0) * 3
            self.px[o:o + len(row)] = row

    def hline(self, x, y, w, c, t=1):
        self.rect(x, y, w, t, c)

    def circle(self, cx, cy, r, c):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            self.rect(cx - dx, cy + dy, 2 * dx + 1, 1, c)

    def poly(self, pts, c):
        """Scanline fill of a simple polygon."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        for y in range(max(0, min(ys)), min(self.h, max(ys) + 1)):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.rect(int(xs[i]), y, max(1, int(xs[i + 1]) - int(xs[i])), 1, c)

    def border(self, x, y, w, h, c, t=2):
        self.rect(x, y, w, t, c)
        self.rect(x, y + h - t, w, t, c)
        self.rect(x, y, t, h, c)
        self.rect(x + w - t, y, t, h, c)


# ---------------------------------------------------------------- fonts
_ATLAS = None


def _atlas():
    global _ATLAS
    if _ATLAS is None:
        raw = zlib.decompress(base64.b85decode(fontdata.ATLAS_B85))
        _ATLAS = json.loads(raw.decode("utf-8"))
    return _ATLAS


class Font:
    def __init__(self, name):
        a = _atlas()[name]
        self.asc, self.desc = a["asc"], a["desc"]
        self.glyphs = a["glyphs"]
        self._scaled = {}

    def width(self, text, size):
        f = size / 64.0
        return sum(self.glyphs.get(ch, {"a": 30})["a"] * f
                   for ch in text)

    def _glyph(self, ch, size):
        key = (ch, size)
        hit = self._scaled.get(key)
        if hit is not None:
            return hit
        g = self.glyphs.get(ch)
        if g is None or g["w"] == 0:
            out = (0, 0, b"", 0, 0)
            self._scaled[key] = out
            return out
        f = size / 64.0
        sw, sh = g["w"], g["h"]
        dw = max(1, int(round(sw * f)))
        dh = max(1, int(round(sh * f)))
        src = zlib.decompress(base64.b85decode(g["d"]))
        out = bytearray(dw * dh)
        if f >= 1.0:
            for dy in range(dh):
                sy = min(sh - 1, int(dy / f))
                for dx in range(dw):
                    sx = min(sw - 1, int(dx / f))
                    out[dy * dw + dx] = src[sy * sw + sx]
        else:
            for dy in range(dh):
                y0 = int(dy / f)
                y1 = max(y0 + 1, int((dy + 1) / f))
                for dx in range(dw):
                    x0 = int(dx / f)
                    x1 = max(x0 + 1, int((dx + 1) / f))
                    tot = 0
                    for sy in range(y0, min(sh, y1)):
                        base = sy * sw
                        for sx in range(x0, min(sw, x1)):
                            tot += src[base + sx]
                    out[dy * dw + dx] = tot // ((min(sh, y1) - y0) *
                                               (min(sw, x1) - x0))
        res = (dw, dh, bytes(out), int(round(g["l"] * f)),
               int(round(g["t"] * f)))
        self._scaled[key] = res
        return res

    def draw(self, cv, x, baseline, text, size, color):
        cx = x
        f = size / 64.0
        r, g, b = color
        for ch in text:
            gl = self.glyphs.get(ch)
            if gl is None:
                cx += int(30 * f)
                continue
            dw, dh, data, loff, toff = self._glyph(ch, size)
            if dw and dh:
                gx, gy = int(cx) + loff, int(baseline) + toff
                for dy in range(dh):
                    yy = gy + dy
                    if yy < 0 or yy >= cv.h:
                        continue
                    row = dy * dw
                    for dx in range(dw):
                        a = data[row + dx]
                        if a == 0:
                            continue
                        xx = gx + dx
                        if xx < 0 or xx >= cv.w:
                            continue
                        o = (yy * cv.w + xx) * 3
                        if a == 255:
                            cv.px[o], cv.px[o + 1], cv.px[o + 2] = r, g, b
                        else:
                            cv.px[o] = (cv.px[o] * (255 - a) + r * a) // 255
                            cv.px[o + 1] = (cv.px[o + 1] * (255 - a) + g * a) // 255
                            cv.px[o + 2] = (cv.px[o + 2] * (255 - a) + b * a) // 255
            cx += gl["a"] * f
        return cx

    def wrap(self, text, size, max_w):
        lines, cur = [], ""
        for word in text.split(" "):
            trial = (cur + " " + word).strip()
            if self.width(trial, size) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines


SERIF_B = Font("serif_b")
SANS = Font("sans")
SANS_B = Font("sans_b")


def text(cv, x, baseline, s, font, size, color):
    return font.draw(cv, x, baseline, s, size, color)


def para(cv, x, y, s, font, size, color, max_w, leading):
    """Draw a wrapped paragraph; y is the first baseline. Returns next y."""
    for line in font.wrap(s, size, max_w):
        font.draw(cv, x, y, line, size, color)
        y += leading
    return y


def centered(cv, cx, baseline, s, font, size, color):
    w = font.width(s, size)
    return font.draw(cv, int(cx - w / 2), baseline, s, size, color)


# ---------------------------------------------------------------- scenes
def scene(cv, x, y, w, h, kind):
    """Small flat illustration inside a card's picture area."""
    if kind == "scales":
        cv.rect(x, y, w, h, NAVY)
        for i in range(12):
            cv.circle(x + 24 + i * 26, y + 18 + (i % 3) * 6, 2, (150, 170, 200))
        cx0, top = x + w // 2, y + 42
        cv.rect(cx0 - 3, top, 6, h - 96, GOLD)
        cv.circle(cx0, top - 6, 8, GOLD)
        cv.rect(cx0 - 88, top + 8, 176, 5, GOLD)
        for s in (-1, 1):
            px = cx0 + s * 78
            cv.poly([(px - 4, top + 13), (px + 4, top + 13), (px, top + 52)],
                    GOLD)
            cv.poly([(px - 46, top + 56), (px + 46, top + 56), (px, top + 96)],
                    CREAM)
        cv.rect(cx0 - 52, y + h - 26, 104, 8, GOLD)
        cv.rect(cx0 - 66, y + h - 18, 132, 8, (160, 130, 70))
    elif kind == "tunnel":
        cv.rect(x, y, w, h, (38, 38, 42))
        # tunnel mouth on the right, smoke drifting left
        cv.rect(x + w - 96, y + 18, 78, h - 36, (8, 8, 10))
        cv.circle(x + w - 57, y + 22, 39, (8, 8, 10))
        for (sx, sy, sr) in [(30, 22, 12), (58, 14, 9), (84, 26, 11),
                             (44, 40, 8), (70, 44, 7)]:
            cv.circle(x + sx, y + sy, sr, (120, 118, 112))
        for (fx, fy, fs, fc) in [(0, 0, 22, (240, 120, 20)),
                                 (-14, 6, 15, (250, 190, 40)),
                                 (14, 8, 13, (250, 190, 40))]:
            cx0, cy0 = x + w - 57 + fx, y + h - 34 + fy
            cv.poly([(cx0, cy0 - fs), (cx0 + fs // 2, cy0 + 4),
                     (cx0 + fs // 4, cy0 + fs // 2),
                     (cx0 - fs // 4, cy0 + fs // 2),
                     (cx0 - fs // 2, cy0 + 4)], fc)
        cv.rect(x, y + h - 14, w, 14, (72, 72, 76))
        for i in range(6):
            cv.rect(x + 10 + i * (w // 6), y + h - 8, 20, 3, (240, 230, 200))
    elif kind == "headframe":
        cv.rect(x, y, w, h, (196, 168, 118))
        cv.poly([(x, y + h), (x + w // 4, y + 10), (x + w // 2, y + h)],
                (140, 100, 58))
        cv.poly([(x + w // 2, y + h), (x + 3 * w // 4, y + 26),
                 (x + w, y + h)], (116, 82, 46))
        # mine headframe tower
        tx = x + w - 74
        cv.poly([(tx, y + h - 10), (tx + 12, y + 16), (tx + 34, y + 16),
                 (tx + 46, y + h - 10)], (52, 44, 36))
        cv.circle(tx + 23, y + 22, 11, (52, 44, 36))
        cv.rect(tx - 8, y + 10, 62, 8, (52, 44, 36))
        cv.rect(x + w // 2 - 24, y + h - 44, 48, 44, (24, 20, 16))
        cv.circle(x + w // 2, y + h - 44, 24, (24, 20, 16))
    elif kind == "radar":
        cv.rect(x, y, w, h, (8, 44, 40))
        cx0, cy0 = x + w // 2, y + h // 2 + 4
        for r in (58, 40, 22):
            for k in range(3):
                rr = r - k
                for dy in range(-rr, rr + 1):
                    dx = int((rr * rr - dy * dy) ** 0.5)
                    cv.rect(cx0 - dx, cy0 + dy, 1, 1, (60, 180, 120))
                    cv.rect(cx0 + dx, cy0 + dy, 1, 1, (60, 180, 120))
        cv.rect(cx0 - 58, cy0, 116, 1, (60, 180, 120))
        cv.rect(cx0, cy0 - 58, 1, 116, (60, 180, 120))
        # sweep + blip
        cv.poly([(cx0, cy0), (cx0 + 52, cy0 - 34), (cx0 + 44, cy0 - 22)],
                (120, 230, 160))
        cv.circle(cx0 + 30, cy0 - 26, 5, (250, 220, 90))
        cv.circle(cx0 + 30, cy0 - 26, 9, (250, 220, 90))
    elif kind == "library":
        cv.rect(x, y, w, h, MAROON)
        # bookshelves
        for row in range(2):
            yy = y + 12 + row * 26
            cv.rect(x + 14, yy, w - 28, 20, (70, 20, 26))
            for i in range(9):
                bx = x + 20 + i * ((w - 48) // 9)
                cv.rect(bx, yy + 2, 12, 16,
                        [(200, 170, 90), (140, 60, 50), (90, 120, 90),
                         (180, 140, 60)][i % 4])
        # podium + flag
        cv.rect(x + 18, y + h - 52, 3, 34, CREAM)
        cv.rect(x + 21, y + h - 52, 24, 7, RED)
        cv.rect(x + 21, y + h - 45, 24, 7, WHITE)
        cv.rect(x + 21, y + h - 52, 10, 7, (40, 70, 130))
        cv.poly([(x + w // 2 - 44, y + h - 30), (x + w // 2 + 44, y + h - 30),
                 (x + w // 2 + 36, y + h - 4), (x + w // 2 - 36, y + h - 4)],
                (52, 20, 26))
        cv.circle(x + w // 2, y + h - 38, 11, (226, 208, 176))
    elif kind == "rescue":
        cv.rect(x, y, w, h, SKY)
        cv.rect(x, y, w, 26, (250, 190, 110))
        cv.circle(x + w - 52, y + 40, 16, (250, 220, 130))
        # jet
        cv.poly([(x + w - 24, y + 44), (x + w - 84, y + 52),
                 (x + w - 84, y + 60), (x + w - 24, y + 56)], (30, 34, 40))
        cv.poly([(x + w - 68, y + 52), (x + w - 104, y + 32),
                 (x + w - 84, y + 54)], (30, 34, 40))
        cv.poly([(x + w - 68, y + 58), (x + w - 104, y + 80),
                 (x + w - 84, y + 58)], (30, 34, 40))
        # sea + rescue boat
        cv.rect(x, y + h - 30, w, 30, (20, 70, 112))
        for i in range(5):
            cv.circle(x + 16 + i * 56, y + h - 26, 9, (40, 100, 150))
        bx, by = x + 44, y + h - 26
        cv.poly([(bx, by), (bx + 64, by), (bx + 54, by + 14),
                 (bx + 10, by + 14)], (240, 120, 30))
        cv.rect(bx + 28, by - 12, 4, 12, (240, 120, 30))
        cv.rect(bx + 32, by - 12, 16, 8, WHITE)


# ---------------------------------------------------------------- page
def draw_page():
    cv = Canvas(W, H, PAPER)

    # ---- masthead band
    cv.rect(0, 0, W, 116, NAVY)
    cv.hline(0, 116, W, GOLD, 4)
    centered(cv, W // 2, 62, "THE WORLD IN A DAY", SERIF_B, 54, WHITE)
    text(cv, 24, 100, "SIX STORIES", SANS_B, 13, GOLD)
    centered(cv, W // 2, 100, "SUNDAY 6 DECEMBER 2026", SANS_B, 15, GOLD)
    w = SANS.width("ALL SOURCED", 13)
    text(cv, W - 24 - w, 100, "ALL SOURCED", SANS_B, 13, GOLD)

    # ---- lead story: picture on the left, text on the right
    lx, ly, lw, lh = 24, 132, W - 48, 320
    cv.rect(lx, ly, lw, lh, CARD)
    cv.border(lx, ly, lw, lh, INK, 2)
    k, headline, body, source, kind, accent = STORIES[0]
    ix, iy, iw, ih = lx + 20, ly + 20, 320, lh - 40
    scene(cv, ix, iy, iw, ih, kind)
    cv.border(ix, iy, iw, ih, INK, 2)
    tx = ix + iw + 24
    text_w = lx + lw - 24 - tx
    text(cv, tx, ly + 34, k, SANS_B, 14, accent)
    y = ly + 80
    for line in SERIF_B.wrap(headline, 40, text_w):
        SERIF_B.draw(cv, tx, y, line, 40, INK)
        y += 48
    y = para(cv, tx, y + 22, body, SANS, 16, INK, text_w, 22)
    assert y - 22 <= ly + lh - 30, "lead body overflows card"
    text(cv, tx, ly + lh - 20, source, SANS, 13, GRAY)

    # ---- row of 2, then row of 3. Text is laid out from measured line
    # counts, so nothing ever runs past a card or over its source line.
    rows = [(468, 2, 476, 256, 96, 20, 13, 17),
            (740, 3, 312, 252, 84, 19, 12, 15)]
    idx = 1
    for (ry, n, cw, ch, sh, hsize, bsize, blead) in rows:
        gap = 16
        total = n * cw + (n - 1) * gap
        x0 = (W - total) // 2
        for i in range(n):
            cx = x0 + i * (cw + gap)
            k, headline, body, source, kind, accent = STORIES[idx]
            idx += 1
            cv.rect(cx, ry, cw, ch, CARD)
            cv.border(cx, ry, cw, ch, INK, 2)
            scene(cv, cx + 2, ry + 2, cw - 4, sh, kind)
            text(cv, cx + 16, ry + sh + 26, k, SANS_B, 13, accent)
            y = ry + sh + 52
            for line in SERIF_B.wrap(headline, hsize, cw - 32):
                SERIF_B.draw(cv, cx + 16, y, line, hsize, INK)
                y += hsize + 5
            y = para(cv, cx + 16, y + 2, body, SANS, bsize, INK, cw - 32,
                     blead)
            assert y - blead <= ry + ch - 22, "card body overflows: %s" % k
            text(cv, cx + 16, ry + ch - 14, source, SANS, 11, GRAY)

    # ---- footer
    centered(cv, W // 2, 1014,
             "All six stories were reported on 6 December 2026  |  Sources: "
             "The Straits Times  •  AFP  •  Associated Press  •  The Manila Times",
             SANS, 12, GRAY)
    return cv


# ---------------------------------------------------------------- png
def chunk(typ, data):
    c = struct.pack(">I", len(data)) + typ + data
    return c + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)


def write_png(cv, path):
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * cv.w * 3:(y + 1) * cv.w * 3]
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    cv = draw_page()
    size = write_png(cv, path)
    # Self-check the file the gate will see: PNG signature, IHDR
    # dimensions, whole-file size cap. Fail loudly instead of shipping
    # an image the gate would refuse.
    with open(path, "rb") as f:
        data = f.read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "bad PNG signature"
    w, h = struct.unpack(">II", data[16:24])
    assert (w, h) == (W, H), "bad dimensions %dx%d" % (w, h)
    assert len(data) == size and size <= 1048576, \
        "entry.png exceeds 1 MiB: %d bytes" % size
    print("wrote %s (%dx%d, %d bytes) -- gate checks pass" % (path, W, H, size))


if __name__ == "__main__":
    main()
