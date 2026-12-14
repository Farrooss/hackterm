<div align="center">

# hackterm

**A fake hacking screen for your terminal, like the ones in movies.**

[![CI](https://img.shields.io/github/actions/workflow/status/Farrooss/hackterm/ci.yml?branch=main&label=tests&style=flat-square&color=00ff6e)](https://github.com/Farrooss/hackterm/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-00ff6e?style=flat-square)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-00ff6e?style=flat-square)](https://www.python.org/)
[![Zero dependencies](https://img.shields.io/badge/dependencies-zero-00ff6e?style=flat-square)](#install)
[![Platform: Linux](https://img.shields.io/badge/platform-linux-00ff6e?style=flat-square)](#requirements)

![hackterm running: code scrolls, a memory dump leaks passwords, a globe spins, ACCESS GRANTED](assets/demo.gif)

</div>

Type anything and exploit code scrolls out. Around it there's a spinning globe, a memory dump that
"leaks" passwords, a password cracker, firewalls falling and alarms going off. It's like
[hackertyper](https://hackertyper.net), but it runs in your real terminal.

**None of it is real.** hackterm makes no network connections, runs no commands and doesn't touch
your files. It's a single Python file with no dependencies.

People use it to prank friends, as a background screen in videos and streams, as a prop, or as a
screensaver.

## What's on screen

- **Code** in C, assembly, Python and shell, typed out as you mash keys. It keeps going if you stop.
- **A map panel** you can switch with `F9`: a globe with connection arcs, a network you hop through, a radar sweep, or a traceroute across the world.
- **A memory dump** that sometimes shows passwords and keys, and **a cracker** that guesses a password one character at a time.
- **Events** like ACCESS GRANTED, INTRUSION ALERT, a trace countdown, a fake download, matrix rain, and a one-second glitch into a Chinese version of the screen (`Ctrl-F`, or now and then on its own, screensaver included; it needs a font with Chinese characters), and a two-second Soviet red alert (`Ctrl-E`, or now and then on its own).
- **A mission** in the header: a made-up operation against a made-up target (or yours, with `--target`) that goes through recon, breach, escalate, exfil and cover as you type, and ends with MISSION COMPLETE.
- **Small touches:** a boot sequence that ends with a padlock opening, screen-tear glitches, and once in a while a corner of the screen melts.
- **Seven themes:** green, amber, cyber, red team, synthwave, ghost, and your [Omarchy](https://omarchy.org) theme if you use it. `Ctrl-R` adds CRT scanlines to any of them.

![The four map panels: globe, network, radar and traceroute](assets/maps.png)

For a GIF of every feature, see the [guide](docs/GUIDE.md).

## Install

Download the package for your distro from the [latest release](https://github.com/Farrooss/hackterm/releases/latest), then:

| Distro | Command |
|---|---|
| Debian, Ubuntu, Mint | `sudo apt install ./hackterm_*_all.deb` |
| Fedora, RHEL, openSUSE | `sudo dnf install ./hackterm-*.noarch.rpm` |
| Arch, Omarchy, Manjaro | `sudo pacman -U ./hackterm-*-any.pkg.tar.zst` |
| Alpine | `sudo apk add --allow-untrusted ./hackterm_*.apk` |

Other ways to install:

- **Homebrew** (Linux and macOS): `brew install farrooss/tap/hackterm`
- **uv or pipx:** `uv tool install git+https://github.com/Farrooss/hackterm` (or the same with `pipx install`)
- **No Python?** The release also has a standalone binary, `hackterm-linux-x86_64` (or `-aarch64` for ARM). Make it executable with `chmod +x` and run it.
- **Just the script:** it's one file, so this is enough with Python 3.8+:

  ```sh
  curl -fsSL https://raw.githubusercontent.com/Farrooss/hackterm/main/hackterm.py -o ~/.local/bin/hackterm
  chmod +x ~/.local/bin/hackterm
  ```

You can check your download against the `SHA256SUMS` file in each release.

## Controls

| Key | What it does |
|---|---|
| any key | type code (typing fast speeds up the cracker and the memory dump) |
| `Tab` / `Shift-Tab` | ACCESS GRANTED / INTRUSION ALERT |
| `F1` | trace detected, then reroute through proxies |
| `F2` | matrix rain |
| `F3` | fake download |
| `F4` | next theme |
| `F5` | random events on or off |
| `F6` | show or hide key hints |
| `F7` / `F8` | slower / faster panels |
| `F9` | next map |
| `F10` | melt a corner of the screen |
| `F12` | help: every key and option on one card |
| `Ctrl-P` | freeze the frame, for a clean screenshot (any key carries on) |
| `Ctrl-R` | CRT scanlines on or off |
| `Ctrl-F` | glitch into Chinese for a second (it also happens on its own now and then) |
| `Ctrl-E` | a Soviet red alert: two seconds of red, sirens and Cyrillic (it also happens on its own now and then) |
| `Esc Esc` or `Ctrl-C` | quit |

**For a prank:** run `hackterm --no-boot`, press `F6` to hide the hints, and start typing.

## Options

| Option | What it does |
|---|---|
| `--no-boot` | skip the boot sequence |
| `--theme N` | start on a theme: 0 green, 1 amber, 2 cyber, 3 red team, 4 Omarchy, or by name: `phosphor`, `amber`, `cyber`, `redteam`, `omarchy`, `synthwave`, `ghost` |
| `--map N` | start on a map: 0 globe, 1 network, 2 radar, 3 traceroute |
| `--speed X` | panel speed, 0.25 to 2 (default 0.6) |
| `--chars N` | characters typed per keypress, 1 to 20 (default 2) |
| `--target NAME` | the target of every mission, shown in the header, the memory dump and the cracker (up to 32 characters) |
| `--crt` | start with CRT scanlines on |
| `--screensaver` | run by itself until a key is pressed |
| `--screensavepreview` | the screensaver sped up, so you see everything it does in about a minute |
| `--version` | print the version |

For example, `hackterm --no-boot --theme 1 --map 2 --speed 0.4` starts on a slow amber radar, and
`hackterm --target "Megacorp HQ" --theme synthwave --crt` hacks Megacorp in neon.

## Screensaver

`hackterm --screensaver` runs on its own and quits when you press any key. To lower the risk of
burn-in on OLED screens, nothing stays in one place for long. The picture shifts every 20 seconds,
the layout rearranges every 4 minutes, and the screen goes black for a moment every 15 minutes.

## Requirements

- Linux. Other Unix-like systems may work, but haven't been tested.
- Python 3.8 or newer (not needed for the standalone binary)
- A terminal with true color, such as Alacritty, Kitty, Ghostty, foot, WezTerm, GNOME Terminal or Konsole
- At least 60×20 characters. It looks best fullscreen.

## Omarchy

To open hackterm fullscreen with a hotkey, add this to `~/.config/hypr/bindings.lua`:

```lua
o.bind("SUPER + SHIFT + CTRL + H", "Hackterm", { tui = "hackterm" })
```

and this to `~/.config/hypr/hyprland.lua`:

```lua
o.window("^org\\.omarchy\\.hackterm$", { fullscreen = true })
```

## FAQ

**Is this real hacking?** No. The code is a canned script, the addresses are reserved for
documentation, and the passwords are jokes.

**It's too busy.** Press `F7` to slow the panels, start with `--chars 1`, or press `F5` to stop the random events.

**Please** don't use it to scare someone who might believe it.

## Help test it

hackterm is built and tested on Arch Linux. If you try it anywhere else, such as another distro,
macOS, WSL, ARM or a different terminal, please [open an issue](https://github.com/Farrooss/hackterm/issues)
saying what worked and what didn't. Include your OS, your terminal and `hackterm --version`.

## Contributing

Bug reports, ideas and pull requests are welcome, including ones written with AI tools. hackterm
is one file with no dependencies, and it should stay that way.

Run the tests (standard library only):

```sh
python -m unittest discover -s tests -v
```

If your change is supposed to change what's on screen, the golden-frame test will fail. Run
`python tests/test_hackterm.py --update` and commit the new `tests/golden.json` along with your change.

## License

[MIT](LICENSE)
