# Stream Doctor: plan

A Windows tray app that runs beside Discord and helps you stream at the best
quality the PC and connection allow. Working name.

**Status:** plan approved. Milestone 1 is built and waiting for its test on the
streaming PC. [README.md](README.md) says how to run it.

## Hard rules, and how the code keeps them

**Never read, open, hook or change Discord.**

- Discord is recognised by its exe name in the Windows process list. Its
  process is never opened.
- Some psutil calls are banned, and a test scans the source for them.
  `cmdline()`, `environ()`, `cwd()` and `memory_maps()` open the other process
  with memory-read access on Windows. `process_iter()` opens every process,
  Discord included. `open_files()` and `net_connections()` look into it too.
- Qt's `QLockFile` isn't used to stop a second copy of the app. After a crash it
  opens whatever process now has the old process id. A named mutex doesn't.
- Upload is the whole PC's network counter, never one app's traffic.
- PresentMon is given the game's process id, so it never tracks Discord. When
  Discord is the window in front, no fps is measured. PresentMon's keyboard and
  mouse tracking is off.
- The list of apps to close refuses Discord.

**Ask before every change to Windows, and undo it with one click.** Each
original setting is written to an undo file before it is changed. It is
restored on exit, at sign-out, or at the next start after a crash.

## Architecture

- **Sources.** Small readers for the NVIDIA driver, PresentMon and Windows.
  Each has a fake twin that plays scripted streams, so everything can be tested
  without going live.
- **Core.** A background thread takes one reading a second. Plain functions,
  with no Qt in them, turn readings into colours, drop warnings and the
  diagnosis sentence.
- **Interface.** Tray icon, always-on-top mini window, main panel. They only
  display the latest reading.

The app can't read what was picked in Discord, so drops are measured against a
target set in Stream Doctor (for example 1440p, 60 fps, AV1). Without one, it
compares with the best values seen in the current stream.

## Libraries

| Library | Used for | Licence |
| --- | --- | --- |
| PySide6-Essentials 6.12 | Interface, tray icon, chart | LGPL-3.0: ship as a folder so the Qt files stay replaceable |
| nvidia-ml-py 13 | Encoder sessions, GPU load, VRAM, driver version | BSD |
| psutil 7 | CPU, upload, processes to close | BSD-3-Clause |
| PresentMon 2.6.1, a separate exe | Game fps | MIT |
| PyInstaller 6, build only | Packaging | GPL-2.0 with an exception that allows closed-source apps |

Power plan, Game Mode, GPU scheduling and the upload test use Windows' own
functions and Python's standard library.

**Not used**

- `pynvml` from PyPI. Its own page says it is deprecated and points to
  `nvidia-ml-py`, which installs the same `pynvml` module.
- Qt Charts and Qt Graphs. Their source is GPL-3.0 or commercial only. The
  session chart is drawn directly instead.

## Checked before writing code

- **Encoder sessions.** NVML's codec numbers are 0 for H.264, 1 for HEVC, 2 for
  AV1 and 255 for unknown. AV1 first appears in `nvidia-ml-py` 12.535.133.
- **PresentMon and admin rights.** It needs either an administrator window or
  membership of the "Performance Log Users" group. This is a Windows rule for
  starting a trace, so no setting in PresentMon avoids it. Otherwise it stops
  with "failed to start trace session: access denied" and exit code 6.
  Sources: [PresentMon readme][pm], [StartTrace documentation][etw].
- **Game Mode.** Microsoft documents the switch as `AutoGameModeEnabled` under
  `HKCU\Software\Microsoft\GameBar`. Source: [Windows settings reference][gm].
- **Power plan.** Changing the active plan needs no admin rights by default.
  Modern Standby devices only offer Balanced, so the app checks that High
  performance exists first. Source: [power policy settings][pwr].
- **Steam and OneDrive.** Steam has no documented command to pause downloads.
  Freezing a process could hang a game that is talking to it, so apps are
  closed and reopened (`steam.exe -shutdown`, `OneDrive.exe /shutdown`). Steam
  is left alone while one of its games is running.

[pm]: https://github.com/GameTechDev/PresentMon#user-access-denied
[etw]: https://github.com/MicrosoftDocs/sdk-api/blob/docs/sdk-api-src/content/evntrace/nf-evntrace-starttracew.md
[gm]: https://github.com/MicrosoftDocs/windows-dev-docs/blob/docs/hub/apps/develop/settings/settings-windows-11.md
[pwr]: https://github.com/MicrosoftDocs/win32/blob/docs/desktop-src/Power/power-policy-settings.md

## How each feature is tested

| Feature | Automatic | On the streaming PC |
| --- | --- | --- |
| 1. Encoder view | Scripted streams: AV1 to H.264, 1440p to 720p, fps drop, two sessions, driver error | Compare with a real Go Live |
| 2. Health panel | Recorded PresentMon output, and readings on each side of every threshold | Compare with Task Manager |
| 3. Diagnosis | One test per cause, plus mixed causes | Does the sentence match what happened? |
| 4. Stream mode | A fake Windows, with the app killed after every step to prove the restore | Settings before and after |
| 5. Preflight | A local upload server and canned driver answers | Compare with Windows Settings and speed.cloudflare.com |
| 6. Session log | Write, read back, draw the chart | Open the CSV in a spreadsheet |
| 7. Mini window and tray | Automated UI tests and screenshots | Second monitor, over a full-screen game |

## Milestones

1. Encoder view in the mini window, with fake data mode.
2. Health panel, game fps and the diagnosis sentence.
3. Stream mode with restore.
4. Preflight, session log and chart.
5. Packaging.

Work stops after each one for a hands-on test.

## Still unknown

Whether NVML lists Discord's session on this card and calls it AV1. The first
live run of milestone 1 answers that, and so does the probe. If it doesn't,
Windows' own GPU counters can still show how hard Discord is using the encoder,
but not the codec, resolution or fps.
