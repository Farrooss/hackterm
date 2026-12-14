"""hackterm tests. Standard library only, so they run on every supported Python.

  python -m unittest discover -s tests -v       run them
  python tests/test_hackterm.py --update        rewrite tests/golden.json after a change
                                                that is meant to change what's on screen

The golden test renders frames with a fixed seed and a fake clock and compares a hash of
every cell (glyph and colours) with tests/golden.json. A failure there means the picture
changed: if that was the point of your change, run --update and commit the new file.
"""
import hashlib
import importlib.util
import json
import os
import pty
import re
import select
import signal
import subprocess
import sys
import tempfile
import termios
import threading
import time
import unittest
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCRIPT = os.path.join(ROOT, "hackterm.py")
GOLDEN = os.path.join(HERE, "golden.json")

# No Omarchy theme from the machine running the tests: the theme list must be the same everywhere.
os.environ["HOME"] = tempfile.mkdtemp(prefix="hackterm-test-home-")

spec = importlib.util.spec_from_file_location("hackterm", SCRIPT)
hk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hk)

CLOCK = {"t": 0.0}
_strftime = time.strftime
hk.time.strftime = lambda fmt, *a: _strftime(fmt, time.gmtime(1_800_000_000 + CLOCK["t"]))

# (name, size, seconds to run, keys pressed on the way, app setup). One key every 0.3 s,
# so all of KEYS lands within the 12-second scenes.
KEYS = ["TYPE"] * 20 + ["TAB", "F1", "F3", "F9", "F10", "BTAB", "F2", "F4", "F5", "F6", "F7", "F8"]
SCENES = {
    "boot-160x45": ((160, 45), 3.0, [], {}),
    "main-160x45": ((160, 45), 12.0, KEYS, {"boot": False}),
    "main-80x24": ((80, 24), 12.0, KEYS, {"boot": False}),
    "amber-radar": ((120, 40), 8.0, ["TYPE"] * 10, {"boot": False, "ti": 1, "mi": 2}),
    "too-small-40x10": ((40, 10), 2.0, [], {"boot": False}),
    # help card, freeze frame, CRT, a named theme (4 is synthwave when there's no Omarchy) and --target
    "extras-120x40": ((120, 40), 9.0, ["TYPE"] * 8 + ["F12", "F12", "TYPE", "FREEZE", "TYPE", "TYPE", "CRT"],
                      {"boot": False, "ti": 4, "target": "megacorp"}),
    "saver-160x45": ((160, 45), 60.0, [], {"saver": True}),
    "saverpreview-120x40": ((120, 40), 70.0, [], {"saver": "preview"}),
}


# The header shows the version. Frames are drawn with this fixed one, so bumping the version
# for a release doesn't change them.
FRAME_VERSION = "0.0.5"


def run_scene(size, seconds, keys, setup, seed=1, every=0.1):
    """Run a scene headlessly and return the sha256 of every frame drawn, in one digest."""
    real_version, hk.__version__ = hk.__version__, FRAME_VERSION
    try:
        return _run_scene(size, seconds, keys, setup, seed, every)
    finally:
        hk.__version__ = real_version


def _run_scene(size, seconds, keys, setup, seed, every):
    hk.R.seed(seed)
    CLOCK["t"] = 0.0
    app = hk.App(boot=setup.get("boot", True), target=setup.get("target"))
    app.crt = setup.get("crt", False)
    if setup.get("saver"):
        app.start_saver(preview=setup["saver"] == "preview")
    app.ti = setup.get("ti", app.ti)
    app.mi = setup.get("mi", app.mi)
    app.resize(*size)
    h = hashlib.sha256()
    t, step, k = 0.0, 0, 0
    while t < seconds:
        CLOCK["t"] = t
        if keys and step % 3 == 0 and k < len(keys):
            app.on_key(keys[k], t)
            k += 1
        app.update(every, t)
        app.draw(t)
        if step % 5 == 0:
            ch, fg, bg = app.scr.compose()
            h.update("".join(ch).encode())
            h.update(repr((fg, bg)).encode())
        t = round(t + every, 6)
        step += 1
    return h.hexdigest()


def all_hashes():
    return {name: run_scene(*args) for name, args in SCENES.items()}


class Frames(unittest.TestCase):
    def test_golden(self):
        with open(GOLDEN) as f:
            want = json.load(f)
        got = all_hashes()
        self.assertEqual(sorted(got), sorted(want), "scene list changed: run tests/test_hackterm.py --update")
        bad = [n for n in got if got[n] != want[n]]
        self.assertFalse(bad, f"frames changed for {bad}. If that's intended, run "
                              "`python tests/test_hackterm.py --update` and commit tests/golden.json")

    def test_same_seed_same_frames(self):
        args = SCENES["main-80x24"]
        self.assertEqual(run_scene(*args, seed=7), run_scene(*args, seed=7))

    def test_every_theme_and_map_draws(self):
        app = hk.App(boot=False)
        for ti in range(len(app.themes)):
            for mi in range(len(app.maps)):
                for saver in (False, True):
                    with self.subTest(theme=ti, map=mi, saver=saver):
                        keys = [] if saver else ["TYPE", "F1", "F10"]   # any key quits the saver
                        run_scene((100, 30), 3.0, keys, {"boot": False, "ti": ti, "mi": mi, "saver": saver})

    def test_any_key_quits_the_saver(self):
        app = hk.App(boot=False)
        app.start_saver()
        app.resize(100, 30)
        with self.assertRaises(SystemExit):
            app.on_key("TYPE", 1.0)

    def test_odd_sizes_draw(self):
        for size in [(1, 1), (59, 19), (60, 20), (61, 21), (300, 90)]:
            with self.subTest(size=size):
                run_scene(size, 2.0, ["TYPE", "F9"], {"boot": False})


class Keys(unittest.TestCase):
    def test_parse_keys(self):
        self.assertEqual(hk.parse_keys("ab\t\x1b[Z\x1bOP\x1b[21~\x03"),
                         ["TYPE", "TYPE", "TAB", "BTAB", "F1", "F10", "QUIT"])
        self.assertEqual(hk.parse_keys("\x1b"), ["ESC"])
        self.assertEqual(hk.parse_keys("\x1b[24~\x10\x12x"), ["F12", "FREEZE", "CRT", "TYPE"])
        self.assertEqual(hk.parse_keys("\x06"), ["ZH"])


class Features(unittest.TestCase):
    def app(self, **kw):
        hk.R.seed(3)
        app = hk.App(boot=False, **kw)
        app.resize(120, 40)
        return app

    def test_help_card_opens_and_any_key_closes_it(self):
        app = self.app()
        app.on_key("F12", 1.0)
        self.assertIsNotNone(app.help)
        app.update(0.1, 1.1)
        app.draw(1.1)
        self.assertIn("FIELD MANUAL", "".join(app.scr.ch))
        pos = app.typer.pos
        app.on_key("TYPE", 1.2)            # closes the card, types nothing
        self.assertIsNone(app.help)
        self.assertEqual(app.typer.pos, pos)
        app.on_key("F12", 1.3)
        app.on_key("ESC", 1.4)             # Esc closes it and doesn't count towards Esc Esc
        app.on_key("ESC", 1.5)
        with self.assertRaises(SystemExit):
            app.on_key("ESC", 1.6)

    def test_ctrl_f_glitches_into_chinese_for_a_second(self):
        app = self.app()
        for k in range(30):
            app.on_key("TYPE", k / 10)
            app.update(0.1, k / 10)
        pos = app.typer.pos
        app.on_key("ZH", 3.0)
        self.assertEqual(app.typer.pos, pos)          # Ctrl-F types nothing
        for t, chinese in ((3.05, True), (3.5, True), (3.95, True), (4.1, False)):
            app.update(0.05, t)
            app.draw(t)
            text = "".join(app.scr.ch)
            self.assertEqual("" in app.scr.ch, chinese, t)   # tearing in, held, tearing back, gone
            if t == 3.5:
                self.assertIn("终端", text)
                self.assertIn("密码破解", text)
            self.assertIn("#include", text)            # the code stays as it is
            ch, w = app.scr.ch, app.scr.w
            for i, c in enumerate(ch):                 # every double-width character has its right half
                if hk.WIDE_CH.match(c):
                    self.assertEqual(ch[i + 1] if i % w < w - 1 else None, "", (t, i, c))
                if c == "":
                    self.assertTrue(i % w and hk.WIDE_CH.match(ch[i - 1]), (t, i))

    def test_ctrl_e_sets_off_a_soviet_red_alert_for_two_seconds(self):
        self.assertEqual(hk.parse_keys("\x05"), ["RED"])
        app = self.app()
        for k in range(30):
            app.on_key("TYPE", k / 10)
            app.update(0.1, k / 10)
        pos = app.typer.pos
        normal_bg = app.th["bg"]
        app.on_key("RED", 3.0)
        self.assertEqual(app.typer.pos, pos)          # Ctrl-E types nothing
        for t, red in ((3.5, True), (4.0, True), (4.8, True), (5.1, False)):   # past the tears
            app.update(0.05, t)
            app.draw(t)
            text = "".join(app.scr.ch)
            self.assertEqual("ТРЕВОГА" in text.replace("█", "") or "ТЕРМИНАЛ" in text, red, t)
            self.assertIn("#include", text)            # the code stays as it is
            if red:
                self.assertIn("КРАСНАЯ ТРЕВОГА", text)
                self.assertNotIn(normal_bg, app.scr.bg)   # all of it turns red
            else:
                self.assertIn("TERMINAL", text)
        self.assertEqual(app.th["bg"], normal_bg)       # and the theme is back

    def test_wide_characters_render_to_the_terminal_width(self):
        app = self.app()
        app.on_key("ZH", 1.0)
        app.update(0.1, 1.5)
        app.draw(1.5)
        sent = []

        def write(fd, data):
            sent.append(data)
            return len(data)
        with unittest.mock.patch.object(hk.os, "write", write), \
                unittest.mock.patch.object(hk.sys.stdout, "fileno", lambda: 1):
            app.scr.render()
        out = b"".join(sent).decode()
        rows = {}
        for m in re.finditer(r"\x1b\[(\d+);(\d+)H((?:\x1b\[[0-9;]*m|[^\x1b])*)", out):
            y, x = int(m.group(1)), int(m.group(2))
            text = re.sub(r"\x1b\[[0-9;]*m", "", m.group(3))
            width = sum(2 if hk.WIDE_CH.match(c) else 1 for c in text)
            rows[y] = max(rows.get(y, 0), x - 1 + width)
        self.assertEqual(set(rows.values()), {120})

    def test_chinese_glitch_is_a_random_event_and_in_the_screensaver(self):
        app = self.app()
        app.start_saver(preview=True)
        t = 0.0
        while app.zh_at < 0 and t < 60:
            app.update(0.1, t)
            t = round(t + 0.1, 6)
        self.assertGreater(app.zh_at, 0)
        app = self.app()
        hk.R.seed(1)
        seen = set()
        for k in range(400):                       # the random events now include it
            app.next_event = app.last_popup = -999
            app.overlay = None
            app.zh_at = app.red_at = -99
            app.update(0.1, 1000.0 + k * 200)
            seen.add("zh" if app.zh_at > 0 else "red" if app.red_at > 0 else type(app.overlay).__name__)
        self.assertIn("zh", seen)
        self.assertIn("red", seen)                 # and the Soviet red alert

    def test_freeze_holds_the_frame(self):
        app = self.app()
        for k in range(10):
            app.update(0.1, k / 10)
            app.draw(k / 10)
        app.on_key("FREEZE", 1.0)
        held = list(app.frozen[0])
        for k in range(20):
            app.update(0.1, 1.0 + k / 10)
            app.draw(1.0 + k / 10)
        self.assertEqual(app.scr.ch, held, "the frame moved while frozen")
        app.on_key("TYPE", 3.0)
        self.assertIsNone(app.frozen)
        app.on_key("FREEZE", 3.1)
        app.resize(100, 30)                # a resize lets go too
        self.assertIsNone(app.frozen)

    def test_mission_completes_and_starts_again(self):
        app = self.app(target="megacorp")
        self.assertEqual(app.mission.target, "megacorp")
        self.assertTrue(app.crack.target.endswith("@megacorp"))
        app.mission.p = len(hk.STAGES) - 0.001
        for _ in range(5):
            app.on_key("TYPE", 1.0)
        app.update(0.1, 1.0)
        self.assertEqual(app.overlay.big, "MISSION COMPLETE")
        self.assertIn("megacorp", app.overlay.sub)
        self.assertEqual((app.mission.n, app.mission.p, app.mission.target), (2, 0.0, "megacorp"))

    def test_named_themes(self):
        app = self.app()
        self.assertEqual(app.themes[app.theme_index(hk.THEME_NAMES.index("synthwave"))]["name"], "SYNTHWAVE")
        self.assertEqual(app.themes[app.theme_index(hk.THEME_NAMES.index("ghost"))]["name"], "GHOST")
        self.assertEqual(app.themes[app.theme_index(1)]["name"], "AMBER")

    def test_crt_draws_at_every_size(self):
        for size in [(60, 20), (80, 24), (200, 60)]:
            with self.subTest(size=size):
                run_scene(size, 1.0, ["TYPE"], {"boot": False, "crt": True})


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, timeout=30)

    def test_version(self):
        r = self.run_cli("--version")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), f"hackterm {hk.__version__}")

    def test_help(self):
        r = self.run_cli("--help")
        self.assertEqual(r.returncode, 0)
        for flag in ("--no-boot", "--theme", "--map", "--speed", "--chars", "--screensaver"):
            self.assertIn(flag, r.stdout)

    def test_help_matches_the_limits(self):
        out = " ".join(self.run_cli("--help").stdout.split())
        for text in ("--speed X", "0.25-2", "--chars N", "1-20", "--screensavepreview", "4 Omarchy"):
            self.assertIn(text, out)

    def test_bad_options_are_errors(self):
        for args in (["--bogus"], ["--sped", "1"], ["--speed"], ["--speed", "abc"], ["--speed", "3"],
                     ["--speed", "0.1"], ["--chars", "0"], ["--chars", "21"], ["--chars", "1.5"],
                     ["--map", "4"], ["--map", "-1"], ["--theme", "5"], ["--theme", "x"], ["--theme", "nope"],
                     ["--target", ""], ["--target", " "], ["--target", "x" * 33], ["--target", "a\x1bb"],
                     ["--screensaver", "--screensavepreview"], ["extra"]):
            with self.subTest(args=args):
                r = self.run_cli(*args)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertIn("usage: hackterm", r.stderr)
                self.assertIn("error:", r.stderr)
                self.assertEqual(r.stdout, "")

    def test_good_options_parse(self):
        a = hk.parse_args(["--no-boot", "--theme", "1", "--map", "3", "--speed", "0.25", "--chars", "20"])
        self.assertEqual((a.no_boot, a.theme, a.map, a.speed, a.chars), (True, 1, 3, 0.25, 20))
        a = hk.parse_args(["--speed=2", "--chars=1", "--screensavepreview"])
        self.assertEqual((a.speed, a.chars, a.screensavepreview, a.screensaver), (2.0, 1, True, False))
        a = hk.parse_args([])
        self.assertEqual((a.no_boot, a.theme, a.map, a.speed, a.chars, a.screensaver), (False,) + (None,) * 4 + (False,))
        self.assertEqual((a.target, a.crt), (None, False))
        a = hk.parse_args(["--theme", "synthwave", "--target", "Megacorp HQ", "--crt"])
        self.assertEqual((a.theme, a.target, a.crt), (5, "Megacorp HQ", True))
        self.assertEqual(hk.parse_args(["--theme", "Red-Team"]).theme, 3)

    def test_omarchy_theme_needs_omarchy(self):
        orig = hk.omarchy_theme
        try:
            hk.omarchy_theme = lambda: None
            with self.assertRaises(SystemExit), open(os.devnull, "w") as null:
                err, sys.stderr = sys.stderr, null
                try:
                    hk.parse_args(["--theme", "4"])
                finally:
                    sys.stderr = err
            hk.omarchy_theme = lambda: hk.THEMES[0]
            self.assertEqual(hk.parse_args(["--theme", "4"]).theme, 4)
        finally:
            hk.omarchy_theme = orig

    def test_man_page_matches_the_options(self):
        with open(os.path.join(ROOT, "hackterm.1"), encoding="utf-8") as f:
            man = f.read().replace("\\-", "-")
        options = set(re.findall(r"(?<![\w-])--[a-z][a-z-]*", self.run_cli("--help").stdout))
        self.assertIn("--screensavepreview", options)
        for opt in sorted(options):
            with self.subTest(option=opt):
                self.assertRegex(man, r"(?<![\w-])" + re.escape(opt) + r"(?![\w-])")
        th = re.search(r"^\.TH .*$", man, re.M).group()
        self.assertIn(f'"hackterm {hk.__version__}"', th, "run packaging/release.sh bump")

    def test_needs_a_terminal(self):
        r = subprocess.run([sys.executable, SCRIPT], stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=30)
        self.assertEqual(r.returncode, 1)
        self.assertIn("interactive terminal", r.stderr)


class Terminal(unittest.TestCase):
    """Run hackterm on a real pseudo-terminal and check it gives the terminal back."""

    def start(self, *args):
        master, slave = pty.openpty()
        os.set_blocking(master, True)
        self.before = termios.tcgetattr(slave)
        proc = subprocess.Popen([sys.executable, SCRIPT, "--no-boot", *args], stdin=slave, stdout=slave,
                                stderr=slave, close_fds=True)
        out = bytearray()

        def drain():   # keep reading, or hackterm blocks once the pty buffer is full
            while True:
                try:
                    r, _, _ = select.select([master], [], [], 0.2)
                    if r:
                        data = os.read(master, 65536)
                        if not data:
                            return
                        out.extend(data)
                    elif proc.poll() is not None:
                        return
                except OSError:
                    return

        th = threading.Thread(target=drain, daemon=True)
        th.start()
        deadline = time.monotonic() + 15
        while b"\x1b[?1049h" not in out and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(0.5)
        self.assertIsNone(proc.poll(), "hackterm quit by itself")
        return master, slave, proc, out, th

    def finish(self, master, slave, proc, out, th):
        code = proc.wait(timeout=10)
        th.join(timeout=5)
        after = termios.tcgetattr(slave)
        os.close(master)
        os.close(slave)
        return code, bytes(out), after

    def check_restored(self, out, after):
        self.assertEqual(after, self.before, "terminal settings were not restored")
        self.assertTrue(out.rstrip(b"\r\n").endswith(b"\x1b[?1049l"), "alternate screen was not left")
        self.assertIn(b"\x1b[?25h", out[-64:], "cursor was not shown again")

    def test_signals_restore_the_terminal(self):
        for sig in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signal=sig.name):
                m, s, proc, out, th = self.start()
                proc.send_signal(sig)
                code, out, after = self.finish(m, s, proc, out, th)
                self.assertEqual(code, 128 + sig)
                self.check_restored(out, after)

    def test_esc_esc_quits(self):
        m, s, proc, out, th = self.start()
        os.write(m, b"hello")
        time.sleep(0.3)
        os.write(m, b"\x1b")
        time.sleep(0.15)
        os.write(m, b"\x1b")
        code, out, after = self.finish(m, s, proc, out, th)
        self.assertEqual(code, 0)
        self.check_restored(out, after)

    def test_screensaver_quits_on_any_key(self):
        m, s, proc, out, th = self.start("--screensaver")
        os.write(m, b"x")
        code, out, after = self.finish(m, s, proc, out, th)
        self.assertEqual(code, 0)
        self.check_restored(out, after)


if __name__ == "__main__":
    if "--update" in sys.argv:
        with open(GOLDEN, "w") as f:
            json.dump(all_hashes(), f, indent=2, sort_keys=True)
            f.write("\n")
        print(f"wrote {GOLDEN}")
    else:
        unittest.main()
