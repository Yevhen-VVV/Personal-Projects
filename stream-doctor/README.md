# Stream Doctor

Shows how well Discord Go Live is being encoded, how busy the PC is, and what
most likely holds the stream back.

- **Mini window:** always on top, with codec, resolution, average fps, encode
  latency and one sentence on the likely cause. It turns orange when the codec,
  resolution or fps gets worse.
- **Health panel:** the same, plus graphics card, video encoder, graphics
  memory, processor, the game's own fps and upload, each green, yellow or red.
- **Stream mode:** sets Windows up for streaming, closes programs that get in
  the way, and puts everything back afterwards.

It only reads what the NVIDIA driver and Windows tell any app. It asks before it
changes anything in Windows. It never opens, reads or changes Discord. The
rules, architecture, milestones and library licences are in [PLAN.md](PLAN.md).

## Run it

You need Windows 10 or 11, an NVIDIA graphics card and 64-bit Python 3.10 or
newer (tested with 3.13 and 3.14). In PowerShell, in this folder:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m stream_doctor
```

Drag the mini window to move it. Right-click it, or the tray icon, to open the
health panel, for options and to quit. A click on the tray icon hides or shows
the mini window. Ctrl+C in PowerShell, or closing its window, quits the app too.

Settings, `crash.log` and the undo file of stream mode are in
`%APPDATA%\StreamDoctor`.

## Limits

A colour changes after three readings in a row past its limit. **Limits…** in
the menu or the health panel changes these defaults:

| | Yellow | Red |
| --- | --- | --- |
| Graphics card | from 90% | from 97% |
| Video encoder | from 75% | from 90% |
| Graphics memory | from 90% | from 95% |
| Processor | from 80% | from 95% |
| Game fps | below 55 | below 30 |
| Upload | from 70% of your speed | from 90% of your speed |

- **Upload** is everything the PC sends, also to other devices at home. Enter
  your upload speed under Limits, because the app can't know it. Until then,
  upload has no colour.
- **Processor** can be lower than in Task Manager on Windows 10 and on
  Windows 11 before version 24H2's May 2025 update. Those count boost clocks as
  extra load.
- **Video encoder** stays at 0% on some RTX 40 cards, people report. The
  diagnosis therefore also checks whether a frame takes too long to encode.

## Game fps

[PresentMon 2.6.1](https://github.com/GameTechDev/PresentMon/releases/tag/v2.6.1)
by Intel measures it. It is included, unchanged, and signed by Intel. It reads
Windows' own log of drawn frames and puts nothing into the game. It runs only
while there is a game, and it is told to follow that game and no other program.

The game is the last program that filled the screen, browsers and video players
aside. Add games you play in a window under **Limits…**

**It needs a permission first.** Windows only lets administrators and the group
"Performance Log Users" follow the frames a game draws. **Allow game fps…** in
the health panel explains this and asks you. If you agree, Windows asks too, and
then your account is added to the group. Sign out of Windows and in again.

**Take back the game fps permission** in the menu undoes it. Without the app,
this does the same in PowerShell as administrator:

```powershell
Remove-LocalGroupMember -SID S-1-5-32-559 -Member $env:USERNAME
```

## Stream mode

**Stream mode…** in the health panel or the menu shows what it would change and
how things are now. Nothing changes until you click **Turn on**:

- **Power plan:** High performance, if your PC has it.
- **Game Mode:** on.
- **Programs:** it closes the ones you tick. OneDrive and Steam are listed to
  begin with. **Add** offers other programs that have a window open.

**Turn off stream mode** puts everything back with one click. Quitting the app
does the same, and so does signing out of Windows, except that it opens no
programs then. After a crash or a power cut, it happens at the next start.
Whatever you changed yourself in the meantime stays as it is.

Good to know:

- Turn it on before you start the game. Untick Steam, or any other launcher, if
  the game needs it. Steam stays open anyway while one of its games is running.
- Programs are only asked to close, never forced. One with unsaved work may ask
  you first, or stay open. The health panel then says so.
- They come back minimised, without any special start options they had.
- Discord, parts of Windows and Stream Doctor itself are never closed.
- If you run Stream Doctor as administrator, it leaves all programs alone.
  Anything it reopened would run as administrator too.

Without the app, you find Game Mode in Windows' settings under Gaming, and this
PowerShell command sets the Balanced power plan, which is Windows' default:

```powershell
powercfg /setactive 381b4222-f694-41f0-9685-ff5bb260df2e
```

## The diagnosis

One sentence with the most likely cause and what to do about it. It is a good
guess, not proof:

- Only red items are blamed. One that has recovered still counts for 30 seconds
  if it was red during the drop or up to 5 seconds before it.
- Fps drop, but the stream shows most of what the game draws: it's the game.
- Codec fallback: most likely someone watching can't play the better codec.
- Nothing is red: the connection to Discord is the likely cause.
- "Still fine, but…" warns about a red item before the stream suffers.

## Fake data

`--fake` plays scripted streams, so you can test without going live:

```powershell
.venv\Scripts\python -m stream_doctor --fake
.venv\Scripts\python -m stream_doctor --fake "Upload is full"
```

The menu can also switch fake data on and off while the app runs, and lists all
scenarios. The windows always say FAKE DATA when the numbers aren't real. Stream
mode then works on a pretend PC and changes nothing on yours.

## What counts as a drop

The app can't see what you picked in Discord. It compares the stream with the
best it has held so far, or with a target you set in the menu. A drop has to
last three readings. These are the limits:

- **Resolution:** more than 5% smaller. An ultrawide picture can meet a target by
  its width.
- **Fps:** more than 10% lower.
- **Codec:** AV1 is best, then HEVC, then H.264.

After 10 seconds without a stream, the next one starts fresh.

## Tests

```powershell
.venv\Scripts\python -m unittest
```

They need no NVIDIA card and no Discord, and they leave Windows' settings and
your programs alone. A few small windows open and close by themselves.
