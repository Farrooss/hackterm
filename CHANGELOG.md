# Changelog

## [Unreleased] — The Facelift

### Changed

- A new look: rounded panels with their names in solid tabs, a live reading at the right of each
  panel (typing speed, cracking rate, load), thin smooth progress bars, section rules in SYSTEMS,
  tinted port-scan states, and big banners that fade from bright to the theme colour.
- The header shows the HACKTERM logo, the current mission and its stages, the link and the clock.
- The footer shows the keys as key caps, with help and quit always at the right.
- The terminal panel lights up while you type, and the cracker's panel flashes when it finds the password.
- The cracker's progress no longer reads 100.1% when it finds a password.
- The screensaver keeps its header and its moving titles, and gets the rounded panels.

### Added

- Missions: the header follows an operation through recon, breach, escalate, exfil and cover.
  Typing and cracked passwords move it along, and it ends with MISSION COMPLETE.
- `--target NAME` makes NAME the target of every mission.
- `F12` opens a help card with every key, the mission's progress and the main options.
- `Ctrl-P` freezes the frame for a clean screenshot. Any key carries on.
- `Ctrl-R` and `--crt` turn on CRT scanlines and darker corners.
- Two themes, synthwave and ghost, chosen by name (`--theme synthwave`) or with `F4`.
  `--theme` now takes any theme's name; the numbers 0 to 4 mean what they did.
- `Ctrl-F` glitches the screen into Chinese for a second: it tears in, holds, and tears back.
  It is also one of the random events, and the screensaver does it every few minutes.
  The code and the memory dump stay as they are. It needs a font with Chinese characters.
- Double-width characters are drawn properly, two cells each.

## [0.0.6] - 2026-12-01

hackterm now tells you when you get an option wrong, and it has a man page.

### Changed

- Options are now checked, not silently ignored. A misspelled or unknown option (`--sped`), a missing or non-numeric value (`--speed abc`), or a value out of range (`--speed 3`, `--map 4`) prints the usage and an error and exits with status 2, instead of starting with the defaults. If a script or keybinding of yours passes a bad option, it will now fail instead of starting hackterm.
- `--speed` accepts 0.25 to 2, as the help and README always said, and the same range as `F7`/`F8`. It used to quietly clamp anything from 0.1 to 4.
- `--theme 4` (the Omarchy theme) is an error when no Omarchy theme is found; it used to fall back to theme 0. Other out-of-range themes are errors too instead of wrapping around.
- `--screensaver` and `--screensavepreview` can't be used together.
- `--help` is generated from the options themselves, so it can't drift from what the code accepts, and now shows every range.
- The README is shorter and easier to follow.

### Added

- A man page: `man hackterm` works after installing the `.deb`, `.rpm`, `.apk` or Arch package, or with Homebrew.

## [0.0.5] - 2026-12-01

### Fixed

- Closing the terminal window or killing hackterm (`kill`, SIGTERM, SIGHUP) no longer leaves your terminal broken. It now restores the terminal on the way out, the same as quitting with `Esc Esc`.
- The trace overlay and the scrolling code no longer show real IP addresses. They use addresses reserved for documentation (RFC 5737), which never belong to anyone.

### Changed

- The screensaver no longer claims to be "safe for OLED screens". It reduces the risk of burn-in by keeping the picture moving, but it can't remove it, so keep your screen's own protection on.

### Removed

- `tools/burnin_check.py`, the contributor script that simulated the screensaver.

## [0.0.4] - 2026-11-28 — The Saver

hackterm can now be your screensaver.

### Added

- `hackterm --screensaver` runs by itself and quits on any key. It's made to be left on, even on an OLED screen, so no part of the picture stays in one place for long:
  - the picture moves by one cell every 20 seconds
  - every 4 minutes the panels swap sides and change size
  - panel titles move along their borders, the borders are dimmer, and the background is near-black, even with a light theme
  - the map changes every 90 seconds, matrix rain takes over every 8 to 12 minutes, and the screen goes black for 2.5 seconds every 15 minutes

  It works with `--theme`, `--map`, `--speed` and `--no-boot`.
- `hackterm --screensavepreview` shows everything the screensaver does in about a minute, so you can see it without waiting.

## [0.0.3] - 2026-11-26

### Changed

- The standalone binaries are less than half the size: about 9 MB instead of 21 MB.

### Added

- Homebrew tap: `brew install farrooss/tap/hackterm` (Linux and macOS).

## [0.0.2] - 2026-11-26

### Added

- `F10` melts a corner of the screen like hot wax, then snaps it back. It also happens by itself every few minutes.
- Packages for every major distro, built for each release: `.deb` (Debian, Ubuntu), `.rpm` (Fedora, openSUSE), `.apk` (Alpine) and Arch.
- Standalone binaries for x86_64 and aarch64 Linux that don't need Python.
- Install with `uv tool install` or `pipx install`.
- Homebrew formula, and an AUR package ready for when AUR registration reopens.

## [0.0.1] - 2026-11-26

First release.
