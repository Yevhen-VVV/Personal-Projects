# Stream Doctor: plan

A Windows tray app that runs beside Discord and helps you stream at the best
quality the PC and connection allow. Working name.

**Status:** plan approved. Milestones 1 to 3 are built and waiting for their
test on the streaming PC. [README.md](README.md) says how to run the app.

## Hard rules, and how the code keeps them

**Never read, open, hook or change Discord.**

- Discord is recognised by its exe name in the Windows process list. Its
  process is never opened.
- psutil isn't used. On Windows it opens every process it lists, Discord
  included. Windows' own list gives the names without that. A test scans the
  source for psutil and for Windows calls that open or change another process.
- The one exception to that test is stream mode. It opens the programs on its
  list, and those it offers under **Add**, with the smallest right that shows
  their path and start time. Discord and its updater are refused by name before
  that, and tests check it.
- Qt's `QLockFile` isn't used to stop a second copy of the app. After a crash it
  opens whatever process now has the old process id. A named mutex doesn't.
- Upload is the whole PC's network counter, never one app's traffic.
- PresentMon is always given the game's process id. Without one, it would open
  every program that draws, Discord included. Its keyboard and mouse tracking is
  off.
- When Discord is the window in front, the app asks Windows whose window it is
  and nothing else. Discord never counts as the game.

**Ask before every change to Windows, and undo it with one click.** Stream mode
shows its changes and waits for **Turn on**. It writes each one to an undo file
before it makes it, and undoes them on exit, at sign-out, or at the next start
after a crash. If you have changed a setting yourself since, it stays that way.

The permission for game fps works differently. It has to outlive the app, so it
stays until you pick **Take back the game fps permission** in the menu.

## Architecture

- **Sources.** Small readers for the NVIDIA driver, PresentMon and Windows. A
  fake reader can take their place and play scripted streams, so everything can
  be tested without going live.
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
| PresentMon 2.6.1, a separate exe, included | Game fps | MIT |
| PyInstaller 6, build only | Packaging | GPL-2.0 with an exception that allows closed-source apps |

CPU, upload, the process list, the window in front, power plan, Game Mode, GPU
scheduling and the upload test use Windows' own functions and Python's standard
library.

**Not used**

- psutil. See the first hard rule. What it was planned for takes three Windows
  functions: `GetSystemTimes`, `GetIfTable2` and `CreateToolhelp32Snapshot`.
- `pynvml` from PyPI. Its own page says it is deprecated and points to
  `nvidia-ml-py`, which installs the same `pynvml` module.
- Qt Charts and Qt Graphs. Their source is GPL-3.0 or commercial only. The
  session chart is drawn directly instead.

## Checked in documentation and source code

- **Encoder sessions.** NVML's codec numbers are 0 for H.264, 1 for HEVC, 2 for
  AV1 and 255 for unknown. AV1 first appears in `nvidia-ml-py` 12.535.133.
- **PresentMon and admin rights.** It needs either an administrator window or
  membership of the "Performance Log Users" group. This is a Windows rule for
  starting a trace, so no setting in PresentMon avoids it. Otherwise it stops
  with "failed to start trace session: access denied" and exit code 6.
  Sources: [PresentMon readme][pm], [StartTrace documentation][etw].
- **Joining that group.** `net localgroup … /add` can't do it. It doesn't
  support names over 20 characters, and this one has 21. The app uses
  PowerShell's `Add-LocalGroupMember` with the group's id, which also works in
  other languages. Source: [Microsoft][net].
- **Encoder load.** One stream can't use more than one of the card's encoder
  units, unless split-frame encoding is on. So the encoder can be too slow for a
  stream while its load looks moderate, and the diagnosis checks the time per
  frame as well. Source: [NVENC application note][nvenc].
- **What Discord does with a weak connection.** It fits fps, resolution and
  quality to the bandwidth it estimates, and picks a codec that everyone
  watching can play. Source: [Discord's blog][dc].
- **Game Mode.** Microsoft documents the switch as `AutoGameModeEnabled` under
  `HKCU\Software\Microsoft\GameBar`, but not what a missing value means. If it
  is missing, the app removes its own again afterwards. Source: [Windows
  settings reference][gm].
- **Power plan.** Changing the active plan needs no admin rights by default.
  Modern Standby devices only offer Balanced, so the app checks that High
  performance exists first. Source: [power policy settings][pwr].
- **Steam and OneDrive.** Steam has no documented command to pause downloads.
  Freezing a process could hang a game that is talking to it, so programs are
  closed and reopened. `steam.exe -shutdown` is on [Valve's wiki][st].
  `OneDrive.exe /shutdown` is only known from [Microsoft's forum][od], so the
  app checks that the program is really gone.
- **Other programs.** Windows' Restart Manager asks them to close, the way
  installers do before an update. The app never uses its force option. Source:
  [Microsoft][rm].
- **Closing the PowerShell window.** Windows gives the app 5 seconds, which is
  plenty for the settings. If a program is still closing by then, the next start
  finishes the job. Source: [Microsoft][con].

[pm]: https://github.com/GameTechDev/PresentMon#user-access-denied
[etw]: https://github.com/MicrosoftDocs/sdk-api/blob/docs/sdk-api-src/content/evntrace/nf-evntrace-starttracew.md
[net]: https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/net-add-not-support-names-exceeding-20-characters
[nvenc]: https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/nvenc-application-note/
[dc]: https://discord.com/blog/how-it-all-goes-live-an-overview-of-discords-streaming-technology
[gm]: https://github.com/MicrosoftDocs/windows-dev-docs/blob/docs/hub/apps/develop/settings/settings-windows-11.md
[pwr]: https://github.com/MicrosoftDocs/win32/blob/docs/desktop-src/Power/power-policy-settings.md
[st]: https://developer.valvesoftware.com/wiki/Command_line_options_(Steam)
[od]: https://learn.microsoft.com/en-us/answers/questions/5152319/how-to-stop-onedrive-syncing-via-the-command-line
[rm]: https://github.com/MicrosoftDocs/sdk-api/blob/docs/sdk-api-src/content/restartmanager/nf-restartmanager-rmshutdown.md
[con]: https://github.com/MicrosoftDocs/Console-Docs/blob/main/docs/handlerroutine.md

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
5. Packaging. Programs that stream mode reopens mustn't inherit the package's
   own folders.

Work stops after each one for a hands-on test.

## Still unknown

- **Whether NVML lists Discord's session on this card and calls it AV1.** The
  first live run answers that, and so does the probe. If it doesn't, Windows'
  own GPU counters can still show how hard Discord is using the encoder, but not
  the codec, resolution or fps.
- **Whether the default limits fit.** They are sensible starting points, not
  measurements from this PC.
- **Whether the real OneDrive and Steam close and come back as they should.** So
  far, stream mode has only met stand-ins for them, for the power plans and for
  the Restart Manager.
