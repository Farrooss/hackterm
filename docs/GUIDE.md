# hackterm guide

Everything hackterm can do, one feature at a time. Each one has a short GIF.

None of it is real. hackterm makes no network connections and doesn't touch your files.

- [Boot sequence](#boot-sequence)
- [Typing code](#typing-code)
- [Map panel](#map-panel)
- [Memory dump and password cracker](#memory-dump-and-password-cracker)
- [Missions](#missions)
- [ACCESS GRANTED](#access-granted)
- [INTRUSION ALERT](#intrusion-alert)
- [Trace](#trace)
- [Matrix rain](#matrix-rain)
- [Fake download](#fake-download)
- [Themes](#themes)
- [CRT scanlines](#crt-scanlines)
- [Chinese glitch](#chinese-glitch)
- [Soviet red alert](#soviet-red-alert)
- [Melt](#melt)
- [Help card](#help-card)
- [Freeze frame](#freeze-frame)
- [Key hints](#key-hints)
- [Panel speed](#panel-speed)
- [Random events](#random-events)
- [Screensaver](#screensaver)

## Boot sequence

hackterm starts with a fake kernel boot over matrix rain, and ends with a padlock springing open.
Press any key to skip it, or start with `--no-boot`.

<img src="guide/boot.gif" alt="The boot sequence playing">

## Typing code

Mash any keys and exploit code types itself out in the terminal panel. If you stop, it keeps going
on its own. `--chars` sets how much each key types.

<img src="guide/typing.gif" alt="Code being typed out">

## Map panel

The top-left panel has four maps: a spinning globe, a network you hop through, a radar sweep and a
traceroute. `F9` switches between them, and `--map` picks the first one.

<img src="guide/maps.gif" alt="F9 going through all four maps">

## Memory dump and password cracker

The memory dump scrolls by and now and then "leaks" a password or a key. Below it, the cracker
guesses a password one character at a time. Typing fast speeds both up.

<img src="guide/dump-cracker.gif" alt="The cracker finding characters while typing">

## Missions

The header shows a made-up operation that moves through recon, breach, escalate, exfil and cover
as you type, then ends with MISSION COMPLETE. `--target` names the target.

<img src="guide/mission.gif" alt="A mission finishing">

## ACCESS GRANTED

Press `Tab` for a big ACCESS GRANTED banner.

<img src="guide/grant.gif" alt="ACCESS GRANTED appearing">

## INTRUSION ALERT

Press `Shift-Tab` for an INTRUSION ALERT, with the alarm going off around the screen.

<img src="guide/alert.gif" alt="INTRUSION ALERT with the alarm">

## Trace

Press `F1` and someone starts tracing you. A countdown runs, then you reroute through proxies.

<img src="guide/trace.gif" alt="A trace and its countdown">

## Matrix rain

Press `F2` for matrix rain. Press it again, or keep typing, to stop it.

<img src="guide/matrix.gif" alt="Matrix rain falling">

## Fake download

Press `F3` to "download" a file from the target, with a progress bar and a list of what you got.

<img src="guide/download.gif" alt="The download filling up">

## Themes

`F4` goes to the next theme: green, amber, cyber, red team, synthwave, ghost, and your Omarchy theme
if you use it. `--theme` picks the first one.

<img src="guide/themes.gif" alt="F4 going through every theme">

## CRT scanlines

`Ctrl-R` adds old-monitor scanlines and darker corners to any theme. `--crt` starts with them on.

<img src="guide/crt.gif" alt="CRT scanlines turning on">

## Chinese glitch

`Ctrl-F` glitches the whole screen into Chinese for a second. It also happens on its own now and
then. It needs a font with Chinese characters.

<img src="guide/chinese.gif" alt="The screen glitching into Chinese and back">

## Soviet red alert

`Ctrl-E` sets off a Soviet red alert for two seconds. The screen turns red and black and switches
to Russian, a siren flashes, and a red star in a turning cog wheel fills the map panel. It also
happens on its own now and then.

<img src="guide/red-alert.gif" alt="The screen going into a Soviet red alert and back">

## Melt

`F10` melts a corner of the screen like hot wax, then snaps it back. Once in a while it happens on
its own.

<img src="guide/melt.gif" alt="A corner melting and snapping back">

## Help card

`F12` shows every key and option on one card. Any key closes it.

<img src="guide/help.gif" alt="The help card opening">

## Freeze frame

`Ctrl-P` holds the current frame, so you can take a clean screenshot. Any key carries on.

<img src="guide/freeze.gif" alt="The screen freezing">

## Key hints

`F6` hides the key hints at the bottom, so nobody can tell it's a toy. Good for a prank.

<img src="guide/hints.gif" alt="The key hints going away">

## Panel speed

`F7` slows the panels down and `F8` speeds them up. `--speed` sets the speed at the start.

<img src="guide/speed.gif" alt="The panels slowing down and speeding up">

## Random events

Left alone, hackterm sets off a trace, a download, a banner, a glitch or a red alert now and then, and the screen
tears for a moment. `F5` turns the random events off or back on.

<img src="guide/auto.gif" alt="F5 turning random events off">

## Screensaver

`hackterm --screensaver` runs by itself and quits when you press a key. It keeps everything moving
so nothing burns into the screen. `--screensavepreview` shows all of it sped up, in about a minute.
The GIF is the preview, sped up even more.

<img src="guide/screensaver.gif" alt="The screensaver preview, sped up">

## Quitting

Press `Esc` twice, or `Ctrl-C`.
