"""A snapshot in words, shared by the mini window and the tray icon."""

from stream_doctor.core.drops import size_text

OK, DROP, NO_DATA = "ok", "drop", "no data"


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


def detail(snapshot):
    """What else there is to say, or ""."""
    if snapshot is None:
        return ""
    if snapshot.error:
        return snapshot.error
    parts = []
    if snapshot.stream is None:
        parts.append("You're not live, or Discord isn't using the NVIDIA encoder.")
    if snapshot.discord_count > 1:
        parts.append(f"Largest of {snapshot.discord_count} Discord sessions.")
    if snapshot.others:
        parts.append(f"Also encoding: {', '.join(name.removesuffix('.exe') for name in snapshot.others)}.")
    return " ".join(parts)


def values(stream):
    return {
        "codec": stream.codec,
        "resolution": size_text(stream),
        "fps": str(stream.fps),
        "latency": f"{stream.latency_ms:.1f} ms",
    }


def tooltip(snapshot):
    text = f"Stream Doctor\n{headline(snapshot)}"
    if snapshot and snapshot.stream:
        text += "\n{codec} {resolution}, {fps} fps, {latency}".format(**values(snapshot.stream))
    return text + ("\nFAKE DATA" if snapshot and snapshot.fake else "")
