#!/usr/bin/env python3
"""hackterm — a fake hacking screen for your terminal, like the ones in movies. Pure theatre: touches nothing.

Type anything  -> fluent exploit code pours out
Tab            -> ACCESS GRANTED          Shift-Tab -> INTRUSION ALERT
F1 trace       F2 matrix       F3 exfil       F4 theme       F5 auto-events
F6 show/hide key hints         F7 / F8 -> slower / faster
F9 cycle map panel (globe, network, radar, traceroute)
F10 melt a corner of the screen     F12 help card
Ctrl-P freeze the frame (for screenshots)     Ctrl-R CRT scanlines
Ctrl-F glitch into Chinese for a second (also happens on its own now and then)
Ctrl-E Soviet red alert: two seconds of sirens, red stars and Cyrillic (also on its own now and then)
Esc Esc / Ctrl-C -> quit      (--screensaver: any key quits)
"""
import argparse
import math
import os
import random
import re
import select
import signal
import sys
import termios
import time
import tty

__version__ = "0.0.7"
FPS = 30
R = random.Random()

# ───────────────────────────── colours / themes ──────────────────────────────


def rgb(r, g, b):
    return (int(r) << 16) | (int(g) << 8) | int(b)


def hexc(s):
    s = s.strip().lstrip("#")
    return int(s[:6], 16)


def mix(a, b, t):
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    ar, ag, ab = a >> 16, (a >> 8) & 255, a & 255
    br, bg, bb = b >> 16, (b >> 8) & 255, b & 255
    return rgb(ar + (br - ar) * t, ag + (bg - ag) * t, ab + (bb - ab) * t)


def meter(scr, x, y, w, frac, col, empty):
    """A thin progress line: filled in col, the rest in empty, with a half-cell end for smoothness."""
    if w <= 0:
        return
    frac = 0.0 if frac < 0 else 1.0 if frac > 1 else frac
    halves = int(w * 2 * frac)
    full = halves // 2
    scr.text(x, y, "━" * full, col)
    if halves % 2 and full < w:
        scr.put(x + full, y, "╸", col)
        scr.text(x + full + 1, y, "━" * (w - full - 1), empty)
    else:
        scr.text(x + full, y, "━" * (w - full), empty)


def mk_theme(name, pri, acc, hi, warn, alert, bg, txt):
    return {
        "name": name, "pri": pri, "acc": acc, "hi": hi, "warn": warn,
        "alert": alert, "bg": bg, "txt": txt,
        "dim": mix(bg, pri, 0.38), "faint": mix(bg, pri, 0.16),
        "border": mix(bg, pri, 0.6), "panel": mix(bg, pri, 0.035),
    }


THEMES = [
    mk_theme("PHOSPHOR", rgb(0, 255, 110), rgb(160, 255, 200), rgb(235, 255, 240),
             rgb(255, 210, 40), rgb(255, 45, 70), rgb(3, 9, 5), rgb(120, 230, 150)),
    mk_theme("AMBER", rgb(255, 176, 0), rgb(255, 220, 140), rgb(255, 245, 225),
             rgb(255, 120, 30), rgb(255, 40, 40), rgb(10, 6, 0), rgb(230, 170, 70)),
    mk_theme("CYBER", rgb(0, 225, 255), rgb(255, 60, 210), rgb(240, 250, 255),
             rgb(255, 230, 0), rgb(255, 40, 90), rgb(4, 4, 14), rgb(130, 200, 235)),
    mk_theme("RED TEAM", rgb(255, 40, 60), rgb(255, 150, 160), rgb(255, 235, 235),
             rgb(255, 200, 0), rgb(255, 255, 255), rgb(10, 2, 3), rgb(230, 110, 120)),
]
# Themes picked by name only (--theme synthwave), so --theme 0-4 keep their old meaning.
# They come after the Omarchy theme when F4 cycles.
EXTRA_THEMES = [
    mk_theme("SYNTHWAVE", rgb(255, 60, 200), rgb(0, 230, 255), rgb(255, 240, 250),
             rgb(255, 150, 40), rgb(255, 50, 80), rgb(13, 4, 22), rgb(220, 150, 235)),
    mk_theme("GHOST", rgb(215, 230, 240), rgb(110, 210, 255), rgb(255, 255, 255),
             rgb(255, 205, 90), rgb(255, 80, 90), rgb(6, 8, 11), rgb(160, 175, 190)),
]
# Ctrl-E: the screen goes to a Soviet red alert for two seconds. Two shades of it, swapped to
# flash like a siren.
SOVIET = mk_theme("SOVIET", rgb(235, 25, 30), rgb(255, 200, 40), rgb(255, 238, 205),
                  rgb(255, 170, 0), rgb(255, 210, 60), rgb(20, 0, 0), rgb(240, 130, 105))
SOVIET_FLASH = mk_theme("SOVIET", rgb(255, 45, 40), rgb(255, 215, 70), rgb(255, 245, 225),
                        rgb(255, 185, 20), rgb(255, 225, 90), rgb(70, 0, 2), rgb(255, 160, 130))

THEME_NAMES = ["phosphor", "amber", "cyber", "redteam", "omarchy", "synthwave", "ghost"]


def lum(c):
    return (0.2126 * (c >> 16) + 0.7152 * ((c >> 8) & 255) + 0.0722 * (c & 255)) / 255


def saver_theme(th):
    """The screensaver's version of a theme: a near-black background (a light or greyish
    Omarchy theme would light every pixel), readable text on it, dimmer borders and untinted
    panels."""
    bg, pri, txt, hi = th["bg"], th["pri"], th["txt"], th["hi"]
    if lum(bg) > 0.03:   # near-black, keeping the theme's tint
        bg = mix(bg, 0, 1 - 0.03 / lum(bg))
    if lum(pri) < 0.3:
        pri = mix(pri, rgb(255, 255, 255), 0.4)
    if lum(txt) < 0.45:
        txt = mix(pri, rgb(255, 255, 255), 0.35)
    if lum(hi) < 0.6:
        hi = rgb(235, 235, 235)
    s = mk_theme(th["name"], pri, th["acc"], hi, th["warn"], th["alert"], bg, txt)
    s["border"] = mix(bg, pri, 0.3)
    s["panel"] = bg
    return s


def omarchy_theme():
    p = os.path.expanduser("~/.local/state/omarchy/current/theme/colors.toml")
    try:
        kv = dict(re.findall(r'^\s*(\w+)\s*=\s*"(#[0-9a-fA-F]{6})', open(p).read(), re.M))
        return mk_theme("OMARCHY", hexc(kv["accent"]),
                        hexc(kv.get("bright_cyan", kv.get("light_foreground", kv["accent"]))),
                        hexc(kv.get("bright_foreground", "#ffffff")),
                        hexc(kv.get("yellow", "#ffd000")), hexc(kv.get("red", "#ff3040")),
                        hexc(kv.get("darker_background", kv["background"])),
                        hexc(kv.get("foreground", kv["accent"])))
    except Exception:
        return None


# ───────────────────────────────── screen ────────────────────────────────────


class Screen:
    """A canvas of w×h cells. With margins (mx, my) the canvas is smaller than the
    terminal (tw×tht) and is drawn at offset (ox, oy), so it can drift around."""

    def __init__(self):
        self.prev = None
        self.w = self.h = self.tw = self.tht = 0
        self.mx = self.my = self.ox = self.oy = 0
        self.pad = 0
        self.lang = None   # ZH or RU while the screen glitches into another language
        self.wide = False  # whether this frame holds double-width characters

    def tr(self, s):
        """s in the current glitch language: known words swapped, everything else as it is."""
        if not self.lang:
            return s
        words = ZH_WORDS if self.lang is ZH else RU_WORDS
        return words.sub(lambda m: self.lang[m.group(1)], s)

    def cells(self, s):
        """How many terminal cells s takes once translated: Chinese characters take two."""
        s = self.tr(s)
        return len(s) + len(WIDE_CH.findall(s)) if self.lang else len(s)

    def resize(self, w, h, mx=0, my=0):
        self.tw, self.tht = w, h
        self.mx, self.my = mx, my
        self.ox, self.oy = min(self.ox, mx), min(self.oy, my)
        self.w, self.h = w - mx, h - my
        self.prev = None

    def clear(self, bg):
        n = self.w * self.h
        self.wide = False
        self.ch = [" "] * n
        self.fg = [0] * n
        self.bg = [bg] * n
        self.pad = bg

    def compose(self):
        """The cells for the whole terminal: the canvas placed at (ox, oy) on a plain background."""
        if not (self.mx or self.my):
            return self.ch, self.fg, self.bg
        w, tw, ox = self.w, self.tw, self.ox
        right = tw - w - ox
        blank_c, blank_f, blank_b = [" "] * tw, [0] * tw, [self.pad] * tw
        ch, fg, bg = [], [], []
        for y in range(self.tht):
            cy = y - self.oy
            if 0 <= cy < self.h:
                a, b = cy * w, cy * w + w
                ch += [" "] * ox + self.ch[a:b] + [" "] * right
                fg += [0] * ox + self.fg[a:b] + [0] * right
                bg += [self.pad] * ox + self.bg[a:b] + [self.pad] * right
            else:
                ch += blank_c
                fg += blank_f
                bg += blank_b
        return ch, fg, bg

    def put(self, x, y, c, fg, bg=None):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = y * self.w + x
            self.ch[i] = c
            self.fg[i] = fg
            if bg is not None:
                self.bg[i] = bg

    def text(self, x, y, s, fg, bg=None, maxw=None):
        if self.lang:
            s = self.tr(s)
            if WIDE_CH.search(s):
                return self.wide_text(x, y, s, fg, bg, maxw)
        if maxw is not None:
            s = s[:max(0, maxw)]
        for k, c in enumerate(s):
            self.put(x + k, y, c, fg, bg)
        return x + len(s)

    def wide_text(self, x, y, s, fg, bg, maxw):
        """Text with double-width characters: each takes its cell and the next, which holds ""."""
        room = float("inf") if maxw is None else max(0, maxw)
        used = 0
        for c in s:
            n = 2 if WIDE_CH.match(c) else 1
            if used + n > room:
                break
            self.put(x, y, c, fg, bg)
            if n == 2:
                self.put(x + 1, y, "", fg, bg)
                self.wide = True
            x += n
            used += n
        return x

    def fix_wide(self):
        """Blank any half of a double-width character that something else drew over or tore off."""
        ch, w = self.ch, self.w
        for i, c in enumerate(ch):
            if c == "":
                if i % w == 0 or not WIDE_CH.match(ch[i - 1]):
                    ch[i] = " "
            elif c > "\u3000" and WIDE_CH.match(c) and (i % w == w - 1 or ch[i + 1] != ""):
                ch[i] = " "

    def fill(self, x, y, w, h, bg, c=" "):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.put(xx, yy, c, bg, bg)

    def box(self, x, y, w, h, col, title=None, tcol=None, bg=None, toff=0, detail=None, badge=None,
            bcol=None, chip=None):
        """A rounded box. The title sits in a small tinted chip on the top border, followed by
        an optional detail; a badge can sit at the right end of the top border."""
        if w < 2 or h < 2:
            return
        if bg is not None:
            self.fill(x + 1, y + 1, w - 2, h - 2, bg)
        for xx in range(x + 1, x + w - 1):
            self.put(xx, y, "─", col)
            self.put(xx, y + h - 1, "─", col)
        for yy in range(y + 1, y + h - 1):
            self.put(x, yy, "│", col)
            self.put(x + w - 1, yy, "│", col)
        self.put(x, y, "╭", col)
        self.put(x + w - 1, y, "╮", col)
        self.put(x, y + h - 1, "╰", col)
        self.put(x + w - 1, y + h - 1, "╯", col)
        room = w - 6
        end = x + 2
        if title and room > 0:
            t = f" {title} "[:room]
            tx = x + 2 + max(0, min(toff, room - self.cells(t)))   # titles may sit further along the border
            end = self.text(tx, y, t, tcol or col, chip, maxw=room)
            if chip is not None:   # round the chip's ends
                self.put(tx - 1, y, "▐", chip)
                self.put(end, y, "▌", chip)
                end += 1
            left = x + w - 3 - end
            if detail and left > 4:
                end = self.text(end + 1, y, f" {detail} "[:left - 1], bcol or col)
        if badge:
            badge, bc = badge if isinstance(badge, tuple) else (badge, bcol or col)
            bw = self.cells(badge)
            if end + bw + 4 < x + w - 2:
                self.text(x + w - 4 - bw, y, f" {badge} ", bc)

    def render(self):
        out = ["\x1b[?2026h"]
        w = self.tw
        ch, fg, bg = self.compose()
        prev = self.prev
        lf = lb = None
        for y in range(self.tht):
            base = y * w
            synced = False
            for x in range(w):
                i = base + x
                c, f, b = ch[i], fg[i], bg[i]
                if prev is not None and prev[0][i] == c and prev[1][i] == f and prev[2][i] == b:
                    synced = False
                    continue
                if c == "":   # the right half of a double-width character: already printed
                    synced = False
                    continue
                if not synced:
                    out.append(f"\x1b[{y + 1};{x + 1}H")
                    synced = True
                if f != lf:
                    out.append(f"\x1b[38;2;{f >> 16};{(f >> 8) & 255};{f & 255}m")
                    lf = f
                if b != lb:
                    out.append(f"\x1b[48;2;{b >> 16};{(b >> 8) & 255};{b & 255}m")
                    lb = b
                out.append(c)
        out.append("\x1b[?2026l")
        self.prev = (ch, fg, bg)
        data = "".join(out).encode("utf-8", "replace")
        fd = sys.stdout.fileno()
        while data:
            try:
                n = os.write(fd, data)
                data = data[n:]
            except BlockingIOError:
                select.select([], [fd], [], 0.05)
            except InterruptedError:
                pass


# ─────────────────────────────── big font ────────────────────────────────────

_F = """
A .###.|#...#|#####|#...#|#...#
B ####.|#...#|####.|#...#|####.
C .####|#....|#....|#....|.####
D ####.|#...#|#...#|#...#|####.
E #####|#....|####.|#....|#####
F #####|#....|####.|#....|#....
G .####|#....|#..##|#...#|.####
H #...#|#...#|#####|#...#|#...#
I #####|..#..|..#..|..#..|#####
J #####|...#.|...#.|#..#.|.##..
K #...#|#..#.|###..|#..#.|#...#
L #....|#....|#....|#....|#####
M #...#|##.##|#.#.#|#...#|#...#
N #...#|##..#|#.#.#|#..##|#...#
O .###.|#...#|#...#|#...#|.###.
P ####.|#...#|####.|#....|#....
Q .###.|#...#|#.#.#|#..#.|.##.#
R ####.|#...#|####.|#..#.|#...#
S .####|#....|.###.|....#|####.
T #####|..#..|..#..|..#..|..#..
U #...#|#...#|#...#|#...#|.###.
V #...#|#...#|#...#|.#.#.|..#..
W #...#|#...#|#.#.#|##.##|#...#
X #...#|.#.#.|..#..|.#.#.|#...#
Y #...#|.#.#.|..#..|..#..|..#..
Z #####|...#.|..#..|.#...|#####
0 .###.|#..##|#.#.#|##..#|.###.
1 ..#..|.##..|..#..|..#..|.###.
2 .###.|#...#|..##.|.#...|#####
3 ####.|....#|.###.|....#|####.
4 #...#|#...#|#####|....#|....#
5 #####|#....|####.|....#|####.
6 .###.|#....|####.|#...#|.###.
7 #####|....#|...#.|..#..|..#..
8 .###.|#...#|.###.|#...#|.###.
9 .###.|#...#|.####|....#|.###.
! #|#|#|.|#
. .|.|.|.|#
: .|#|.|#|.
- .....|.....|#####|.....|.....
/ ....#|...#.|..#..|.#...|#....
"""
FONT = {}
for _ln in _F.strip().splitlines():
    FONT[_ln[0]] = _ln[2:].split("|")
FONT[" "] = ["..."] * 5
for _cy, _la in zip("АВЕКМНОРСТХ", "ABEKMHOPCTX"):   # Cyrillic letters that look Latin
    FONT[_cy] = FONT[_la]
FONT["Г"] = "#####|#....|#....|#....|#....".split("|")
FONT["Я"] = ".####|#...#|.####|.#..#|#...#".split("|")


def big_width(s):
    return sum(len(FONT.get(c, FONT[" "])[0]) + 1 for c in s.upper()) - 1


def draw_big(scr, x, y, s, col, shadow=None, glitch=0.0, top=None):
    """Big letters with an optional drop shadow; with top, the letters fade from top to col."""
    rows = [mix(top, col, ry / 4) if top is not None else col for ry in range(5)]
    cx = x
    for c in s.upper():
        g = FONT.get(c, FONT[" "])
        for ry, row in enumerate(g):
            off = R.randint(-2, 2) if glitch and R.random() < glitch else 0
            for rx, p in enumerate(row):
                if p == "#":
                    if shadow is not None:
                        scr.put(cx + rx + 1 + off, y + ry + 1, "▒", shadow)
        cx += len(g[0]) + 1
    cx = x
    for c in s.upper():
        g = FONT.get(c, FONT[" "])
        for ry, row in enumerate(g):
            off = R.randint(-2, 2) if glitch and R.random() < glitch else 0
            for rx, p in enumerate(row):
                if p == "#":
                    scr.put(cx + rx + off, y + ry, "█", rows[ry])
        cx += len(g[0]) + 1


# ───────────────────────────── matrix rain ───────────────────────────────────

GLYPHS = [chr(c) for c in range(0xFF66, 0xFF9E)] + list("0123456789Z:.=*+-<>¦|")


class Rain:
    def __init__(self):
        self.w = self.h = 0
        self.drops, self.grid = [], []

    def _drop(self, h, start=False):
        return [R.uniform(-h, 0) if not start else R.uniform(-h * 1.5, h),
                R.uniform(8, 30), R.randint(4, max(5, h // 2 + 4))]

    def setup(self, w, h):
        if (w, h) == (self.w, self.h):
            return
        self.w, self.h = w, h
        self.grid = [[R.choice(GLYPHS) for _ in range(w)] for _ in range(h)]
        self.drops = [self._drop(h, True) for _ in range(w)]

    def update(self, dt):
        if not self.drops:
            return
        for d in self.drops:
            d[0] += d[1] * dt
            if d[0] - d[2] > self.h:
                d[:] = self._drop(self.h)
        for _ in range(max(1, self.w * self.h // 40)):
            self.grid[R.randrange(self.h)][R.randrange(self.w)] = R.choice(GLYPHS)

    def draw(self, scr, x0, y0, th, strength=1.0, mask=None):
        head, pri, bg = th["hi"], th["pri"], th["bg"]
        for x, d in enumerate(self.drops):
            hy = int(d[0])
            ln = d[2]
            for k in range(ln):
                y = hy - k
                if 0 <= y < self.h:
                    if mask and mask(x, y):
                        continue
                    if k == 0:
                        c = mix(bg, head, strength)
                    else:
                        c = mix(bg, pri, strength * (1 - k / ln) ** 1.3)
                    scr.put(x0 + x, y0 + y, self.grid[y][x], c)


# ───────────────────────────── code corpus ───────────────────────────────────
# Lines starting with "|" are program output: they appear instantly.

CORPUS = r"""
/* gibson_breach.c :: ring-0 payload stager */
#include <stdint.h>
#include <sys/mman.h>
#include "quantum_entropy.h"
#define PAYLOAD_SZ   0x1337
#define XOR_SEED     0xDEADBEEF

static uint8_t stage1[] = {
    0x48, 0x31, 0xc0, 0x50, 0x48, 0xbb, 0x2f, 0x62,
    0x69, 0x6e, 0x2f, 0x2f, 0x73, 0x68, 0x53, 0x48,
    0x89, 0xe7, 0x50, 0x57, 0x48, 0x89, 0xe6, 0xb0,
};

static inline uint32_t rotl32(uint32_t v, int r) {
    return (v << r) | (v >> (32 - r));
}

int bypass_firewall(struct node *n, uint32_t key) {
    for (int layer = 0; layer < n->layers; layer++) {
        n->mask[layer] ^= rotl32(key, layer * 7) & XOR_SEED;
        if (!handshake(n, layer, SYN | ACK | URG))
            return -EACCES;
        spoof_ttl(n, 64 + (layer << 2));
    }
    return inject(n, stage1, sizeof(stage1));
}

$ ./scan --stealth --ports 1-65535 10.13.37.42
| [*] SYN stealth scan initiated (decoy x12)
| PORT      STATE     SERVICE     VERSION
| 22/tcp    open      ssh         OpenSSH 7.2p2
| 80/tcp    open      http        nginx 1.10.3
| 443/tcp   filtered  https
| 3306/tcp  open      mysql       5.5.62-log
| 31337/tcp open      elite       ???
| [+] 4 vectors identified in 3.14s

mov     rax, 0x3b
xor     rsi, rsi
xor     rdx, rdx
lea     rdi, [rel shell_path]
push    rdi
syscall
jmp     short decrypt_loop

def crack(target, wordlist):
    for word in mutate(wordlist, leet=True, years=range(1970, 2027)):
        h = sha512_crypt(word, salt=target.salt)
        if constant_time_eq(h, target.hash):
            return word
    return None

async def exfiltrate(session, path):
    async with session.tunnel(hops=7, cipher="chacha20") as t:
        for chunk in stream(path, size=0x10000):
            await t.send(compress(chunk))

$ export PROXYCHAIN="tor://9050,socks5://192.0.2.7,ssh://kiev-relay"
$ ./tunnel --chain $PROXYCHAIN --obfs4 --jitter 40ms
| [+] hop 1 ........ 192.0.2.7         [OK]  41ms
| [+] hop 2 ........ 198.51.100.18     [OK]  88ms
| [+] hop 3 ........ 203.0.113.5       [OK] 120ms
| [*] circuit established :: entropy 7.998 bits/byte

struct packet *forge(uint32_t src, uint32_t dst) {
    struct packet *p = calloc(1, sizeof *p);
    p->ip.saddr  = htonl(src);
    p->ip.daddr  = htonl(dst);
    p->ip.ttl    = 0xFF;
    p->tcp.flags = TH_SYN | TH_PUSH;
    p->tcp.check = csum((uint16_t *)p, sizeof *p >> 1);
    return p;
}

$ sudo ./inject --pid 1 --lib libghost.so
| [*] attaching to pid 1 (init)
| [*] mapping 0x7ffd3a2c0000 rwx
| [+] hook installed: sys_getdents64 -> ghost_getdents
| [+] process hidden. we are invisible.

for (uint64_t k = 0; k < (1ULL << 40); k += STRIDE) {
    __m256i v = _mm256_xor_si256(block, _mm256_set1_epi64x(k));
    if (_mm256_movemask_epi8(_mm256_cmpeq_epi8(v, magic)) == -1)
        goto found;
}

$ ./dump --db customers --table auth --where "role='root'"
| id   user        hash                                  last_login
| 0    root        $6$x9Fq$Kp3...v1Q0                    2026-11-25
| 1    sysop       $6$aZ7e$Lm2...9cQr                    2026-11-24
| [+] 2 rows. piping to cracker...

while ! nc -z 10.13.37.42 31337; do
    knock 7000 8000 9000 && sleep 0.3
done

$ ./rootkit --persist --mode kernel
| [*] compiling module against 6.6.6-hx ... done
| [+] insmod ghost.ko
| [+] persistence: initramfs, systemd-generator, bios-shadow
| [!] watchdog disabled
"""

KW = (r"int|void|char|return|for|while|if|else|static|struct|const|inline|goto|"
      r"uint8_t|uint16_t|uint32_t|uint64_t|def|import|from|class|async|await|with|as|"
      r"None|True|in|do|done|then|fi|sudo|export|mov|xor|lea|push|pop|syscall|jmp|short|"
      r"rax|rdi|rsi|rdx|calloc|sizeof")
TOK = re.compile(
    r"(?P<pre>#(?:include|define)\b)|(?P<com>/\*.*|//.*|(?<!\S)#(?!include|define).*)"
    r"|(?P<str>\"[^\"]*\"?|'[^']*'?)|(?P<num>\b0x[0-9a-fA-F]+\b|\b\d+(?:\.\d+)?\b)"
    r"|(?P<kw>\b(?:" + KW + r")\b)|(?P<prompt>^\$ )|(?P<op>[{}()\[\];=<>+\-*/&|^!~%,:.$])")


class Typer:
    def __init__(self):
        self.src = CORPUS.strip("\n") + "\n\n"
        self.pos = 0
        self.lines = []
        self.cur = ""
        self.cache = {}

    def advance(self, n):
        for _ in range(n):
            if self.pos >= len(self.src):
                self.pos = 0
            if self.cur == "" and self.src.startswith("| ", self.pos):
                end = self.src.index("\n", self.pos)
                self.lines.append("\x01" + self.src[self.pos + 2:end])
                self.pos = end + 1
                continue
            c = self.src[self.pos]
            self.pos += 1
            if c == "\n":
                self.lines.append(self.cur)
                self.cur = ""
            else:
                self.cur += c
        del self.lines[:-300]

    def spans(self, line, th):
        key = (line, th["name"])
        if key in self.cache:
            return self.cache[key]
        if line.startswith("\x01"):
            t = line[1:]
            col = th["acc"] if "[+]" in t else th["warn"] if "[!]" in t else th["txt"]
            res = [(t, mix(th["bg"], col, 0.85))]
        else:
            res, i = [], 0
            cols = {"pre": th["acc"], "com": th["dim"], "str": th["warn"], "num": th["acc"],
                    "kw": th["pri"], "prompt": th["hi"], "op": mix(th["txt"], th["hi"], 0.4)}
            for m in TOK.finditer(line):
                if m.start() > i:
                    res.append((line[i:m.start()], th["txt"]))
                res.append((m.group(), cols[m.lastgroup]))
                i = m.end()
            if i < len(line):
                res.append((line[i:], th["txt"]))
        if len(self.cache) > 2000:
            self.cache.clear()
        self.cache[key] = res
        return res

    def draw(self, scr, x, y, w, h, th, t):
        if h <= 0 or w <= 6:
            return
        vis = self.lines[-(h - 1):] if h > 1 else []
        start_no = len(self.lines) - len(vis) + 1
        rows = vis + [self.cur]
        gut = 4
        for r, line in enumerate(rows):
            yy = y + r
            scr.text(x, yy, f"{(start_no + r) % 10000:>3} ", th["faint"])
            cx = x + gut
            for s, col in self.spans(line, th):
                room = x + w - cx
                if room <= 0:
                    break
                cx = scr.text(cx, yy, s, col, maxw=room)
            if r == len(rows) - 1 and int(t * 2.5) % 2 == 0 and cx < x + w:
                scr.put(cx, yy, "█", th["pri"])


# ───────────────────────────────── globe ─────────────────────────────────────

CITIES = [("SFO", 37.7, -122.4), ("NYC", 40.7, -74.0), ("LON", 51.5, -0.1), ("MOW", 55.7, 37.6),
          ("TYO", 35.7, 139.7), ("SYD", -33.9, 151.2), ("GRU", -23.5, -46.6), ("CPT", -33.9, 18.4),
          ("SIN", 1.3, 103.8), ("REK", 64.1, -21.9), ("DXB", 25.2, 55.3), ("ZRH", 47.4, 8.5)]
SHADE = " .:-=+*#%@"


def land(lon, lat):
    v = (math.sin(lon * 2 + 0.6) * math.cos(lat * 3 - 0.3)
         + 0.6 * math.sin(lon * 5 + lat * 2 + 1.7)
         + 0.35 * math.cos(lon * 9 - lat * 7 + 0.4)
         + 0.2 * math.sin(lon * 17 + lat * 13))
    return v - 0.75 * abs(lat) ** 3


def sph(lat, lon):
    la, lo = math.radians(lat), math.radians(lon)
    return (math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo))


class Globe:
    TILT = 0.38
    NAME = "GLOBAL NODE MAP"

    def title(self, t):
        return f"{self.NAME} :: {CITIES[int(t / 4) % len(CITIES)][0]}"

    def __init__(self):
        self.a = 0.0
        self.arcs = []
        self.rain = Rain()

    def update(self, dt, activity=0.0):
        self.a += dt * 0.35
        self.rain.update(dt)
        self.arcs = [a for a in self.arcs if a[2] < 3.2]
        for a in self.arcs:
            a[2] += dt
        while len(self.arcs) < 4:
            i, j = R.sample(range(len(CITIES)), 2)
            self.arcs.append([i, j, R.uniform(-0.8, 0)])

    def fwd(self, p):
        x, y, z = p
        ca, sa = math.cos(self.a), math.sin(self.a)
        x, z = x * ca + z * sa, -x * sa + z * ca
        ct, st = math.cos(self.TILT), math.sin(self.TILT)
        y, z = y * ct - z * st, y * st + z * ct
        return x, y, z

    def draw(self, scr, x0, y0, w, h, th, t):
        self.rain.setup(w, h)
        cx, cy = x0 + w / 2 - 0.5, y0 + h / 2 - 0.5
        ry = h / 2 - 0.6
        rx = ry * 2.1
        if rx > w / 2 - 6:
            rx = w / 2 - 6
            ry = rx / 2.1
        if ry < 2:
            return
        self.rain.draw(scr, x0, y0, th, 0.22,
                       mask=lambda xx, yy: ((x0 + xx - cx) / rx) ** 2 + ((y0 + yy - cy) / ry) ** 2 < 1.15)
        ca, sa = math.cos(-self.a), math.sin(-self.a)
        ct, st = math.cos(-self.TILT), math.sin(-self.TILT)
        bg, pri, dim = th["bg"], th["pri"], th["dim"]
        for yy in range(y0, y0 + h):
            ny = (yy - cy) / ry
            for xx in range(x0, x0 + w):
                nx = (xx - cx) / rx
                d = nx * nx + ny * ny
                if d > 1:
                    if d < 1.12:
                        scr.put(xx, yy, "·", th["faint"])
                    continue
                vz = math.sqrt(1 - d)
                vx, vy = nx, -ny
                # inverse: un-tilt then un-rotate
                py, pz = vy * ct - vz * st, vy * st + vz * ct
                px, pz = vx * ca + pz * sa, -vx * sa + pz * ca
                lat = math.asin(max(-1, min(1, py)))
                lon = math.atan2(px, pz)
                light = max(0.0, -0.45 * vx + 0.35 * vy + 0.82 * vz)
                if land(lon, lat) > 0.25:
                    k = min(len(SHADE) - 1, 1 + int(light * (len(SHADE) - 1)))
                    scr.put(xx, yy, SHADE[k], mix(dim, pri, light))
                else:
                    gl = (abs(math.degrees(lat)) % 30 < 2.2) or (abs(math.degrees(lon)) % 30 < 2.0)
                    if gl:
                        scr.put(xx, yy, "·", mix(bg, dim, 0.4 + light * 0.6))

        def put(px, py, c, col):
            if x0 <= px < x0 + w and y0 <= py < y0 + h:
                scr.put(px, py, c, col)

        def proj(p):
            vx, vy, vz = self.fwd(p)
            return int(round(cx + vx * rx)), int(round(cy - vy * ry)), vz

        for i, j, age in self.arcs:
            if age < 0:
                continue
            a, b = sph(*CITIES[i][1:]), sph(*CITIES[j][1:])
            dot = max(-1, min(1, sum(p * q for p, q in zip(a, b))))
            om = math.acos(dot)
            if om < 1e-3:
                continue
            prog = min(1.0, age / 1.4)
            fade = 1.0 if age < 2.2 else max(0.0, 1 - (age - 2.2))
            n = 40
            for s in range(int(n * prog) + 1):
                u = s / n
                f1, f2 = math.sin((1 - u) * om) / math.sin(om), math.sin(u * om) / math.sin(om)
                lift = 1 + 0.25 * math.sin(math.pi * u) * om / 2
                p = tuple((f1 * p1 + f2 * p2) * lift for p1, p2 in zip(a, b))
                sx, sy, vz = proj(p)
                if vz < -0.05:
                    continue
                head = s == int(n * prog)
                col = mix(bg, th["hi"] if head else th["acc"], fade * (1 if head else 0.75))
                put(sx, sy, "◆" if head and prog < 1 else "•", col)
        for k, (name, la, lo) in enumerate(CITIES):
            sx, sy, vz = proj(sph(la, lo))
            if vz <= 0.05:
                continue
            pulse = 0.5 + 0.5 * math.sin(t * 5 + k)
            put(sx, sy, "●", mix(th["warn"], th["hi"], pulse))
            for k2, c2 in enumerate(name):
                put(sx + 2 + k2, sy, c2, mix(bg, th["warn"], 0.5 + 0.5 * vz))


def line_pts(x0, y0, x1, y1):
    pts, dx, dy = [], abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while True:
        pts.append((x0, y0))
        if x0 == x1 and y0 == y1:
            return pts
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


# ───────────────────────────── network topology ──────────────────────────────

# box-drawing glyph for each set of connections: N=1 E=2 S=4 W=8
BOX = {1: "│", 4: "│", 5: "│", 2: "─", 8: "─", 10: "─", 6: "┌", 12: "┐", 3: "└", 9: "┘",
       7: "├", 13: "┤", 14: "┬", 11: "┴", 15: "┼"}

GATEWAYS = ["gw-edge", "fw01", "vpn02", "border-rtr"]
HOSTS = ["dmz-web01", "mail-relay", "jump01", "ci-runner", "dev-wiki", "print-srv", "vpn-cons",
         "ldap02", "k8s-ctl", "backup-nas", "hr-portal", "git-int", "siem01", "build07"]
CROWNS = ["dc01.corp", "VAULT", "db-cluster", "swift-gw", "mainframe"]


class Topology:
    NAME = "NETWORK MAP"

    def __init__(self):
        self.new()

    def new(self):
        names = R.sample(HOSTS, 5)
        spec = [["you"], [R.choice(GATEWAYS)], names[:3], names[3:], [R.choice(CROWNS)]]
        self.nodes, layers = [], []
        for L, lay in enumerate(spec):
            ids = []
            for k, nm in enumerate(lay):
                fy = (k + 1) / (len(lay) + 1) + (R.uniform(-0.07, 0.07) if len(lay) > 1 else 0)
                self.nodes.append({"name": nm, "L": L, "fy": fy, "st": 2 if L == 0 else 0})
                ids.append(len(self.nodes) - 1)
            layers.append(ids)
        self.edges = set()
        for L in range(len(layers) - 1):
            for a in layers[L]:
                for b in R.sample(layers[L + 1], min(len(layers[L + 1]), R.randint(1, 2))):
                    self.edges.add((a, b))
            for b in layers[L + 1]:
                if not any(e[1] == b for e in self.edges):
                    self.edges.add((R.choice(layers[L]), b))
        self.edges = sorted(self.edges)
        self.path = [0]
        while self.nodes[self.path[-1]]["L"] < len(layers) - 1:
            self.path.append(R.choice([b for a, b in self.edges if a == self.path[-1]]))
        self.hop, self.phase, self.p, self.hold = 0, "move", 0.0, None
        self.packets = []

    def update(self, dt, activity=0.0):
        for pk in self.packets:
            pk[1] += dt * pk[2]
        self.packets = [pk for pk in self.packets if pk[1] < 1]
        while len(self.packets) < 4:
            self.packets.append([R.randrange(len(self.edges)), R.uniform(-1.5, 0), R.uniform(0.5, 1.1)])
        if self.hold is not None:
            self.hold -= dt
            if self.hold < 0:
                self.new()
            return
        rate = dt * (0.7 + activity)
        nxt = self.nodes[self.path[self.hop + 1]]
        if self.phase == "move":
            self.p += rate / 1.1
            if self.p >= 1:
                self.phase, self.p, nxt["st"] = "scan", 0.0, 1
        else:
            self.p += rate / 1.8
            if self.p >= 1:
                nxt["st"] = 2
                self.hop += 1
                self.phase, self.p = "move", 0.0
                if self.hop == len(self.path) - 1:
                    self.hold = 4.0

    def title(self, t):
        if self.hold is not None:
            return f"{self.NAME} :: TARGET OWNED"
        nm = self.nodes[self.path[self.hop + 1]]["name"]
        return f"{self.NAME} :: {'pivot →' if self.phase == 'move' else 'exploiting'} {nm}"

    def draw(self, scr, x0, y0, w, h, th, t):
        if w < 20 or h < 5:
            return
        ncol = 5
        span = (w - 4) / (ncol - 1)
        pos = [(x0 + 1 + round(n["L"] * span), y0 + round(n["fy"] * (h - 1))) for n in self.nodes]
        bg, faint = th["bg"], mix(th["bg"], th["dim"], 0.7)
        onpath = {(self.path[i], self.path[i + 1]) for i in range(len(self.path) - 1)}
        routes = {}
        for a, b in self.edges:
            (ax, ay), (bx, by) = pos[a], pos[b]
            mx = (ax + bx) // 2
            st = 1 if by >= ay else -1
            routes[(a, b)] = ([(x, ay) for x in range(ax, mx)] + [(mx, y) for y in range(ay, by, st)]
                              + [(x, by) for x in range(mx, bx + 1)])
        nodecells = set(pos)

        def paint(cells_by_edge, col):
            bits = {}
            for cells in cells_by_edge:
                for (x1, y1), (x2, y2) in zip(cells, cells[1:]):
                    d1 = 2 if x2 > x1 else 8 if x2 < x1 else 4 if y2 > y1 else 1
                    d2 = {2: 8, 8: 2, 4: 1, 1: 4}[d1]
                    bits[(x1, y1)] = bits.get((x1, y1), 0) | d1
                    bits[(x2, y2)] = bits.get((x2, y2), 0) | d2
            for (x, y), b in bits.items():
                if (x, y) not in nodecells:
                    scr.put(x, y, BOX.get(b, "·"), col)

        owned = [routes[e] for e in onpath if self.nodes[e[1]]["st"] == 2]
        paint([c for e, c in routes.items() if not (e in onpath and self.nodes[e[1]]["st"] == 2)], faint)
        paint(owned, th["pri"])
        if self.hold is None and self.phase == "move":
            cells = routes[(self.path[self.hop], self.path[self.hop + 1])]
            n = max(1, int(self.p * len(cells)))
            paint([cells[:n + 1]], th["acc"])
            if n < len(cells) and cells[n] not in nodecells:
                scr.put(cells[n][0], cells[n][1], "◆", th["hi"])
        for ei, prog, _ in self.packets:
            pts = routes.get(self.edges[ei % len(self.edges)])
            if pts and 0 <= prog < 1:
                x, y = pts[int(prog * len(pts))]
                if (x, y) not in nodecells:
                    scr.put(x, y, "•", mix(bg, th["acc"], 0.8))
        labels = h >= 7
        for i, n in enumerate(self.nodes):
            x, y = pos[i]
            last = n["L"] == ncol - 1
            if i == 0:
                c, col = "■", th["hi"]
            elif n["st"] == 2:
                c, col = ("◆" if last else "●"), (th["hi"] if last else th["pri"])
            elif n["st"] == 1:
                c, col = "◎", th["warn"] if int(t * 6) % 2 else th["hi"]
            else:
                c, col = ("◆" if last else "○"), (th["alert"] if last else th["dim"])
            scr.put(x, y, c, col)
            if labels:
                nm = n["name"][:max(3, int(span) - 1)]
                lx = max(x0, min(x0 + w - len(nm), x - len(nm) // 2))
                lcol = th["txt"] if n["st"] else th["dim"]
                if n["st"] == 1:
                    lcol = th["warn"]
                scr.text(lx, y + 1, nm, lcol)


# ───────────────────────────────── radar ─────────────────────────────────────


class Radar:
    NAME = "RADAR"

    def __init__(self):
        self.a = 0.0
        self.clock = 0.0
        self.targets = [self._tgt() for _ in range(7)]

    def _tgt(self):
        return {"ang": R.uniform(0, math.tau), "r": R.uniform(0.18, 0.92), "lit": -99.0,
                "id": f"{R.choice(['TGT', 'HST', 'NODE', 'SRV'])}-{R.randint(1, 99):02d}",
                "hostile": R.random() < 0.25, "drift": R.uniform(-0.04, 0.04)}

    def update(self, dt, activity=0.0):
        self.clock += dt
        step = dt * 1.4 * (1 + activity * 0.5)
        self.a = (self.a + step) % math.tau
        for tg in self.targets:
            tg["ang"] = (tg["ang"] + tg["drift"] * dt) % math.tau
            if (self.a - tg["ang"]) % math.tau <= step + 1e-9:
                tg["lit"] = self.clock
        if R.random() < dt * 0.06:
            # only respawn a contact that's dark, so blips never pop in mid-glow
            dark = [i for i, tg in enumerate(self.targets) if self.clock - tg["lit"] > 3]
            if dark:
                self.targets[R.choice(dark)] = self._tgt()

    def title(self, t):
        n = sum(1 for tg in self.targets if self.clock - tg["lit"] < 4.5)
        hos = sum(1 for tg in self.targets if tg["hostile"] and self.clock - tg["lit"] < 4.5)
        s = f"{self.NAME} :: SWEEP {int(math.degrees(self.a)) % 360:03d}°  CONTACTS {n}"
        return s + (f"  HOSTILE {hos}" if hos else "")

    def draw(self, scr, x0, y0, w, h, th, t):
        cx, cy = x0 + w / 2 - 0.5, y0 + h / 2 - 0.5
        ry = h / 2 - 0.4
        rx = ry * 2.1
        if rx > w / 2 - 1:
            rx = w / 2 - 1
            ry = rx / 2.1
        if ry < 2:
            return
        bg, pri = th["bg"], th["pri"]
        ringc, faint = mix(bg, th["dim"], 0.6), mix(bg, th["dim"], 0.45)
        icx, icy = int(round(cx)), int(round(cy))
        for yy in range(y0, y0 + h):
            ny = (yy - cy) / ry
            for xx in range(x0, x0 + w):
                nx = (xx - cx) / rx
                r = math.sqrt(nx * nx + ny * ny)
                if r > 1:
                    if r < 1.07:
                        scr.put(xx, yy, "·", th["border"])
                    continue
                d = (self.a - math.atan2(-ny, nx)) % math.tau
                if d < 0.07 + 0.5 / max(1, r * rx):
                    scr.put(xx, yy, "█" if r > 0.05 else "+", mix(pri, th["hi"], 0.5))
                elif d < 1.0:
                    k = 1 - d
                    scr.put(xx, yy, "▒" if k > 0.6 else "░", mix(bg, pri, k * 0.65))
                elif any(abs(r - q) < 0.45 / ry for q in (0.33, 0.66)) or r > 0.97:
                    scr.put(xx, yy, "·", ringc)
                elif xx == icx and yy == icy:
                    scr.put(xx, yy, "+", faint)
        for tg in self.targets:
            age = self.clock - tg["lit"]
            b = max(0.0, 1 - age / 3.8)
            if b <= 0:
                continue
            px = int(round(cx + math.cos(tg["ang"]) * tg["r"] * rx))
            py = int(round(cy - math.sin(tg["ang"]) * tg["r"] * ry))
            col = th["alert"] if tg["hostile"] else th["acc"]
            scr.put(px, py, "◉" if tg["hostile"] else "●", mix(bg, col, 0.25 + 0.75 * b))
            if b > 0.35 and px + 2 + len(tg["id"]) < x0 + w:
                scr.text(px + 2, py, tg["id"], mix(bg, th["txt"], b))


# ─────────────────────────────── traceroute map ──────────────────────────────


class TraceMap:
    NAME = "TRACEROUTE"
    LAT_TOP, LAT_SPAN = 75.0, 130.0

    def __init__(self):
        self.grid_key = None
        self.new()

    def new(self):
        self.route = R.sample(range(len(CITIES)), R.randint(4, 6))
        self.lat = [R.randint(4, 20)]
        self.hop, self.p, self.hold = 0, 0.0, None

    def update(self, dt, activity=0.0):
        if self.hold is not None:
            self.hold -= dt
            if self.hold < 0:
                self.new()
            return
        self.p += dt * (0.7 + activity) / 1.3
        if self.p >= 1:
            self.p = 0.0
            self.hop += 1
            self.lat.append(self.lat[-1] + R.randint(18, 95))
            if self.hop >= len(self.route) - 1:
                self.hold = 4.0

    def title(self, t):
        a, b = CITIES[self.route[0]][0], CITIES[self.route[-1]][0]
        return f"{self.NAME} :: {a} → {b}" + ("  ROUTE LOCKED" if self.hold is not None else "")

    def _grid(self, w, h):
        if self.grid_key != (w, h):
            self.grid_key = (w, h)
            self.grid = []
            for yy in range(h):
                lat = math.radians(self.LAT_TOP - (yy + 0.5) / h * self.LAT_SPAN)
                row = []
                for xx in range(w):
                    v = land(((xx + 0.5) / w * 2 - 1) * math.pi, lat)
                    row.append(None if v <= 0.25 else ":" if v < 0.7 else "+" if v < 1.2 else "#")
                self.grid.append(row)
        return self.grid

    def draw(self, scr, x0, y0, w, h, th, t):
        log = h >= 8
        mh = h - 1 if log else h
        if w < 16 or mh < 4:
            return
        bg = th["bg"]
        landc = mix(bg, th["dim"], 0.75)
        for yy, row in enumerate(self._grid(w, mh)):
            for xx, c in enumerate(row):
                if c:
                    scr.put(x0 + xx, y0 + yy, c, landc)

        def pos(ci):
            _, la, lo = CITIES[ci]
            x = x0 + int((lo + 180) / 360 * (w - 1))
            y = y0 + int(max(0, min(mh - 1, (self.LAT_TOP - la) / self.LAT_SPAN * (mh - 1))))
            return x, y

        for i in range(min(self.hop + 1, len(self.route) - 1)):
            (ax, ay), (bx, by) = pos(self.route[i]), pos(self.route[i + 1])
            pts = line_pts(ax, ay, bx, by)[1:-1]
            if i == self.hop:
                n = int(self.p * len(pts))
                for x, y in pts[:n]:
                    scr.put(x, y, "·", th["acc"])
                if n < len(pts):
                    scr.put(pts[n][0], pts[n][1], "◆", th["hi"])
            else:
                for x, y in pts:
                    scr.put(x, y, "•", th["pri"])
        on = {ci: k for k, ci in enumerate(self.route)}
        for ci, (name, _, _) in enumerate(CITIES):
            x, y = pos(ci)
            if ci in on and on[ci] <= self.hop:
                pulse = 0.5 + 0.5 * math.sin(t * 5 + ci)
                scr.put(x, y, "●", mix(th["warn"], th["hi"], pulse))
                scr.text(x + 1, y, name, th["warn"], maxw=x0 + w - x - 1)
            elif ci in on:
                scr.put(x, y, "○", th["dim"])
            else:
                scr.put(x, y, "·", th["dim"])
        if log:
            parts = [f"{CITIES[self.route[k]][0]} {self.lat[k]}ms" for k in range(min(self.hop + 1, len(self.lat)))]
            if self.hold is None:
                parts.append("…")
            s = " › ".join(parts)
            scr.text(x0, y0 + h - 1, s[-w:], th["txt"])


# ─────────────────────────────── hex dump ────────────────────────────────────

LEAKS = [b"root:x:0:0:root:/root:/bin/bash", b"-----BEGIN RSA PRIVATE KEY-----",
         b"PASSWORD=hunter2", b"AWS_SECRET=wJalrXUtnFEMI/K7MDENG", b"admin@gibson.corp",
         b"GET /admin/backdoor HTTP/1.1", b"ssh-ed25519 AAAAC3NzaC1lZDI1NTE5",
         b"BTC:1A1zP1eP5QGefi2DMPTfTL5SLmv7Div"]


class HexDump:
    def __init__(self):
        self.addr = 0x7FFD3A2C0000
        self.rows = []
        self.acc = 0.0
        self.pending = b""

    def _row(self, n):
        if not self.pending and R.random() < 0.06:
            self.pending = R.choice(LEAKS)
        if self.pending:
            data, self.pending = self.pending[:n], self.pending[n:]
            data = bytes(data) + bytes(R.randrange(256) for _ in range(n - len(data)))
            leak = True
        else:
            data = bytes(R.randrange(256) if R.random() < 0.8 else 0 for _ in range(n))
            leak = False
        hot = {R.randrange(n) for _ in range(R.randint(0, 3))}
        row = (self.addr, data, hot, leak)
        self.addr += n
        return row

    def update(self, dt, speed=1.0):
        self.acc += dt * 14 * speed
        self.n = getattr(self, "n", 16)
        while self.acc >= 1:
            self.acc -= 1
            self.rows.append(self._row(self.n))
        del self.rows[:-200]

    def draw(self, scr, x, y, w, h, th, t):
        n = 16 if w >= 76 else 8 if w >= 42 else 4
        self.n = n
        rows = self.rows[-h:]
        for r, (addr, data, hot, leak) in enumerate(rows):
            yy = y + h - len(rows) + r
            age = (len(rows) - 1 - r) / max(1, h)
            base = mix(th["txt"], th["dim"], age)
            cx = scr.text(x, yy, f"{addr & 0xFFFFFFFFFFFF:012x}  ", th["faint"])
            for k, b in enumerate(data[:n]):
                col = th["hi"] if k in hot and age < 0.15 else (th["acc"] if leak else base)
                cx = scr.text(cx, yy, f"{b:02x}", col)
                cx += 2 if k % 8 == 7 else 1
            cx += 1
            asc = "".join(chr(b) if 32 <= b < 127 else "·" for b in data[:n])
            scr.text(cx, yy, asc, th["warn"] if leak else mix(th["bg"], base, 0.7), maxw=x + w - cx)


# ─────────────────────────────── cracker ─────────────────────────────────────

CHARSET = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%&*?"
TARGETS = ["root@10.13.37.42", "sysop@gibson.corp", "admin@mainframe-07", "svc_backup@vault",
           "jdoe@ellingson-min", "oracle@db-cluster", "ceo@megacorp.biz"]
SECRETS = ["Tr0ub4dor&3x", "god$mode1337", "Sw0rdf1sh!!", "c0rrectH0rse", "Z3r0C00l#95",
           "acidBurn#99", "P@ssw0rd2026", "1nt3rn3tKing", "Mainfr4me!7", "kernelPanic$"]


class Cracker:
    def __init__(self, host=None):
        self.host = host       # a function giving the mission's target host, if there is one
        self.new()

    def new(self):
        self.target = R.choice(TARGETS)
        if self.host:
            self.target = self.target.split("@")[0] + "@" + self.host()
        self.secret = R.choice(SECRETS)
        self.locked = 0
        self.prog = 0.0
        self.attempts = R.randint(10 ** 8, 10 ** 9)
        self.salt = "".join(R.choice(CHARSET[:62]) for _ in range(8))
        self.done_t = None
        self.just_done = False

    def boost(self, amt):
        self.prog += amt

    def update(self, dt, t):
        self.just_done = False
        self.attempts += int(R.uniform(2.5e8, 3.1e8) * dt)
        if self.done_t is None:
            self.prog += dt * R.uniform(0.45, 0.9)
            while self.prog >= 1 and self.locked < len(self.secret):
                self.prog -= 1
                self.locked += 1
            if self.locked >= len(self.secret):
                self.done_t = t
                self.just_done = True
        elif t - self.done_t > 3.0:
            self.new()

    def draw(self, scr, x, y, w, h, th, t):
        bg = th["bg"]
        if h < 1:
            return
        scr.text(x, y, "TARGET ", th["dim"])
        cx = scr.text(x + 7, y, self.target, th["hi"])
        scr.text(cx + 2, y, f"sha512crypt $6${self.salt}$" + "".join(
            R.choice("abcdef0123456789") for _ in range(10)) + "…", th["faint"], maxw=x + w - cx - 2)
        if h < 2:
            return
        sx = x
        cy = y + 1 + (h > 4)
        found = self.done_t is not None
        for i, c in enumerate(self.secret):
            if i < self.locked:
                col = th["hi"] if found and int(t * 6) % 2 else th["pri"]
                ch = c
                cbg = mix(bg, th["pri"], 0.18 if not found else 0.35)
            else:
                ch = R.choice(CHARSET)
                col = mix(th["warn"], th["alert"], R.random() * 0.6)
                cbg = mix(bg, th["warn"], 0.06)
            scr.text(sx, cy, f" {ch} ", col, cbg)
            sx += 4
        if found:
            msg = "◄ PASSWORD FOUND"
            if int(t * 4) % 2 == 0:
                scr.text(sx + 1, cy, msg, th["hi"], maxw=x + w - sx - 1)
        ry = cy + 1 + (h > 5)
        if ry < y + h:
            rate = 8.1 + math.sin(t * 1.3) * 0.4 + R.random() * 0.1
            s = f"ATTEMPTS {self.attempts:,}   RATE {rate:.2f} GH/s   MODE dict+mask+rules"
            scr.text(x, ry, s, th["txt"], maxw=w)
        if ry + 1 < y + h:
            total = len(self.secret)
            frac = min(1.0, (self.locked + min(self.prog, 0.99)) / total)
            bw = w - 8
            meter(scr, x, ry + 1, bw, frac, th["hi"] if self.done_t is not None else th["pri"], th["faint"])
            scr.text(x + bw + 1, ry + 1, f"{frac * 100:5.1f}%", th["hi"])


# ─────────────────────────────── mission ─────────────────────────────────────

CODENAMES = ["NIGHTSHADE", "BLACK ICE", "GLASS HOUSE", "IRON VEIL", "SILENT ORCHID", "ZERO HOUR",
             "DEAD DROP", "NEON GHOST", "COLD FUSION", "PALE HORSE"]
MISSION_HOSTS = ["gibson.corp", "ellingson-min", "mainframe-07", "vault-9.corp", "orbital-relay",
                 "ice-palace", "dc01.corp", "swift-gw"]
STAGES = ["RECON", "BREACH", "ESCALATE", "EXFIL", "COVER"]

# Ctrl-F, and now and then on its own: for a second the screen glitches into Chinese. Words not
# listed stay as they are; the code and the hex dump always do.
ZH = {
    "HACKTERM": "黑客终端", "GLOBAL NODE MAP": "全球节点图", "NETWORK MAP": "网络拓扑", "RADAR": "雷达",
    "TRACEROUTE": "路由追踪", "MEMORY": "内存", "TERMINAL": "终端", "PASSWORD CRACKER": "密码破解",
    "SYSTEMS": "系统", "LIVE": "实时", "FIREWALL LAYERS": "防火墙层", "PORT SCAN": "端口扫描",
    "BREACHED": "已突破", "LOCKED": "已锁定", "OPEN": "开放", "FILT": "过滤", "CLOS": "关闭",
    "PROXY CHAIN": "代理链", "UPTIME": "运行时间", "ENTROPY": "熵值", "TARGET": "目标",
    "ATTEMPTS": "尝试", "RATE": "速率", "MODE": "模式", "OP": "行动", "HOPS": "跳", "LOAD": "负载",
    "chars/s": "字/秒", "auto": "自动", "GPU": "显卡", "CPU": "处理器", "NET": "网络", "MEM": "内存",
    "FOUND": "已破解", "UPLINK": "上行链路", "SECURE": "安全", "PROXIES": "代理", "NODE": "节点",
    "RECON": "侦察", "BREACH": "突破", "ESCALATE": "提权", "EXFIL": "窃取", "COVER": "掩护",
    "NIGHTSHADE": "夜影", "BLACK ICE": "黑冰", "GLASS HOUSE": "玻璃屋", "IRON VEIL": "铁幕",
    "SILENT ORCHID": "静兰", "ZERO HOUR": "零时", "DEAD DROP": "死信箱", "NEON GHOST": "霓虹幽灵",
    "COLD FUSION": "冷聚变", "PALE HORSE": "白马",
    "grant": "授权", "alert": "警报", "trace": "追踪", "matrix": "矩阵", "exfil": "窃取",
    "theme": "主题", "hints": "提示", "map": "地图", "melt": "熔化", "speed": "速度",
    "help": "帮助", "quit": "退出",
}
ZH_WORDS = re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(k) for k in sorted(ZH, key=len, reverse=True))
                      + r")(?![A-Za-z])")
WIDE_CH = re.compile("[\u1100-\u115f\u2e80-\u303e\u3041-\u33ff\u3400-\u4dbf\u4e00-\u9fff"
                     "\ua000-\ua4cf\uac00-\ud7a3\uf900-\ufaff\ufe30-\ufe4f\uff00-\uff60\uffe0-\uffe6]")
ZH_DUR = 1.0     # how long the screen stays in Chinese
ZH_TEAR = 0.15   # at each end, the two versions tear into each other

# Ctrl-E: a Soviet red alert. The same words in Russian, kept about as long as the English so
# the panels still fit.
RU = {
    "HACKTERM": "ХАКТЕРМ", "GLOBAL NODE MAP": "КАРТА УЗЛОВ", "NETWORK MAP": "КАРТА СЕТИ", "RADAR": "РАДАР",
    "TRACEROUTE": "ТРАССИРОВКА", "MEMORY": "ПАМЯТЬ", "TERMINAL": "ТЕРМИНАЛ", "PASSWORD CRACKER": "ВЗЛОМ ПАРОЛЕЙ",
    "SYSTEMS": "СИСТЕМЫ", "LIVE": "ЭФИР", "FIREWALL LAYERS": "СЛОИ ЗАЩИТЫ", "PORT SCAN": "СКАН ПОРТОВ",
    "BREACHED": "ВЗЛОМАН", "LOCKED": "ЗАКРЫТ", "OPEN": "ОТКР", "FILT": "ФЛТР", "CLOS": "ЗАКР",
    "PROXY CHAIN": "ЦЕПЬ ПРОКСИ", "UPTIME": "РАБОТА", "ENTROPY": "ЭНТРОПИЯ", "TARGET": "ЦЕЛЬ",
    "ATTEMPTS": "ПОПЫТКИ", "RATE": "СКОР", "MODE": "РЕЖИМ", "OP": "ОП", "HOPS": "УЗЛЫ", "LOAD": "НАГР",
    "chars/s": "симв/с", "auto": "авто", "GPU": "ГПУ", "CPU": "ЦПУ", "NET": "СЕТЬ", "MEM": "ОЗУ",
    "FOUND": "НАЙДЕН", "UPLINK": "КАНАЛ", "SECURE": "ЗАЩИЩЁН", "PROXIES": "ПРОКСИ", "NODE": "УЗЕЛ",
    "RECON": "РАЗВЕДКА", "BREACH": "ПРОРЫВ", "ESCALATE": "ЭСКАЛАЦИЯ", "EXFIL": "ВЫВОД", "COVER": "ОТХОД",
    "NIGHTSHADE": "ПАСЛЁН", "BLACK ICE": "ЧЁРНЫЙ ЛЁД", "GLASS HOUSE": "СТЕКЛЯННЫЙ", "IRON VEIL": "ЖЕЛЕЗНЫЙ",
    "SILENT ORCHID": "ТИХАЯ ОРХИДЕЯ", "ZERO HOUR": "ЧАС НОЛЬ", "DEAD DROP": "ТАЙНИК", "NEON GHOST": "ПРИЗРАК",
    "COLD FUSION": "СИНТЕЗ", "PALE HORSE": "БЛЕДНЫЙ КОНЬ",
    "INTRUSION COUNTERMEASURES ACTIVE": "БОЕВАЯ ТРЕВОГА :: ВСЕМ ПОСТАМ",
    "grant": "доступ", "alert": "тревога", "trace": "след", "matrix": "матрица", "exfil": "вывод",
    "theme": "тема", "hints": "советы", "map": "карта", "melt": "плавка", "speed": "скорость",
    "help": "помощь", "quit": "выход",
}
RU_WORDS = re.compile(r"(?<![A-Za-z])(" + "|".join(re.escape(k) for k in sorted(RU, key=len, reverse=True))
                      + r")(?![A-Za-z])")
RED_DUR = 2.0     # how long the red alert lasts
RED_TEAR = 0.15   # at each end, it tears into the normal screen
RED_STAR = [      # a five-pointed star, drawn in half blocks
    "    ▄    ",
    "   ███   ",
    "▀███████▀",
    "  █████  ",
    " ██▀ ▀██ ",
]


def _in_star(px, py, cx, cy, r, turn=0.0):
    """Whether (px, py) is inside a five-pointed star of radius r at (cx, cy), one point up."""
    a = math.atan2(px - cx, py - cy) - turn       # 0 straight up
    d = math.hypot(px - cx, py - cy)
    k = (a / (2 * math.pi / 5)) % 1.0             # 0 at a point, 0.5 between two
    reach = r * (1 - 0.62 * (1 - abs(1 - 2 * k)))  # straight edges, near enough
    return d <= reach


class Emblem:
    """Ctrl-E's map panel: a red star in a slowly turning gold cog wheel, drawn in half blocks."""

    def pixel(self, u, v, t, gold, red):
        """The colour at (u, v), with u and v running -1 to 1 and v up; None for none."""
        r = math.hypot(u, v)
        tooth = math.cos((math.atan2(v, u) + t * 0.6) * 12) > 0.2
        if 0.68 <= r <= 0.86 or (0.86 < r <= 1.0 and tooth):
            return gold
        if _in_star(u, v, 0, 0, 0.6):
            return red if _in_star(u, v, 0, 0, 0.48) else gold
        return None

    def draw(self, scr, x0, y0, w, h, th, t):
        gold, red = th["acc"], th["pri"]
        size = min(w, 2 * h) / 2 * 0.95                 # half blocks: two pixels a cell, about square
        cx, cy = x0 + w / 2, y0 * 2 + h
        for yy in range(h):
            for xx in range(w):
                i = (y0 + yy) * scr.w + x0 + xx
                if not (0 <= i < len(scr.bg)):
                    continue
                cols = []
                for half in (0, 1):
                    u = (x0 + xx + 0.5 - cx) / size
                    v = -((y0 + yy) * 2 + half + 0.5 - cy) / size
                    cols.append(self.pixel(u, v, t, gold, red) if abs(u) <= 1.05 and abs(v) <= 1.05 else None)
                top, bot = cols
                if top is None and bot is None:
                    continue
                if top is not None and bot is not None:
                    scr.put(x0 + xx, y0 + yy, "▀", top, bot)
                elif top is not None:
                    scr.put(x0 + xx, y0 + yy, "▀", top)
                else:
                    scr.put(x0 + xx, y0 + yy, "▄", bot)


def draw_red_alert(scr, th, p, below=0):
    """Ctrl-E's card, p seconds in: stars, a big ТРЕВОГА (alarm) and a call to all posts,
    between hazard stripes. It sits below row below where it fits, to keep the emblem in view."""
    word = "ТРЕВОГА"
    bw = big_width(word)
    star_w = len(RED_STAR[0])
    wide = bw + 2 * star_w + 14 <= scr.w - 2 and scr.h >= 16
    w = bw + 2 * star_w + 12 if wide else bw + 8
    h = 13
    if w > scr.w - 2 or h > scr.h - 2:
        return
    x, y = (scr.w - w) // 2, max((scr.h - h) // 2, min(below, scr.h - h - 2))
    gold, red = th["acc"], th["pri"]
    inner = mix(th["bg"], red, 0.1)
    scr.fill(x - 1, y - 1, w + 2, h + 2, th["bg"])
    scr.box(x, y, w, h, gold, "★ КРАСНАЯ ТРЕВОГА ★", th["bg"], bg=inner, chip=gold)
    for xx in range(x + 1, x + w - 1):   # hazard stripes, sliding
        stripe = (xx + int(p * 12)) % 4 < 2
        scr.put(xx, y + 1, "▞", gold if stripe else red, inner)
        scr.put(xx, y + h - 2, "▞", gold if stripe else red, inner)
    blink = int(p * 6) % 2
    tx = x + (w - bw) // 2
    draw_big(scr, tx, y + 3, word, red, mix(th["bg"], red, 0.35), glitch=0.3 if p < 0.3 else 0.03,
             top=gold if blink else th["hi"])
    if wide:
        for k, row in enumerate(RED_STAR):
            for side in (x + 3, x + w - 3 - star_w):
                for j, c in enumerate(row):
                    if c != " ":
                        scr.put(side + j, y + 3 + k, c, gold if blink else red)
    sub = "ВСЕМ ПОСТАМ :: БОЕВАЯ ГОТОВНОСТЬ"
    shown = sub[: int(len(sub) * min(1.0, p / 0.8))]
    scr.text(x + (w - len(sub)) // 2, y + h - 4, shown, th["hi"], inner)


class Mission:
    """The operation shown in the header: five stages that fill as you type. Typing fast gets
    through a mission in under a minute; left alone it takes a few minutes."""
    RATE = 0.03      # stages per second on its own (times the panel speed)
    PER_KEY = 0.012  # stages per keypress

    def __init__(self, target=None):
        self.fixed = target    # --target: every mission is against this
        self.n = 0
        self.new()

    def new(self):
        self.n += 1
        self.codename = R.choice(CODENAMES)
        self.target = self.fixed or R.choice(MISSION_HOSTS)
        self.p = 0.0           # 0 to len(STAGES)

    @property
    def done(self):
        return self.p >= len(STAGES)

    @property
    def stage(self):
        return min(int(self.p), len(STAGES) - 1)

    def boost(self, amt):
        self.p = min(len(STAGES), self.p + amt)

    def update(self, dt):
        self.boost(dt * self.RATE)


# ─────────────────────────────── systems ─────────────────────────────────────

SPARK = "▁▂▃▄▅▆▇█"
PORTS = [(22, "ssh"), (80, "http"), (443, "https"), (3306, "mysql"), (5432, "pgsql"),
         (6379, "redis"), (8080, "proxy"), (31337, "elite")]


class Systems:
    def __init__(self):
        self.cpu = [R.random() for _ in range(80)]
        self.net = [R.random() for _ in range(80)]
        self.acc = 0
        self.layer = 0
        self.lprog = 0.0
        self.port_state = {p: R.choice(["OPEN", "FILTERED", "CLOSED"]) for p, _ in PORTS}
        self.scan_i = 0
        self.reset_t = None
        self.load = 0.5

    def update(self, dt, t, activity):
        self.acc += dt
        self.load += (min(1.0, 0.35 + activity) - self.load) * min(1, dt * 2)
        while self.acc > 0.12:
            self.acc -= 0.12
            self.cpu.append(max(0, min(1, self.load + R.uniform(-0.25, 0.25))))
            self.net.append(max(0, min(1, 0.5 + 0.4 * math.sin(t * 0.7) + R.uniform(-0.3, 0.3))))
            del self.cpu[:-80], self.net[:-80]
            self.scan_i = (self.scan_i + 1) % (len(PORTS) * 3)
            if self.scan_i % 3 == 0 and R.random() < 0.3:
                p = PORTS[R.randrange(len(PORTS))][0]
                self.port_state[p] = R.choice(["OPEN", "OPEN", "FILTERED", "CLOSED"])
        if self.reset_t is None:
            self.lprog += dt * (0.18 + activity * 0.5)
            if self.lprog >= 1:
                self.lprog = 0
                self.layer += 1
                if self.layer >= 5:
                    self.reset_t = t
        elif t - self.reset_t > 4:
            self.reset_t = None
            self.layer = 0

    def draw(self, scr, x, y, w, h, th, t):
        rows = []
        sw = max(4, w - 14)

        def spark(lbl, hist, val, unit):
            def f(yy):
                scr.text(x, yy, lbl, th["dim"])
                hs = hist[-sw:]
                for k, v in enumerate(hs):
                    scr.put(x + 4 + k, yy, SPARK[min(7, int(v * 8))], mix(th["dim"], th["pri"], v))
                scr.text(x + 5 + sw, yy, f"{val}{unit}"[: w - sw - 5], th["hi"])
            return f

        rows.append(spark("CPU", self.cpu, f"{int(self.cpu[-1] * 100):3d}", "%"))
        rows.append(spark("NET", self.net, f"{self.net[-1] * 98:4.1f}", "M"))

        def mem(yy):
            v = 0.62 + 0.05 * math.sin(t)
            bw = w - 10
            scr.text(x, yy, "MEM", th["dim"])
            meter(scr, x + 4, yy, bw, v, th["acc"], th["faint"])
            scr.text(x + 5 + bw, yy, f"{int(v * 32)}G", th["hi"])
        rows.append(mem)
        rows.append(None)

        def hdr(s):
            def f(yy):
                cx = scr.text(x, yy, s, th["acc"], maxw=w)
                scr.text(cx + 1, yy, "─" * (x + w - cx - 1), th["faint"])
            return f
        rows.append(hdr("FIREWALL LAYERS"))
        for L in range(5):
            def fw(yy, L=L):
                scr.text(x, yy, f" L{L + 1}", th["dim"])
                bw = max(3, w - 17)
                if L < self.layer:
                    meter(scr, x + 4, yy, bw, 1.0, th["pri"], th["faint"])
                    scr.text(x + 5 + bw, yy, "BREACHED", th["pri"], maxw=w - bw - 5)
                elif L == self.layer and self.reset_t is None:
                    f = int(bw * self.lprog)
                    meter(scr, x + 4, yy, bw, self.lprog, th["warn"], th["faint"])
                    if int(t * 4) % 2:
                        scr.text(x + 5 + bw, yy, "BYPASS…", th["warn"], maxw=w - bw - 5)
                else:
                    meter(scr, x + 4, yy, bw, 0.0, th["pri"], th["faint"])
                    scr.text(x + 5 + bw, yy, "LOCKED", th["dim"], maxw=w - bw - 5)
            rows.append(fw)
        if self.reset_t is not None:
            rows.append(lambda yy: scr.text(x, yy, " >> ALL LAYERS DOWN <<" if int(t * 3) % 2 else "",
                                            th["hi"], maxw=w))
        rows.append(None)
        rows.append(hdr("PORT SCAN"))
        cols = 2 if w >= 34 else 1
        for k in range(0, len(PORTS), cols):
            def pr(yy, k=k):
                for c in range(cols):
                    if k + c >= len(PORTS):
                        break
                    p, svc = PORTS[k + c]
                    st = self.port_state[p]
                    col = {"OPEN": th["pri"], "FILTERED": th["warn"], "CLOSED": th["dim"]}[st]
                    cx = x + c * (w // cols)
                    scanning = (self.scan_i // 3) == k + c
                    scr.text(cx, yy, f"{p:>5}/{svc:<5}", th["hi"] if scanning else th["txt"])
                    if w // cols - 12 >= 7:
                        scr.text(cx + 12, yy, f" {st[:4]} ", col, mix(th["bg"], col, 0.16))
                    else:
                        scr.text(cx + 12, yy, st[:4], col, maxw=w // cols - 12)
            rows.append(pr)
        rows.append(None)

        def trace(yy):
            scr.text(x, yy, "PROXY CHAIN ", th["dim"])
            for k in range(7):
                scr.put(x + 12 + k * 2, yy, "◆" if (int(t * 8) % 7) == k else "◇", th["acc"])
        rows.append(trace)
        rows.append(lambda yy: scr.text(x, yy, f"UPTIME {int(t) // 3600:02d}:{int(t) // 60 % 60:02d}:{int(t) % 60:02d}"
                                        f"   ENTROPY {7.9 + R.random() * 0.099:.3f}", th["dim"], maxw=w))
        for k, f in enumerate(rows[:h]):
            if f:
                f(y + k)


# ─────────────────────────────── overlays ────────────────────────────────────


class Overlay:
    dur = 3.0

    def __init__(self, t):
        self.t0 = t

    def alive(self, t):
        return t - self.t0 < self.dur

    def center_box(self, scr, w, h, th, col, title=None):
        w = min(w, scr.w - 2)
        h = min(h, scr.h - 2)
        x, y = (scr.w - w) // 2, (scr.h - h) // 2
        scr.fill(x - 1, y - 1, w + 2, h + 2, th["bg"])
        scr.box(x, y, w, h, col, title, th["hi"], bg=mix(th["bg"], col, 0.06))
        return x, y, w, h


class Banner(Overlay):
    def __init__(self, t, big, sub, colkey, dur=2.8, alarm=False):
        super().__init__(t)
        self.big, self.sub, self.colkey, self.dur, self.alarm = big, sub, colkey, dur, alarm

    def draw(self, scr, th, t):
        e = t - self.t0
        col = th[self.colkey]
        if self.alarm and int(e * 6) % 2 == 0:
            col = th["hi"]
        bw = big_width(self.big)
        if bw + 8 <= scr.w - 2:
            w, h = bw + 10, 11
            x, y, w, h = self.center_box(scr, w, h, th, col)
            # wipe-in reveal
            draw_big(scr, x + 5, y + 2, self.big, col, mix(th["bg"], col, 0.35),
                     glitch=0.25 if e < 0.35 else 0.02, top=th["hi"] if col != th["hi"] else None)
            reveal = min(1, e / 0.4)
            for yy in range(y + 1, y + h - 1):
                for xx in range(x + 1 + int((w - 2) * reveal), x + w - 1):
                    scr.put(xx, yy, " ", col, mix(th["bg"], col, 0.06))
            sub = self.sub[: int(len(self.sub) * min(1, e / 1.0))]
            scr.text(x + (w - len(self.sub)) // 2, y + h - 2, sub, th["hi"])
        else:
            x, y, w, h = self.center_box(scr, len(self.big) + 10, 5, th, col)
            scr.text(x + 5, y + 1, self.big, col)
            scr.text(x + 2, y + 3, self.sub[: w - 4], th["hi"])


class Trace(Overlay):
    dur = 7.5
    # documentation-only addresses (RFC 5737), never real hosts
    HOPS = ["192.0.2.7      DE  tor-exit", "198.51.100.18  UA  relay", "203.0.113.5    NL  bulletproof",
            "192.0.2.112    SG  vps", "198.51.100.77  BR  botnet", "203.0.113.140  RU  relay",
            "198.51.100.66  ?? dark-hop"]

    def draw(self, scr, th, t):
        e = t - self.t0
        x, y, w, h = self.center_box(scr, 54, 14, th, th["alert"], "!! TRACE DETECTED !!")
        if e < 3.0:
            left = 3.0 - e
            col = th["alert"] if int(e * 8) % 2 else th["hi"]
            scr.text(x + 3, y + 2, "INCOMING TRACE FROM: FBI-CYBER/NODE-44", col)
            scr.text(x + 3, y + 4, f"TIME TO LOCATE  00:{int(left):02d}.{int((left % 1) * 100):02d}", th["warn"])
            bw = w - 6
            meter(scr, x + 3, y + 6, bw, e / 3.0, th["alert"], th["faint"])
            scr.text(x + 3, y + 8, "triangulating: " + ".".join(str(R.randrange(256)) for _ in range(4)),
                     th["dim"])
        else:
            scr.text(x + 3, y + 1, "REROUTING THROUGH PROXY CHAIN...", th["acc"])
            n = min(len(self.HOPS), int((e - 3.0) / 0.4) + 1)
            for k in range(n):
                scr.text(x + 3, y + 3 + k, f"→ hop {k + 1}  {self.HOPS[k]}", th["txt"], maxw=w - 14)
                scr.text(x + w - 8, y + 3 + k, "[OK]", th["pri"])
            if e > 3.0 + len(self.HOPS) * 0.4 + 0.3:
                if int(e * 4) % 2:
                    scr.text(x + (w - 24) // 2, y + h - 2, "◄◄  TRACE LOST  ►►", th["hi"])


class Exfil(Overlay):
    dur = 7.0
    FILES = ["mainframe.db", "payroll_2026.xlsx", "ssh_host_keys.tar", "board_minutes.pdf",
             "prototype_schematics.cad", "garbage_file.gbs", "satellite_codes.enc", "emails.mbox"]

    def __init__(self, t):
        super().__init__(t)
        self.size = R.uniform(2.0, 9.0)

    def draw(self, scr, th, t):
        e = t - self.t0
        x, y, w, h = self.center_box(scr, 60, 15, th, th["acc"], "EXFILTRATION")
        frac = min(1.0, (e / 5.5) ** 0.85)
        scr.text(x + 3, y + 2, f"DOWNLOADING  /var/core/mainframe.db  ({self.size:.2f} GB)", th["hi"], maxw=w - 6)
        bw = w - 14
        meter(scr, x + 3, y + 4, bw, frac, th["pri"], th["faint"])
        scr.text(x + 4 + bw, y + 4, f"{frac * 100:5.1f}%", th["hi"])
        spd = 0 if frac >= 1 else 80 + 40 * math.sin(e * 3) + R.random() * 15
        eta = 0 if frac >= 1 else (1 - frac) * 5.5
        scr.text(x + 3, y + 5, f"{frac * self.size:6.2f} GB   {spd:6.1f} MB/s   ETA {eta:4.1f}s   "
                               f"tunnel: chacha20/7 hops", th["dim"], maxw=w - 6)
        n = int(frac * len(self.FILES))
        for k in range(min(n, h - 9)):
            fn = self.FILES[k]
            scr.text(x + 3, y + 7 + k, f"  ✓ {fn}", th["txt"])
            scr.text(x + w - 14, y + 7 + k, f"{R.randrange(10, 999)} MB" if k == n - 1 else "done", th["dim"])
        if frac >= 1 and int(e * 4) % 2:
            scr.text(x + (w - 22) // 2, y + h - 2, "TRANSFER COMPLETE", th["hi"])


HELP_KEYS = [("any key", "inject payload"), ("Tab", "force ACCESS GRANTED"), ("S-Tab", "trip INTRUSION ALERT"),
             ("F1", "trace & bounce proxies"), ("F2", "jack into the matrix"), ("F3", "exfiltrate the data"),
             ("F4", "swap terminal skin"), ("F5", "toggle chaos mode"), ("F6", "go stealth, hide hints"),
             ("F7 F8", "throttle / overclock"), ("F9", "switch target grid"), ("F10", "corrupt a sector"),
             ("F12", "open field manual"), ("Ctrl-P", "freeze the feed"), ("Ctrl-R", "old-school CRT mode"),
             ("Ctrl-F", "hijacked by Beijing"), ("Ctrl-E", "red alert from Moscow"), ("Esc Esc", "wipe logs and vanish")]
HELP_TIPS = [("--target NAME", "pick your mark"), ("--theme synthwave", "neon skin"),
             ("--no-boot + F6", "silent prank mode"), ("--crt", "boot in CRT mode")]


def keycap(scr, x, y, key, th, bg=None):
    """A key drawn as a small tinted cap. Returns the x after it."""
    return scr.text(x, y, f" {key} ", th["hi"], bg if bg is not None else mix(th["bg"], th["pri"], 0.26))


class Help:
    """F12: every key and option on one card. Any key closes it."""

    def draw(self, scr, th, t, mission):
        two = scr.w >= 84 and scr.h >= 24
        w, h = (80, 23) if two else (44, min(scr.h - 2, len(HELP_KEYS) + 4))
        w, h = min(w, scr.w - 2), min(h, scr.h - 2)
        x, y = (scr.w - w) // 2, (scr.h - h) // 2
        scr.fill(x - 1, y - 1, w + 2, h + 2, th["bg"])
        scr.box(x, y, w, h, th["pri"], "FIELD MANUAL", th["bg"], bg=mix(th["bg"], th["pri"], 0.05),
                detail=f"hackterm v{__version__}", chip=th["pri"], bcol=th["dim"])
        cb = mix(th["bg"], th["pri"], 0.26)
        for k, (key, what) in enumerate(HELP_KEYS[:h - 3]):
            keycap(scr, x + 2 + 9 - len(key), y + 2 + k, key, th, cb)
            scr.text(x + 14, y + 2 + k, what, th["txt"])
        if two:
            rx = x + 40
            scr.text(rx, y + 2, "MISSION", th["acc"])
            scr.text(rx, y + 3, f"OP {mission.codename}", th["hi"])
            scr.text(rx, y + 4, f"target  {mission.target}", th["txt"], maxw=w - 42)
            for k, name in enumerate(STAGES):
                done = k < int(mission.p)
                cur = k == mission.stage and not mission.done
                mark, col = ("✓", th["pri"]) if done else ("▸", th["warn"]) if cur else ("·", th["dim"])
                scr.text(rx + 2, y + 6 + k, f"{mark} {name}", col)
            scr.text(rx, y + 12, "OPTIONS", th["acc"])
            for k, (opt, what) in enumerate(HELP_TIPS):
                scr.text(rx, y + 13 + k * 2, opt, th["hi"])
                scr.text(rx + 2, y + 14 + k * 2, what, th["dim"])
        msg = "none of this is real  ::  any key closes"
        scr.text(x + (w - len(msg)) // 2, y + h - 1, msg[:w - 4], th["dim"])



# ───────────────────────────────── input ─────────────────────────────────────

SEQ = {"[Z": "BTAB", "OP": "F1", "OQ": "F2", "OR": "F3", "OS": "F4",
       "[11~": "F1", "[12~": "F2", "[13~": "F3", "[14~": "F4", "[15~": "F5", "[17~": "F6", "[18~": "F7", "[19~": "F8", "[20~": "F9", "[21~": "F10", "[24~": "F12",
       "[1P": "F1", "[1Q": "F2", "[1R": "F3", "[1S": "F4"}
CSI = re.compile(r"\x1b(\[[0-9;?]*[ -/]*[@-~]|O.)")


def parse_keys(s):
    keys, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\x1b":
            m = CSI.match(s, i)
            if m:
                keys.append(SEQ.get(m.group(1), "TYPE"))
                i = m.end()
                continue
            if i + 1 < len(s):
                keys.append("TYPE")
                i += 2
                continue
            keys.append("ESC")
        elif c == "\t":
            keys.append("TAB")
        elif c == "\x03":
            keys.append("QUIT")
        elif c == "\x10":
            keys.append("FREEZE")   # Ctrl-P
        elif c == "\x12":
            keys.append("CRT")      # Ctrl-R
        elif c == "\x06":
            keys.append("ZH")       # Ctrl-F
        elif c == "\x05":
            keys.append("RED")      # Ctrl-E
        else:
            keys.append("TYPE")
        i += 1
    return keys


# ───────────────────────────────── app ───────────────────────────────────────

BOOT = [
    "[    0.000000] Linux version 6.6.6-hx (root@ghost) (gcc 14.2.1) #1 SMP PREEMPT_DYNAMIC",
    "[    0.000000] Command line: BOOT_IMAGE=/vmlinuz-hx root=/dev/mapper/void ro quiet stealth=1",
    "[    0.004512] x86/cpu: SGX disabled by BIOS (we disabled it)",
    "[    0.011337] Memory: 32891004K/33554432K available (shadow pages reserved)",
    "[    0.031415] smpboot: CPU0: Neural Co-processor X9 (family: 0x1337)",
    "[    0.120000] Spectre V2 : Mitigation: none. We are the vulnerability.",
    "[    0.322000] tun0: entropy pool seeded from cosmic background radiation",
    "[  OK  ] Started Quantum Entropy Daemon.",
    "[  OK  ] Mounted /dev/shadowfs on /void.",
    "[  OK  ] Reached target Anonymity Layer.",
    "[  OK  ] Started Proxy Chain Orchestrator (7 hops).",
    "[  OK  ] Started Packet Forgery Service.",
    "[ WARN ] Ethics module not found. Continuing.",
    "[  OK  ] Loaded 14,344,392 wordlist entries into GPU memory.",
    "[  OK  ] Reached target Hack The Planet.",
]

# boot logo: a padlock that springs open when the uplink completes
LOCK_SHUT = [
    "",
    "    ▄▄▄▄▄▄▄",
    "   ██▀▀▀▀▀██",
    "   ██     ██",
    "   ██     ██",
    "▄█████████████▄",
    "██████▀ ▀██████",
    "██████▄ ▄██████",
    "███████ ███████",
    "▀█████████████▀",
]
LOCK_OPEN = [
    "    ▄▄▄▄▄▄▄",
    "   ██▀▀▀▀▀██",
    "   ██     ██",
    "   ▀▀     ██",
    "          ██",
    "▄█████████████▄",
    "██████▀ ▀██████",
    "██████▄ ▄██████",
    "███████ ███████",
    "▀█████████████▀",
]

FOOTER_MSGS = ["[*] payload staged in /dev/shm/.x", "[+] session 4 opened (10.13.37.42:31337)",
               "[*] rotating MAC 3c:22:fb:**:**:**", "[+] hash dump: 1,204 entries",
               "[*] heartbeat from c2.void ok", "[+] privilege: uid=0(root) gid=0(root)",
               "[*] clearing /var/log/auth.log", "[!] IDS signature updated — evading",
               "[*] tor circuit rebuilt", "[+] new vector: CVE-2026-31337"]
# the footer's key hints, most useful first: what doesn't fit is on the help card (F12)
FOOTER_KEYS = [("Tab", "grant"), ("S-Tab", "alert"), ("F1", "trace"), ("F2", "matrix"), ("F3", "exfil"),
               ("F4", "theme"), ("F6", "hints"), ("F9", "map"), ("F10", "melt"), ("F7/F8", "speed"),
               ("F5", "auto")]


def layout(W, H, variant=0, ratios=(0.42, 0.40, 0.66)):
    """Panel rectangles (x, y, w, h) for the main screen, between header and footer.

    variant 0 is the normal layout; 1 mirrors it left/right, 2 flips it top/bottom,
    3 does both. ratios are the top-row height and the map and terminal widths.
    """
    top, bot = 1, H - 1
    body = bot - top
    rt, rg, rl = ratios
    th_top = max(8, int(body * rt))
    gw = max(30, int(W * rg))
    lw = max(40, int(W * rl))
    rw = W - lw
    crack_h = 7 if body - th_top >= 18 else 5
    term_h = body - th_top - crack_h
    lay = {
        "map": (0, top, gw, th_top),
        "mem": (gw, top, W - gw, th_top),
        "term": (0, top + th_top, lw, term_h),
        "crack": (0, top + th_top + term_h, lw, crack_h),
        "sys": (lw, top + th_top, rw, body - th_top),
    }
    for k, (x, y, w, h) in lay.items():
        if variant & 1:
            x = W - x - w
        if variant & 2:
            y = 2 * top + body - y - h
        lay[k] = (x, y, w, h)
    return lay


# screensaver: keep any one cell from showing the same thing for long (reduces burn-in risk)
DRIFT_EVERY = 20                 # seconds between one-cell canvas moves
DRIFT_X = [0, 1, 2, 3, 4, 3, 2, 1]   # diagonal path: both axes change on every step,
DRIFT_Y = [0, 1, 2, 1]               # so neither vertical nor horizontal lines stay put
DRIFT_MX, DRIFT_MY = max(DRIFT_X), max(DRIFT_Y)
SHUFFLE_EVERY = 240              # seconds between layout reshuffles
SHUFFLE_VARIANTS = [0, 1, 3, 2]  # normal, mirrored, mirrored + flipped, flipped
SHUFFLE_RATIOS = [(0.42, 0.40, 0.66), (0.37, 0.45, 0.61), (0.47, 0.35, 0.70), (0.40, 0.43, 0.63)]
MAP_EVERY = 90                   # seconds before the map panel moves to the next map
ZH_EVERY = (180, 360)            # seconds between glitches into Chinese
RAIN_EVERY = (480, 720)          # seconds between matrix-rain interludes
BLACKOUT_EVERY, BLACKOUT_LEN = 900, 2.5   # a fully dark screen now and then
SAVER_TIMING = dict(drift=DRIFT_EVERY, shuffle=SHUFFLE_EVERY, map=MAP_EVERY,
                    rain_first=RAIN_EVERY, rain=RAIN_EVERY, rain_len=12,
                    blackout=BLACKOUT_EVERY, blackout_len=BLACKOUT_LEN, zh=ZH_EVERY)
# --screensavepreview: the same things, squeezed so all of them happen in the first minute
PREVIEW_TIMING = dict(drift=2, shuffle=8, map=6, rain_first=(34, 35), rain=(55, 65), rain_len=6,
                      blackout=50, blackout_len=2.5, zh=(22, 23))


class App:
    def layout_args(self):
        if not self.saver:
            return 0, SHUFFLE_RATIOS[0]
        k = self.shuffle_k
        return SHUFFLE_VARIANTS[k % 4], SHUFFLE_RATIOS[(k * 3 + k // 4) % 4]

    def reshuffle(self, t):
        k = int(t // self.tm["shuffle"])
        if k != self.shuffle_k:
            self.shuffle_k = k
            self.glitch_until = max(self.glitch_until, t + 0.3)

    def saver_scenes(self, t):
        """Change the scene now and then: the next map, a matrix-rain break."""
        k = int(t // self.tm["map"])
        if self.map_k is None:   # count from the end of the boot, keeping the starting map
            self.map_k = k
        if k != self.map_k:
            self.map_k = k
            self.mi = (self.mi + 1) % len(self.maps)
            self.glitch_until = max(self.glitch_until, t + 0.2)
        if t > self.next_rain:
            self.next_rain = t + R.uniform(*self.tm["rain"])
            if not self.overlay and self.matrix_until < t and not self.melt:
                self.trigger("matrix", t)
        if self.next_zh is None or t > self.next_zh:   # own dice, so the other scenes stay as they were
            fire = self.next_zh is not None
            self.next_zh = t + self.zh_dice.uniform(*self.tm["zh"])
            if not fire:
                return
            if not self.overlay and self.matrix_until < t and not self.melt:
                self.zh_at = t

    def blackout(self, t):
        every, length = self.tm["blackout"], self.tm["blackout_len"]
        return self.saver and t > every / 2 and t % every > every - length

    def title_off(self, w, title):
        """How far along its border a panel title sits: in the screensaver, a new spot per drift step."""
        room = w - 8 - len(title)
        if not self.saver or room <= 0:
            return 0
        return (self.drift_k * 5 + len(title)) % (room + 1)

    def resize(self, w, h):
        self.frozen = None
        self.crt_map = None
        if self.saver:   # drift room, unless the terminal is too small to spare it
            self.scr.resize(w, h, min(DRIFT_MX, max(0, w - 60)), min(DRIFT_MY, max(0, h - 20)))
        else:
            self.scr.resize(w, h)

    def start_saver(self, preview=False):
        self.saver = True
        self.tm = PREVIEW_TIMING if preview else SAVER_TIMING
        self.hints = False      # no key hints: there are no keys to press
        self.hint_until = 0
        self.next_rain = R.uniform(*self.tm["rain_first"])

    def drift(self, t):
        k = int(t // self.tm["drift"])
        if k == self.drift_k:
            return
        self.drift_k = k
        scr = self.scr
        ox, oy = min(DRIFT_X[k % len(DRIFT_X)], scr.mx), min(DRIFT_Y[k % len(DRIFT_Y)], scr.my)
        if (ox, oy) != (scr.ox, scr.oy):
            scr.ox, scr.oy = ox, oy
            self.glitch_until = max(self.glitch_until, t + 0.08)   # hide the jump in a tear

    def __init__(self, boot=True, target=None):
        self.scr = Screen()
        self.themes = THEMES[:]
        om = omarchy_theme()
        if om:
            self.themes.append(om)
        self.themes += EXTRA_THEMES
        self.ti = 0
        self.typer = Typer()
        self.globe = Globe()
        self.maps = [self.globe, Topology(), Radar(), TraceMap()]
        self.mi = 0
        self.hex = HexDump()
        self.mission = Mission(target)
        self.crack = Cracker(host=lambda: self.mission.target)
        self.sys = Systems()
        self.rain = Rain()
        self.overlay = None
        self.alarm_until = 0
        self.flash_until = 0
        self.glitch_until = 0
        self.next_glitch = 3
        self.melt = None       # (start, corner, per-column drip params)
        self.next_melt = R.uniform(240, 480)   # rare: every 4-8 minutes
        self.matrix_until = 0
        self.last_key = -99
        self.activity = 0.0
        self.esc_t = -99
        self.auto_events = True
        self.next_event = 60
        self.last_popup = -99  # last automatic popup, for the cooldown
        self.hints = True
        self.hint_until = None
        self.phase = "boot" if boot else "main"
        self.t0 = time.monotonic()
        self.boot_end = 6.8
        self.resized = True
        self.typed_auto = 0.0
        self.toast = None
        self.typer.advance(400)
        self.speed = 0.6       # panel animation speed multiplier (F7/F8)
        self.chars = 2         # max characters typed per keypress
        self.saver = False     # --screensaver: reduces burn-in risk, any key quits
        self.tm = SAVER_TIMING
        self.drift_k = 0
        self.shuffle_k = 0
        self.saver_themes = {}
        self.map_k = None
        self.next_rain = 0
        self.help = None       # F12: the help card, open until a key is pressed
        self.frozen = None     # Ctrl-P: (chars, fg, bg, when) of the frame being held
        self.crt = False       # Ctrl-R / --crt: scanlines and darker edges
        self.crt_map = None
        self.crt_cache = {}
        self.typed = []        # (time, characters) of recent keypresses, for the typing rate
        self.zh_at = -99       # Ctrl-F: when the screen last glitched into Chinese
        self.next_zh = None    # the screensaver's next one
        self.zh_dice = random.Random(2600)
        self.red_at = -99      # Ctrl-E: when the Soviet red alert started
        self.red_on = False    # while a red alert frame is being drawn
        self.red_flash = False
        self.emblem = Emblem()  # what the map panel shows during it

    def theme_index(self, n):
        """The position in self.themes of theme n as --theme numbers them (see THEME_NAMES)."""
        if n <= len(THEMES):
            return n
        return len(self.themes) - len(EXTRA_THEMES) + n - len(THEMES) - 1

    @property
    def th(self):
        if self.red_on:
            return SOVIET_FLASH if self.red_flash else SOVIET
        if self.saver:
            if self.ti not in self.saver_themes:
                self.saver_themes[self.ti] = saver_theme(self.themes[self.ti])
            return self.saver_themes[self.ti]
        return self.themes[self.ti]

    # ── events
    def trigger(self, name, t):
        self.glitch_until = t + 0.25
        if name == "grant":
            self.overlay = Banner(t, "ACCESS GRANTED", "root shell obtained :: uid=0(root)", "pri")
            self.flash_until = t + 0.12
        elif name == "deny":
            self.overlay = Banner(t, "INTRUSION ALERT", "!! countermeasures engaged — hold position !!",
                                  "alert", 3.2, alarm=True)
            self.alarm_until = t + 3.2
        elif name == "trace":
            self.overlay = Trace(t)
            self.alarm_until = t + 3.0
        elif name == "exfil":
            self.overlay = Exfil(t)
        elif name == "mission":
            m = self.mission
            self.overlay = Banner(t, "MISSION COMPLETE", f"OP {m.codename} :: {m.target} owned", "pri", 3.4)
            self.flash_until = t + 0.12
        elif name == "zh":
            self.glitch_until = 0   # the tear is the glitch
            self.zh_at = t
        elif name == "red":
            self.glitch_until = 0   # it brings its own
            self.red_at = t
            self.alarm_until = t + RED_DUR
        elif name == "matrix":
            self.overlay = None
            self.matrix_until = 0 if self.matrix_until > t else t + self.tm["rain_len"]

    def on_key(self, k, t):
        if self.saver:   # a screensaver: any key ends it
            raise SystemExit
        if self.phase == "boot":
            if k in ("ESC", "QUIT"):
                if k == "QUIT":
                    raise SystemExit
            self.phase = "main"
            self.glitch_until = t + 0.4
            self.hint_until = t + 10
            return
        if k == "QUIT":
            raise SystemExit
        if self.frozen:          # any key lets go of a frozen frame
            self.frozen = None
            self.esc_t = t if k == "ESC" else -99
            return
        if self.help:            # any key closes the help card, and does nothing else
            self.help = None
            self.esc_t = -99
            return
        if k == "ESC":
            if t - self.esc_t < 1.0:
                raise SystemExit
            self.esc_t = t
            return
        if k == "TYPE":
            n = R.randint(1, self.chars)
            self.typer.advance(n)
            self.typed = [(kt, c) for kt, c in self.typed if t - kt < 2.0] + [(t, n)]
            self.mission.boost(Mission.PER_KEY)
            self.last_key = t
            self.activity = min(1.0, self.activity + 0.06)
            self.crack.boost(0.08)
            if self.matrix_until > t and t - (self.matrix_until - self.tm["rain_len"]) > 1.0:
                self.matrix_until = 0
        elif k == "TAB":
            self.trigger("grant", t)
        elif k == "BTAB":
            self.trigger("deny", t)
        elif k == "ZH":
            self.trigger("zh", t)
        elif k == "RED":
            self.trigger("red", t)
        elif k == "F1":
            self.trigger("trace", t)
        elif k == "F2":
            self.trigger("matrix", t)
        elif k == "F3":
            self.trigger("exfil", t)
        elif k == "F4":
            self.ti = (self.ti + 1) % len(self.themes)
            self.scr.prev = None
            self.glitch_until = t + 0.3
            self.toast = (t, f"THEME :: {self.th['name']}")
        elif k == "F5":
            self.auto_events = not self.auto_events
            self.toast = (t, f"AUTO EVENTS :: {'ON' if self.auto_events else 'OFF'}")
        elif k == "F6":
            self.hints = not self.hints
            self.hint_until = None if self.hints else 0
        elif k == "F9":
            self.mi = (self.mi + 1) % len(self.maps)
            self.glitch_until = t + 0.2
            self.toast = (t, f"MAP :: {self.maps[self.mi].NAME}")
        elif k == "F10":
            self.start_melt(t)
        elif k == "F12":
            self.help = Help()
        elif k == "FREEZE":
            self.freeze(t)
        elif k == "CRT":
            self.crt = not self.crt
            self.scr.prev = None
            self.toast = (t, f"CRT :: {'ON' if self.crt else 'OFF'}")
        elif k in ("F7", "F8"):
            steps = [0.25, 0.4, 0.6, 0.8, 1.0, 1.25, 1.5, 2.0]
            i = min(range(len(steps)), key=lambda j: abs(steps[j] - self.speed))
            i = max(0, min(len(steps) - 1, i + (1 if k == "F8" else -1)))
            self.speed = steps[i]
            self.toast = (t, f"SPEED :: {self.speed:g}x")

    # ── update
    def update(self, dt, t):
        if self.frozen:
            return
        self.activity = max(0.0, self.activity - dt * 0.25)
        if self.saver:
            self.drift(t)
            self.reshuffle(t)
            if self.phase == "main":
                self.saver_scenes(t)
        if self.phase != "main":
            self.rain.update(dt)
            if t > self.boot_end:
                self.phase = "main"
                self.glitch_until = t + 0.4
                self.hint_until = t + 10
            return
        pdt = dt * self.speed
        if t - self.last_key > 3.0:
            self.typed_auto += pdt * 14
            n = int(self.typed_auto)
            if n:
                self.typer.advance(n)
                self.typed_auto -= n
        self.maps[self.mi].update(pdt, self.activity)
        self.hex.update(pdt, 1 + self.activity)
        self.crack.update(pdt, t)
        self.sys.update(pdt, t, self.activity)
        if self.matrix_until > t:
            self.rain.update(pdt)
        if self.overlay and not self.overlay.alive(t):
            self.overlay = None
        if not self.saver:
            self.mission.update(pdt)
            if self.crack.just_done:
                self.mission.boost(0.25)
            if self.mission.done and not self.overlay and self.matrix_until < t and not self.melt:
                self.trigger("mission", t)
                self.mission.new()
                self.last_popup = t
        quiet = not self.overlay and self.matrix_until < t and t - self.last_popup > 90
        if self.crack.just_done and quiet and R.random() < 0.25:
            self.trigger("grant", t)
            self.last_popup = t
            self.next_event = max(self.next_event, t + 60)
        if t > self.next_glitch:
            self.glitch_until = t + R.uniform(0.06, 0.2)
            self.next_glitch = t + R.uniform(4, 11)
        if t > self.next_melt:
            self.next_melt = t + R.uniform(240, 480)
            if not self.overlay and self.matrix_until < t:
                self.start_melt(t)
        if self.melt and t - self.melt[0] > self.MELT_DUR:
            self.melt = None
            self.glitch_until = t + 0.1   # snap back with a quick tear
        if self.auto_events and t > self.next_event:
            self.next_event = t + R.uniform(60, 120)
            if quiet:
                self.trigger(R.choice(["trace", "exfil", "grant", "deny", "zh", "red"]), t)
                self.last_popup = t

    # ── draw
    def draw(self, t):
        scr, th = self.scr, self.th
        if self.frozen:
            ch, fg, bg, t0 = self.frozen
            scr.ch, scr.fg, scr.bg = ch[:], fg[:], bg[:]
            if t - t0 < 1.5:   # say so briefly, then get out of the way of the screenshot
                self.pill(" ◼ FROZEN :: any key resumes ", th)
            return
        if 0 <= t - self.red_at < RED_DUR:
            self.draw_red(t)
            return
        zh = 0 <= t - self.zh_at < ZH_DUR
        if zh != bool(scr.lang):   # a clean slate when the language changes
            scr.prev = None
        if not zh:
            scr.lang = None
            if self.draw_frame(t):
                self.effects(t)
            return
        p = t - self.zh_at
        tear = p < ZH_TEAR or p > ZH_DUR - ZH_TEAR
        if tear:   # draw the English frame too, with the same dice, to tear the two together
            state = R.getstate()
            scr.lang = None
            self.draw_frame(t)
            en = (scr.ch[:], scr.fg[:], scr.bg[:])
            R.setstate(state)
        scr.lang = ZH
        if self.draw_frame(t):
            if tear:
                self.tear(en, t)
            self.effects(t)
        if scr.wide:
            scr.fix_wide()

    def draw_red(self, t):
        """Ctrl-E: two seconds of a Soviet red alert, tearing in and out like the Chinese glitch."""
        scr = self.scr
        p = t - self.red_at
        if scr.lang is not RU:   # a clean slate when it starts
            scr.prev = None
        tear = p < RED_TEAR or p > RED_DUR - RED_TEAR
        if tear:   # the normal frame too, with the same dice, to tear the two together
            state = R.getstate()
            scr.lang = None
            self.draw_frame(t)
            en = (scr.ch[:], scr.fg[:], scr.bg[:])
            R.setstate(state)
        scr.lang = RU
        self.red_on, self.red_flash = True, int(p * 4) % 2 == 1
        try:
            if self.draw_frame(t):
                if self.phase == "main":
                    mx, my, mw, mh = layout(scr.w, scr.h, *self.layout_args())["map"]
                    draw_red_alert(scr, self.th, p, my + mh)
                if tear:
                    self.tear(en, t)
                if p < 0.3 or R.random() < 0.2:   # tears, but the card stays readable
                    self.glitch()
                self.effects(t, crt=True)
        finally:
            self.red_on = False

    def tear(self, en, t):
        """Bands of rows from the English frame, some shifted sideways, over the Chinese one."""
        scr = self.scr
        W, H = scr.w, scr.h
        rnd = random.Random(int(t * 40))
        y, k = 0, rnd.randrange(2)
        while y < H:
            hh = rnd.randint(1, 3)
            k += 1
            src = en if (k % 2 == 0) != (rnd.random() < 0.25) else (scr.ch, scr.fg, scr.bg)
            off = rnd.choice([-1, 1]) * rnd.randint(1, 9) if rnd.random() < 0.6 else 0
            for yy in range(y, min(H, y + hh)):
                b = yy * W
                for dst, row in zip((scr.ch, scr.fg, scr.bg), src):
                    line = row[b:b + W]
                    if off:
                        line = line[-off:] + line[:-off]
                    dst[b:b + W] = line
            y += hh

    def draw_frame(self, t):
        """Everything but the effects on top. False when there is nothing to put effects on."""
        scr, th = self.scr, self.th
        bgc = th["bg"]
        if t < self.flash_until:
            bgc = mix(th["bg"], th["pri"], 0.5)
        if self.blackout(t):
            scr.clear(0)
            return False
        scr.clear(bgc)
        if scr.w < 60 or scr.h < 20:
            msg = "ENLARGE TERMINAL ▸ 60×20 MIN"
            scr.text(max(0, (scr.w - len(msg)) // 2), scr.h // 2, msg, th["pri"])
            return False
        if self.phase == "boot":
            self.draw_boot(t)
        elif self.matrix_until > t:
            self.draw_matrix(t)
        else:
            self.draw_main(t)
            if self.overlay:
                self.overlay.draw(scr, th, t)
        if self.help and self.phase == "main":
            self.help.draw(scr, th, t, self.mission)
        if self.toast and t - self.toast[0] < 1.6:
            self.pill(f" {self.toast[1]} ", th)
        if self.melt and self.phase == "main":
            self.draw_melt(t)
        return True

    def effects(self, t, crt=False):
        if t < self.glitch_until:
            self.glitch()
        if self.crt or crt:
            self.crt_fx()

    def pill(self, s, th):
        """A small message in a solid pill at the top right, over the panel border."""
        x = self.scr.w - len(s) - 3
        self.scr.put(x - 1, 1, "▐", th["pri"])
        self.scr.text(x, 1, s, th["bg"], th["pri"])
        self.scr.put(x + len(s), 1, "▌", th["pri"])

    def freeze(self, t):
        """Ctrl-P: hold the current frame, drawn without a glitch or a pill, for a clean screenshot."""
        if self.phase != "main" or self.scr.w < 60 or self.scr.h < 20:
            return
        self.glitch_until = 0
        self.toast = None
        self.draw(t)
        scr = self.scr
        self.frozen = (scr.ch[:], scr.fg[:], scr.bg[:], t)

    CRT_SCAN = 0.35    # how much darker every other row's background is
    CRT_GLOW = 0.06    # how much the theme colour lights up the rows between
    CRT_EDGE = 0.25    # how much darker the corners are

    def crt_fx(self):
        """Like an old monitor: alternate rows of the background glow and darken, and the
        corners fall off into the dark."""
        scr, th = self.scr, self.th
        W, H = scr.w, scr.h
        if self.crt_map is None or len(self.crt_map[0]) != W * H:
            fgk, bgk = [], []
            for y in range(H):
                vy = abs(2 * y / max(1, H - 1) - 1)
                for x in range(W):
                    vx = abs(2 * x / max(1, W - 1) - 1)
                    edge = max(0.0, (vx ** 4 + vy ** 4) * 0.9 - 0.1) * self.CRT_EDGE
                    k = min(9, int(edge * 10 + 0.5))
                    fgk.append(k // 2)
                    bgk.append(k * 2 + y % 2)
            self.crt_map = (fgk, bgk)
        fgk, bgk = self.crt_map
        cache = self.crt_cache
        if len(cache) > 20000:
            cache.clear()
        fg, bg, glow = scr.fg, scr.bg, th["pri"]
        for i in range(W * H):
            k = fgk[i]
            if k:
                c = fg[i]
                d = cache.get((c, k, 2))
                if d is None:
                    d = cache[(c, k, 2)] = mix(c, 0, k / 10)
                fg[i] = d
            k = bgk[i]
            c = bg[i]
            d = cache.get((c, k, glow))
            if d is None:
                odd = k & 1
                d = mix(c, glow, 0 if odd else self.CRT_GLOW)
                d = cache[(c, k, glow)] = mix(d, 0, (k >> 1) / 10 + (self.CRT_SCAN if odd else 0))
            bg[i] = d

    def draw_boot(self, t):
        scr, th = self.scr, self.th
        if t < 2.6:
            n = int(t / 2.6 * len(BOOT)) + 1
            for k, line in enumerate(BOOT[:n][-(scr.h - 2):]):
                col = th["warn"] if "WARN" in line else th["pri"] if "OK" in line else th["txt"]
                if line.startswith("[  OK  ]"):
                    scr.text(1, 1 + k, "[  ", th["txt"])
                    scr.text(4, 1 + k, "OK", th["pri"])
                    scr.text(6, 1 + k, "  ]" + line[8:], th["txt"], maxw=scr.w - 8)
                else:
                    scr.text(1, 1 + k, line, col, maxw=scr.w - 2)
            return
        self.rain.setup(scr.w, scr.h)
        self.rain.draw(scr, 0, 0, th, min(1.0, (t - 2.6) * 1.5) * 0.55)
        p = max(0.0, min(1.0, (t - 4.0) / 1.9))     # uplink progress; the lock pops at 1
        opened = p >= 1
        art = LOCK_OPEN if opened else LOCK_SHUT
        aw = max(len(r) for r in art)
        bw = 31
        x, y = (scr.w - aw) // 2, max(1, scr.h // 2 - 8)
        bx = (scr.w - bw) // 2
        scr.fill(bx - 3, y - 1, bw + 6, len(art) + 9, th["bg"])
        # glitchy on arrival, steady while locked, then shakes harder as the crack nears
        g = 0.3 if t < 3.2 else 0.04 + (0.25 * (p - 0.7) / 0.3 if 0.7 < p < 1 else 0)
        shake = R.choice([-1, 0, 1]) if 0.8 < p < 1 else 0
        pop = opened and t - (4.0 + 1.9) < 0.25
        col = th["hi"] if pop else th["pri"]
        shadow = mix(th["bg"], th["pri"], 0.35)
        for layer in (0, 1):
            for ry, row in enumerate(art):
                off = shake + (R.randint(-2, 2) if R.random() < g else 0)
                for rx, c in enumerate(row):
                    if c == " " or (layer == 0 and c == "▀"):
                        continue
                    if layer == 0:
                        scr.put(x + rx + off + 1, y + ry + 1, "▒", shadow)
                    else:
                        scr.put(x + rx + off, y + ry, c, th["acc"] if opened and ry < 5 else col)
        ty = y + len(art) + 2
        sub = "h a c k t e r m"
        scr.text((scr.w - len(sub)) // 2, ty, sub, th["dim"])
        if t > 4.0:
            lbl = "ESTABLISHING UPLINK" + "." * (int(t * 4) % 4)
            scr.text(bx, ty + 2, lbl, th["acc"])
            f = int(bw * p)
            scr.text(bx, ty + 3, "█" * f, th["pri"])
            scr.text(bx + f, ty + 3, "░" * (bw - f), th["faint"])
            if opened:
                scr.text(bx, ty + 4, "UPLINK SECURE ✓", th["hi"])
        else:
            tag = f"v{__version__} // intrusion suite"
            scr.text((scr.w - len(tag)) // 2, ty + 2, tag, th["faint"])

    def draw_matrix(self, t):
        scr, th = self.scr, self.th
        self.rain.setup(scr.w, scr.h)
        self.rain.draw(scr, 0, 0, th, 1.0)
        e = t - (self.matrix_until - self.tm["rain_len"])
        if e > 2.0:
            word = "SYSTEM OVERRIDE"
            if big_width(word) + 6 < scr.w:
                bw = big_width(word)
                x, y = (scr.w - bw) // 2, scr.h // 2 - 3
                scr.fill(x - 3, y - 2, bw + 6, 9, th["bg"])
                draw_big(scr, x, y, word, th["pri"], mix(th["bg"], th["pri"], 0.4), glitch=0.03, top=th["hi"])

    def draw_main(self, t):
        scr, th = self.scr, self.th
        W, H = scr.w, scr.h
        alarm = t < self.alarm_until and int(t * 6) % 2 == 0
        bcol = th["alert"] if alarm else th["border"]
        tcol = th["hi"] if alarm else th["pri"]
        pbg = th["panel"] if t >= self.flash_until else None

        if self.saver:
            self.draw_saver_header(t, alarm)
        else:
            self.draw_header(t, alarm)

        # panels: a tinted title chip, a detail after it and a live reading at the right
        lay = layout(W, H, *self.layout_args())
        view = self.emblem if self.red_on else self.maps[self.mi]
        spin = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"[int(t * 12) % 10]
        chip = th["alert"] if alarm else mix(th["bg"], th["pri"], 0.8)
        if self.saver:
            chip = mix(th["bg"], th["pri"], 0.08)
        name, _, place = ("ШТАБ :: КРАСНАЯ ЗВЕЗДА" if self.red_on else view.title(t)).partition(" :: ")
        cps = sum(n for kt, n in self.typed if t - kt < 2.0) / 2.0
        found = self.crack.done_t is not None
        live = "●" if int(t * 2) % 2 else "○"
        rate = 8.1 + math.sin(t * 1.3) * 0.4
        panels = (
            ("map", name, place, (f"{live} LIVE", th["pri"]), view, 1, 2),
            ("mem", "MEMORY", f"{self.mission.target} /proc/1/mem", ("rw-p", th["dim"]), self.hex, 2, 4),
            ("term", "TERMINAL", f"root@ghost {spin}",
             (f"{max(1, round(cps))} chars/s" if cps else "auto", th["acc"] if cps else th["dim"]), self.typer, 1, 3),
            ("crack", "PASSWORD CRACKER", "GPU x8",
             ("FOUND" if found else f"{rate:.2f} GH/s", th["hi"] if found else th["acc"]), self.crack, 2, 4),
            ("sys", "SYSTEMS", "", (f"LOAD {int(self.sys.load * 100)}%", th["acc"]), self.sys, 2, 4),
        )
        glow = max(0.0, 1 - (t - self.last_key) / 0.8)
        for key, title, detail, badge, part, pad, shrink in panels:
            x, y, w, h = lay[key]
            col = bcol
            if not alarm and key == "term" and glow:       # the terminal lights up while you type
                col = mix(bcol, th["acc"], 0.9 * glow)
            if not alarm and key == "crack" and found:    # and the cracker when it gets in
                col = mix(bcol, th["hi"], 0.6 if int(t * 6) % 2 else 0.2)
            full = f"{title} :: {detail}" if detail else title
            if self.saver:   # as before: plain titles that move along the border, no live readings
                scr.box(x, y, w, h, col, full, tcol, bg=pbg, toff=self.title_off(w, full), chip=chip)
            else:
                scr.box(x, y, w, h, col, title, th["bg"], bg=pbg, detail=detail, badge=badge,
                        bcol=th["dim"], chip=chip)
            lang = scr.lang
            if part is self.typer:   # the code stays as it is
                scr.lang = None
            part.draw(scr, x + pad, y + 1, w - shrink, h - 2, th, t)
            scr.lang = lang

        # footer: key caps, or the activity log when hints are hidden
        fb = th["bg"] if self.saver else mix(th["bg"], th["pri"], 0.07)
        scr.fill(0, H - 1, W, 1, fb)
        show_hints = self.hints and (self.hint_until is None or t < self.hint_until)
        if show_hints:
            cap = mix(th["bg"], th["pri"], 0.24)
            ends = [("F12", "help"), ("Esc Esc", "quit")]
            stop = W - sum(len(k) + len(w) + 5 for k, w in ends)
            cx = 1
            for key, what in FOOTER_KEYS:
                if cx + len(key) + len(what) + 5 > stop:
                    break
                cx = keycap(scr, cx, H - 1, key, th, cap)
                cx = scr.text(cx + 1, H - 1, what, th["dim"], fb) + 2
            cx = stop
            for key, what in ends:
                cx = keycap(scr, cx, H - 1, key, th, mix(th["bg"], th["pri"], 0.45))
                cx = scr.text(cx + 1, H - 1, what, th["txt"], fb) + 2
        else:
            k = int(t / 2.5)
            cx = 1
            for i in range(4):
                msg = FOOTER_MSGS[(k + i) % len(FOOTER_MSGS)]
                tag, rest = msg[:3], msg[3:]
                tc = {"[+]": th["pri"], "[!]": th["warn"]}.get(tag, th["acc"])
                cx = scr.text(cx, H - 1, tag, tc if i == 0 else th["dim"], fb, maxw=W - 1 - cx)
                cx = scr.text(cx, H - 1, rest, th["txt"] if i == 0 else th["faint"], fb, maxw=W - 1 - cx) + 3

    def draw_header(self, t, alarm):
        """Logo, the mission and its stages, the link and the clock."""
        scr, th = self.scr, self.th
        W = scr.w
        hb = mix(th["bg"], th["pri"], 0.1)
        scr.fill(0, 0, W, 1, hb)
        scr.put(0, 0, "▐", th["alert"] if alarm else th["pri"], hb)
        cx = scr.text(1, 0, " HACKTERM ", th["bg"], th["alert"] if alarm else th["pri"])
        scr.put(cx, 0, "▌", th["alert"] if alarm else th["pri"], hb)
        left = scr.text(cx + 2, 0, f"v{__version__}", th["dim"], hb) + 3
        clock = time.strftime("%Y-%m-%d %H:%M:%S")
        right = W - len(clock) - 1
        scr.text(right, 0, clock, th["hi"], hb)
        dot = "●" if int(t * 2) % 2 else "○"
        link = f"{dot} 7 HOPS"
        if right - left > 80:
            right -= scr.cells(link) + 4
            end = scr.text(right + 1, 0, link, th["pri"], hb)
            scr.text(end + 1, 0, "│", th["faint"], hb)
        room = right - left - 2
        if alarm or t < self.alarm_until:
            mid = "!! INTRUSION COUNTERMEASURES ACTIVE !!"
            if len(mid) <= room:
                scr.text(left + (room - len(mid)) // 2, 0, mid, th["alert"] if int(t * 6) % 2 else th["hi"], hb)
            return
        m = self.mission
        target = m.target if len(m.target) <= 24 else m.target[:23] + "…"
        op = [(f"OP {m.codename}", th["acc"]), (" ▸ ", th["dim"]), (target, th["hi"])]
        stages = []
        for k, name in enumerate(STAGES):
            name = scr.tr(name)
            if k:
                stages.append((" ━ ", th["pri"] if k <= int(m.p) else th["dim"]))
            if k < int(m.p) or m.done:
                stages.append((name, th["pri"]))
            elif k == m.stage:
                f = int(len(name) * (m.p - k))
                stages.append((name[:f], th["warn"]))
                stages.append((name[f:], mix(th["dim"], th["warn"], 0.35)))
            else:
                stages.append((name, th["dim"]))
        if m.done:
            stages.append(("  ✓", th["hi"]))
        bar = int(10 * m.p / len(STAGES))
        compact = [(scr.tr(STAGES[m.stage]) + " ", th["warn"]), ("━" * bar, th["pri"]), ("━" * (10 - bar), th["faint"]),
                   (f" {m.stage + 1}/{len(STAGES)}", th["dim"])]

        def width(parts):
            return sum(scr.cells(p) for p, _ in parts)
        for parts in (op + [("   ", None)] + stages, stages, op + [("  ", None)] + compact, compact):
            if width(parts) <= room:
                cx = left + (room - width(parts)) // 2
                for text, col in parts:
                    cx = scr.text(cx, 0, text, col or hb, hb)
                break

    def draw_saver_header(self, t, alarm):
        """The screensaver's header, unchanged: no tinted bar, and the name and clock swap sides
        with the layout."""
        scr, th = self.scr, self.th
        W = scr.w
        hb = th["bg"]
        scr.fill(0, 0, W, 1, hb)
        swap = self.layout_args()[0] & 1
        name_w = len(f"▓▒░ HACKTERM v{__version__} ░▒▓")
        cx = scr.text(W - name_w - 1 if swap else 1, 0, "▓▒░ ", th["pri"], hb)
        cx = scr.text(cx, 0, "HACKTERM", th["hi"], hb)
        cx = scr.text(cx, 0, f" v{__version__} ░▒▓", th["pri"], hb)
        cx = name_w + 1
        if alarm or t < self.alarm_until:
            mid = "!! INTRUSION COUNTERMEASURES ACTIVE !!"
            mcol = th["alert"] if int(t * 6) % 2 else th["hi"]
        else:
            dot = "●" if int(t * 2) % 2 else "○"
            mid = f"UPLINK {dot} SECURE   PROXIES 7   ENC AES-256-GCM   NODE 10.13.37.42"
            mcol = th["txt"]
        clock = time.strftime("%Y-%m-%d %H:%M:%S")
        if len(mid) + cx + len(clock) + 6 < W:
            scr.text((W - len(mid)) // 2, 0, mid, mcol, hb)
        scr.text(1 if swap else W - len(clock) - 1, 0, clock, th["hi"], hb)

    def glitch(self):
        scr = self.scr
        W, H = scr.w, scr.h
        for _ in range(R.randint(2, 5)):
            y0 = R.randrange(H)
            hh = R.randint(1, 3)
            off = R.choice([-1, 1]) * R.randint(1, 8)
            for y in range(y0, min(H, y0 + hh)):
                b = y * W
                rc, rf, rb = scr.ch[b:b + W], scr.fg[b:b + W], scr.bg[b:b + W]
                scr.ch[b:b + W] = rc[-off:] + rc[:-off]
                scr.fg[b:b + W] = rf[-off:] + rf[:-off]
                scr.bg[b:b + W] = rb[-off:] + rb[:-off]

    MELT_DUR = 2.4

    def start_melt(self, t):
        cols = [(R.uniform(0.55, 1.0), R.uniform(0, 6.3)) for _ in range(400)]
        self.melt = (t, R.randrange(4), cols)

    def draw_melt(self, t):
        """Drip one corner of the screen downwards, like hot wax, then let it snap back."""
        scr, th = self.scr, self.th
        W, H = scr.w, scr.h - 1          # leave the footer alone
        t0, corner, cols = self.melt
        e = min(1.0, (t - t0) / (self.MELT_DUR * 0.85))
        p = e * e * (3 - 2 * e) * e      # slow start, sags faster as it goes
        rw, rh = int(W * 0.3), int(H * 0.45)
        right, bottom = corner & 1, corner & 2
        for i in range(rw):
            d = 1 - i / rw               # 1 at the screen edge, 0 at the inner edge
            amp, ph = cols[i % len(cols)]
            x = W - 1 - i if right else i
            colh = max(1, int(rh * d ** 0.7))          # rounded corner region
            o = int(rh * 0.7 * d ** 1.4 * amp * p * (0.85 + 0.15 * math.sin(ph + t * 3)))
            if o <= 0:
                continue
            y0 = H - colh if bottom else 0
            col = [(scr.ch[y * scr.w + x], scr.fg[y * scr.w + x], scr.bg[y * scr.w + x])
                   for y in range(y0, y0 + colh)]
            # trail colour: the first visible glyph in the column, faded
            src = next((c for c in col if c[0] != " "), col[0])
            for y in range(y0, min(H, y0 + colh + o)):
                k = y - y0 - o
                if k >= 0:
                    c, f, b = col[k]
                    if y - y0 >= colh:   # sliding past the region's lower edge
                        f = mix(f, th["bg"], min(0.8, (y - y0 - colh) / max(1, o)))
                else:                    # what's left behind: dark, with the odd drip line
                    fade = 0.35 + 0.5 * (1 - (y - y0) / o)
                    c = ("╎" if (y - y0) % 3 else "│") if ph > 4.2 else " "
                    f, b = mix(src[1] or th["dim"], th["bg"], fade), th["bg"]
                scr.put(x, y, c, f, b)

    # ── main loop
    def run(self):
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        out = sys.stdout
        signal.signal(signal.SIGWINCH, lambda *_: setattr(self, "resized", True))

        def stop(signum, _frame):   # kill, closed window: leave the terminal usable
            raise SystemExit(128 + signum)

        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGHUP, stop)
        try:
            tty.setraw(fd)
            out.write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[2J")
            out.flush()
            last = time.monotonic()
            while True:
                now = time.monotonic()
                t = now - self.t0
                dt = min(0.1, now - last)
                last = now
                if self.resized:
                    self.resized = False
                    sz = os.get_terminal_size(sys.stdout.fileno())
                    self.resize(sz.columns, sz.lines)
                    os.write(sys.stdout.fileno(), b"\x1b[0m\x1b[2J")
                self.update(dt, t)
                self.draw(t)
                self.scr.render()
                deadline = now + 1 / FPS
                while True:
                    left = deadline - time.monotonic()
                    if left <= 0:
                        break
                    try:
                        r, _, _ = select.select([fd], [], [], left)
                    except InterruptedError:
                        break
                    if r:
                        data = os.read(fd, 4096).decode("utf-8", "ignore")
                        for k in parse_keys(data):
                            self.on_key(k, time.monotonic() - self.t0)
        except KeyboardInterrupt:
            pass
        finally:
            signal.signal(signal.SIGTERM, signal.SIG_IGN)   # don't get cut off while restoring
            signal.signal(signal.SIGHUP, signal.SIG_IGN)
            try:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
            except (termios.error, OSError):   # the terminal may already be gone
                pass
            try:
                out.write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
                out.flush()
            except OSError:
                pass


def _bounded(conv, lo, hi):
    """argparse type: convert with conv and reject values outside lo..hi."""
    def check(text):
        try:
            v = conv(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"invalid number: {text!r}")
        if not lo <= v <= hi:
            raise argparse.ArgumentTypeError(f"must be from {lo:g} to {hi:g}, got {text}")
        return v
    return check


def _theme(text):
    """argparse type: a theme number 0-4, or a theme's name. Returns the number (see THEME_NAMES)."""
    name = text.strip().lower().replace(" ", "").replace("-", "")
    if name in THEME_NAMES:
        return THEME_NAMES.index(name)
    return _bounded(int, 0, len(THEMES))(text)


def _target(text):
    """argparse type: a target name that's safe to print and fits in the header."""
    if not text or len(text) > 32 or not all(" " <= c <= "~" for c in text) or not text.strip():
        raise argparse.ArgumentTypeError("must be 1 to 32 letters, digits, spaces or punctuation")
    return text.strip()


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="hackterm", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version", version=f"hackterm {__version__}",
                   help="print the version and exit")
    p.add_argument("--no-boot", action="store_true", help="skip the boot sequence")
    p.add_argument("--theme", type=_theme, metavar="N",
                   help="start on theme N: 0 phosphor, 1 amber, 2 cyber, 3 red team, 4 Omarchy (if you use it); "
                        "or by name: " + ", ".join(THEME_NAMES))
    p.add_argument("--map", type=_bounded(int, 0, 3), metavar="N",
                   help="start on map N: 0 globe, 1 network, 2 radar, 3 traceroute")
    p.add_argument("--speed", type=_bounded(float, 0.25, 2.0), metavar="X",
                   help="panel animation speed, 0.25-2 (default 0.6)")
    p.add_argument("--chars", type=_bounded(int, 1, 20), metavar="N",
                   help="most characters typed per keypress, 1-20 (default 2)")
    p.add_argument("--target", type=_target, metavar="NAME",
                   help="the target of every mission, shown on screen (up to 32 letters, digits and "
                        "punctuation)")
    p.add_argument("--crt", action="store_true", help="start with CRT scanlines on (Ctrl-R toggles them)")
    saver = p.add_mutually_exclusive_group()
    saver.add_argument("--screensaver", action="store_true",
                       help="run by itself, made to reduce burn-in risk; any key quits")
    saver.add_argument("--screensavepreview", action="store_true",
                       help="the screensaver with everything sped up to fit in a minute")
    args = p.parse_args(argv)
    if args.theme == len(THEMES) and omarchy_theme() is None:
        p.error(f"argument --theme: theme {len(THEMES)} is the Omarchy theme, and no Omarchy theme was found")
    return args


def main(argv=None):
    args = parse_args(argv)
    if not sys.stdin.isatty():
        print("hackterm needs an interactive terminal", file=sys.stderr)
        sys.exit(1)
    app = App(boot=not args.no_boot, target=args.target)
    if args.screensaver or args.screensavepreview:
        app.start_saver(preview=args.screensavepreview)
    if args.theme is not None:
        app.ti = app.theme_index(args.theme)
    app.crt = args.crt
    if args.map is not None:
        app.mi = args.map
    if args.speed is not None:
        app.speed = args.speed
    if args.chars is not None:
        app.chars = args.chars
    app.run()

if __name__ == "__main__":
    main()
