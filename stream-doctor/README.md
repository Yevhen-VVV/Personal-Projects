# Stream Doctor

A small always-on-top window that shows how well Discord Go Live is being
encoded: codec, resolution, average fps and encode latency, once a second. It
turns orange when the codec, resolution or fps gets worse.

It only reads what the NVIDIA driver and Windows tell any app. It never opens,
reads or changes Discord. The rules, architecture and milestones are in
[PLAN.md](PLAN.md).

## Run it

You need Windows 10 or 11, an NVIDIA graphics card and 64-bit Python 3.10 or
newer (tested with 3.13 and 3.14). In PowerShell, in this folder:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m stream_doctor
```

Drag the window to move it. Right-click it, or the tray icon, for options and
to quit. A click on the tray icon hides or shows the window.

Settings and `crash.log` are in `%APPDATA%\StreamDoctor`.

## Fake data

`--fake` plays scripted streams, so you can test without going live:

```powershell
.venv\Scripts\python -m stream_doctor --fake
.venv\Scripts\python -m stream_doctor --fake "Resolution drops"
```

The menu can also switch fake data on and off while the app runs. The window
always says FAKE DATA when the numbers aren't real.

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

They need no NVIDIA card and no Discord.
