<div align="center">

# hackterm

**A cinematic fake-hacking console for your terminal.**
Mash the keyboard and look like you're breaching a mainframe, the way they do in the movies.

[![CI](https://img.shields.io/github/actions/workflow/status/Farrooss/hackterm/ci.yml?branch=main&label=tests&style=flat-square&color=00ff6e)](https://github.com/Farrooss/hackterm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-00ff6e?style=flat-square)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-00ff6e?style=flat-square)](https://www.python.org/)
[![Zero dependencies](https://img.shields.io/badge/dependencies-zero-00ff6e?style=flat-square)](#install)
[![Platform: Linux](https://img.shields.io/badge/platform-linux-00ff6e?style=flat-square)](#requirements)

![hackterm in action: code pours out, memory leaks, a globe spins, ACCESS GRANTED](assets/demo.gif)

</div>

hackterm is a Hollywood-style hacker screen, like [hackertyper](https://hackertyper.net) but in your real terminal and with a whole fake ops centre around it. A spinning globe, a leaking memory dump, a password cracker, firewall layers falling, alarms, trace-backs, matrix rain.

**It's pure theatre.** It makes no network connections, runs no commands and doesn't touch your system. It's one Python file with no dependencies.

Good for: pranking friends and coworkers, a screen in the background of a video or stream, a film or theatre prop, a party screensaver, or just feeling like a 90s movie hacker.

## Features

- **Type anything** and syntax-highlighted exploit code pours out (C, assembly, Python, shell). If you stop typing, it keeps going on its own.
- **Four swappable map panels** (`F9`):
  - a rotating ASCII **globe** with pulsing cities and connection arcs
  - a **network map** you pivot through host by host until the target falls
  - a **radar** sweep picking up contacts and hostiles
  - a world **traceroute** hopping city to city with latencies
- **Memory hex dump** that now and then "leaks" passwords, keys and secrets
- **Password cracker** that locks in characters one by one
- **Systems panel** with CPU and network sparklines, firewall layers being breached, a port scan and a proxy chain
- **Events:** ACCESS GRANTED, INTRUSION ALERT, a trace countdown with proxy rerouting, a fake download, fullscreen matrix rain
- **Boot sequence:** a fake kernel log, then a padlock over matrix rain that shakes and springs open as the uplink connects
- **Screen-tear glitches** like a video signal losing sync
- **Melting screen:** once in a while a corner of the screen drips down like hot wax, then snaps back (`F10` to trigger it)
- **Themes:** phosphor green, amber, cyber, red team, and your current [Omarchy](https://omarchy.org) theme if you use it
- **Calm by default, adjustable:** set the panel speed, how much each keypress types, and whether random events fire

![The four map panels: globe, network map, radar and traceroute](assets/maps.png)

## Install

Every [release](https://github.com/Farrooss/hackterm/releases/latest) has packages for most Linux distros. They're tiny and work on any CPU, because hackterm runs on the Python your system already has.

**Debian, Ubuntu, Mint:** download the `.deb` from the latest release, then

```sh
sudo apt install ./hackterm_*_all.deb
```

**Fedora, RHEL, openSUSE:** download the `.rpm`, then

```sh
sudo dnf install ./hackterm-*.noarch.rpm
```

**Arch, Omarchy, Manjaro:** download the `.pkg.tar.zst`, then

```sh
sudo pacman -U ./hackterm-*-any.pkg.tar.zst
```

An AUR package is ready and will be published once AUR account registration reopens.

**Alpine:** download the `.apk`, then `sudo apk add --allow-untrusted ./hackterm_*.apk`

**Homebrew** (Linux and macOS):

```sh
brew install farrooss/tap/hackterm
```

**uv or pipx:**

```sh
uv tool install git+https://github.com/Farrooss/hackterm
# or
pipx install git+https://github.com/Farrooss/hackterm
```

**No Python?** Download `hackterm-linux-x86_64` (or `-aarch64` for ARM) from the latest release. It's a standalone binary:

```sh
chmod +x hackterm-linux-x86_64
./hackterm-linux-x86_64
```

Each release also has a `SHA256SUMS` file for checking your download.

**Or just grab the script.** You need Python 3.8+ and nothing else.

**One-liner** (installs to `~/.local/bin`):

```sh
curl -fsSL https://raw.githubusercontent.com/Farrooss/hackterm/main/hackterm.py -o ~/.local/bin/hackterm
chmod +x ~/.local/bin/hackterm
hackterm
```

**From a clone** (easy to update with `git pull`):

```sh
git clone https://github.com/Farrooss/hackterm.git
cd hackterm
ln -s "$PWD/hackterm.py" ~/.local/bin/hackterm
hackterm
```

Or skip installing and run `python3 hackterm.py`.

Make sure `~/.local/bin` is on your `PATH`.

## Controls

| Key | Effect |
|---|---|
| any key | type "code" (typing fast also speeds up the cracker and the hex dump) |
| `Tab` | ACCESS GRANTED |
| `Shift-Tab` | INTRUSION ALERT |
| `F1` | trace detected, then reroute through proxies |
| `F2` | fullscreen matrix rain |
| `F3` | fake download |
| `F4` | cycle theme |
| `F5` | turn random events on or off |
| `F6` | show or hide the key hints (they hide by themselves after 10s) |
| `F7` / `F8` | slow down / speed up the panels |
| `F9` | swap the map panel: globe, network map, radar, traceroute |
| `F10` | melt a corner of the screen |
| `Esc Esc` / `Ctrl-C` | quit |

Tip: to pull off the prank, start it with `--no-boot`, press `F6` to hide the hints, and just type.

## Options

| Option | Effect |
|---|---|
| `--no-boot` | skip the boot sequence |
| `--version` | print the version and exit |
| `--theme N` | start on theme N (0 phosphor, 1 amber, 2 cyber, 3 red team, 4 Omarchy if you use it) |
| `--map N` | start on map N (0 globe, 1 network, 2 radar, 3 traceroute) |
| `--speed X` | panel speed from 0.25 to 2 (default 0.6) |
| `--chars N` | the most characters one keypress types, from 1 to 20 (default 2) |
| `--screensaver` | run as a screensaver made to reduce burn-in risk; any key quits |
| `--screensavepreview` | the screensaver sped up, so you see everything it does in about a minute |

For example, `hackterm --no-boot --theme 1 --map 2 --speed 0.4` starts on an amber radar, running slowly.
An unknown option or a value out of range is an error, and hackterm tells you which one.

## Screensaver

`hackterm --screensaver` runs by itself and quits on any key. No part of the picture stays in one
place for long, which reduces the risk of burn-in on OLED screens. It doesn't remove that risk, so
your screen's own protection (pixel shift, dimming, turning off) is still worth keeping on:

- the whole picture moves by one cell every 20 seconds, along both axes
- every 4 minutes the panels swap sides and change size, and the name and clock change sides
- panel titles move along their borders, the borders are dimmer, and the background is near-black (even with a light theme)
- the map changes every 90 seconds, matrix rain takes over every 8 to 12 minutes, and the screen goes black for 2.5 seconds every 15 minutes

It works with `--theme`, `--map`, `--speed` and `--no-boot`.
To see it all without waiting, run `hackterm --screensavepreview`: the moves, layouts, maps, rain
and blackout all happen within the first minute.

## Requirements

- Linux (other Unix-likes with a POSIX terminal should work too, but aren't tested yet)
- Python 3.8 or newer, standard library only
- A truecolor terminal: Alacritty, Kitty, Ghostty, foot, WezTerm, GNOME Terminal, Konsole and others
- At least 60×20 characters; it looks best fullscreen

## Omarchy / Hyprland

For a fullscreen hotkey on [Omarchy](https://omarchy.org), add this to `~/.config/hypr/bindings.lua`:

```lua
o.bind("SUPER + SHIFT + CTRL + H", "Hackterm", { tui = "hackterm" })
```

and this to `~/.config/hypr/hyprland.lua`:

```lua
o.window("^org\\.omarchy\\.hackterm$", { fullscreen = true })
```

hackterm also picks up your current Omarchy theme's colours as an extra theme.

## FAQ

**Is this real hacking?** No. Everything on screen is made up: the code is a canned script, the IP addresses and hosts are fictional, and the "leaked" passwords are jokes. Nothing leaves your machine.

**Can it get me in trouble?** Only if you convince someone it's real. Please don't use it to scare people who might panic.

**It's too fast / too busy.** Press `F7` to slow the panels down, start with `--chars 1` for slower typing, or press `F5` to turn off the random popups.

## Testers wanted

hackterm is developed and tested on Arch Linux ([Omarchy](https://omarchy.org)). If you can try it somewhere else, please [open an issue](https://github.com/Farrooss/hackterm/issues) saying what worked and what didn't. Especially useful:

- **Packages:** installing the `.deb`, `.rpm` or `.apk` on Debian, Ubuntu, Fedora, openSUSE, Alpine or another distro
- **Standalone binary:** running it on an older distro, or the `aarch64` build on ARM (Raspberry Pi, ARM laptops)
- **Homebrew and macOS:** `brew install farrooss/tap/hackterm`, and whether hackterm works in Terminal.app or iTerm2
- **Other systems:** FreeBSD, WSL, or anything else with a terminal
- **Terminals:** how it looks in yours, including the colours, the globe and the box drawing

Include your OS, terminal and `hackterm --version`. A screenshot helps if something looks wrong.

## Contributing

Ideas, bug reports and pull requests are welcome. hackterm is a single file (`hackterm.py`) with no dependencies, and it should stay that way.

**AI is welcome here.** Made something with Claude, Copilot, Cursor or your own agent? Send it in. Pull requests and issues written with AI help are just as welcome as hand-typed ones. hackterm is a fake hacker console, so it seems only fair to let the machines hack on it too. Just give your change a quick run before you open the pull request.

The tests use only the standard library. GitHub runs them on Python 3.8 and 3.14 for every push
and pull request, and before every release:

```sh
python -m unittest discover -s tests -v
```

One test renders frames with a fixed seed and compares them with `tests/golden.json`. If your
change is meant to change what's on screen, that test fails; run `python tests/test_hackterm.py --update`
and commit the new `tests/golden.json` with your change.

## License

[MIT](LICENSE)
