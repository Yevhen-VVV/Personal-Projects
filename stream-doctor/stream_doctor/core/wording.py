"""A snapshot in words, shared by the windows and the tray icon."""

from stream_doctor.core.drops import size_text
from stream_doctor.core.limits import Level
from stream_doctor.core.stream_mode import BUSY, ON

OK, DROP, NO_DATA = "ok", "drop", "no data"
ITEM_NAMES = {
    "gpu": "Graphics card",
    "encoder": "Video encoder",
    "vram": "Graphics memory",
    "cpu": "Processor",
    "game_fps": "Game fps",
    "upload": "Upload",
}


def state(snapshot):
    if snapshot is None or snapshot.stream is None:
        return NO_DATA
    return DROP if snapshot.drops else OK


def headline(snapshot):
    if snapshot is None:
        return "Starting…"
    if snapshot.error:
        return "No data"
    if snapshot.stream is None:
        return "No Discord stream"
    dropped = " and ".join(item for item in ("resolution", "fps") if item in snapshot.drops)
    parts = [f"{dropped} dropped"] if dropped else []
    if "codec" in snapshot.drops:
        parts.append(f"fell back to {snapshot.stream.codec}")
    text = ", ".join(parts) or "stream is steady"
    return text[0].upper() + text[1:]


def message(snapshot):
    """What the window says while there is no stream to show."""
    if snapshot is None:
        return ""
    return snapshot.error or "You're not live, or Discord isn't using the NVIDIA encoder."


def values(stream):
    return {
        "codec": stream.codec,
        "resolution": size_text(stream),
        "fps": str(stream.fps),
        "latency": f"{stream.latency_ms:.1f} ms",
    }


def tooltip(snapshot, stream_mode):
    text = f"Stream Doctor\n{headline(snapshot)}"
    if snapshot and snapshot.stream:
        text += "\n{codec} {resolution}, {fps} fps, {latency}".format(**values(snapshot.stream))
    text += "\nStream mode is on" if stream_mode.state == ON else ""
    return text + ("\nFAKE DATA" if snapshot and snapshot.fake else "")


def health_values(health):
    def show(value, form):
        return "–" if value is None else form.format(value)

    return {
        "gpu": show(health.gpu, "{:.0f}%"),
        "encoder": show(health.encoder, "{:.0f}%"),
        "vram": show(health.vram, "{:.1f} GB"),
        "cpu": show(health.cpu, "{:.0f}%"),
        "game_fps": show(health.game_fps, "{:.0f}"),
        "upload": show(health.upload, "{:.1f} Mbit/s"),
    }


def level_word(item, level):
    """The colour in words, for anyone who can't tell the colours apart."""
    word = {Level.NO_DATA: "", Level.GREEN: "ok", Level.YELLOW: "high", Level.RED: "too high"}[level]
    return word.replace("high", "low") if item == "game_fps" else word


def health_notes(snapshot):
    """What belongs to a number: who uses the encoder, how much memory there is, and so on."""
    health = snapshot.health
    encoding = [name.removesuffix(".exe") for name in snapshot.others]
    if snapshot.discord_count:
        encoding.insert(0, f"Discord ({snapshot.discord_count})" if snapshot.discord_count > 1 else "Discord")
    notes = {"encoder": ", ".join(encoding), "game_fps": health.game_note}
    if health.vram_total:
        notes["vram"] = f"of {health.vram_total:.1f} GB"
    if health.upload_speed:
        notes["upload"] = f"of {health.upload_speed} Mbit/s"
    elif health.upload is not None:
        notes["upload"] = "enter your speed under Limits"
    return notes


def stream_mode_switch(status):
    """The text of the button and the menu entry."""
    return "Turn off stream mode" if status.state == ON else "Stream mode…"


def stream_mode_row(status):
    """(word, level, note) for the health panel."""
    word = "wait" if status.state == BUSY else status.state
    level = Level.YELLOW if status.problems else Level.GREEN if status.state == ON else Level.NO_DATA
    return word, level, "; ".join(filter(None, (*status.problems, ", ".join(status.details))))


def stream_mode_message(status, pretend):
    """(title, text) once it has been turned on or off."""
    title = f"Stream mode is {status.state}{' (fake data)' if pretend else ''}"
    lines = ["It was still on when Stream Doctor last ended."] if status.after_crash else []
    if status.details:
        lines.append(", ".join(status.details))
    elif not status.problems:
        lines.append("Nothing had to be changed." if status.state == ON else "Everything is back as it was.")
    return title, "\n".join([*lines, *status.problems])
