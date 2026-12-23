"""One sentence on the most likely cause of a bad stream."""

from stream_doctor.core.drops import FPS_LIMIT
from stream_doctor.core.limits import Level

LOOK_BACK = 5  # readings before the drop in which a red item still counts as its cause
MEMORY = 30  # readings after which it no longer does

# Most likely first. Discord fits the picture to the upload, so a lower resolution points there.
FPS_CAUSES = ("encoder", "gpu", "cpu", "vram", "upload")
RESOLUTION_CAUSES = ("upload", "encoder", "gpu", "cpu", "vram")

FINE = "Nothing is holding the stream back."


class Diagnosis:
    def __init__(self):
        self._count = 0
        self._drop_began = 1  # the reading in which the current drop, or else the next one, begins
        self._last_red = {}  # item: (in which reading, health, other apps on the encoder)

    def update(self, stream, drops, health, levels, others, wanted_fps):
        """Take one reading. Returns the sentence, or "" without a stream."""
        self._count += 1
        red = {item for item, level in levels.items() if level is Level.RED}
        for item in red:
            self._last_red[item] = self._count, health, others
        if not drops:
            self._drop_began = self._count + 1
        if stream is None:
            return ""
        if not drops:
            return _outlook(red, health, others)

        if "fps" in drops and "resolution" not in drops and _game_is_the_limit(stream, health, wanted_fps):
            return _game_sentence(health, red)
        if "fps" in drops or "resolution" in drops:
            since = max(self._drop_began - LOOK_BACK, self._count - MEMORY)
            for item in RESOLUTION_CAUSES if "resolution" in drops else FPS_CAUSES:
                count, then, others_then = self._last_red.get(item, (0, None, None))
                if count >= since and then:
                    return _sentence(item, then, others_then, "is" if item in red else "was")
        if "fps" in drops and stream.latency_ms * wanted_fps > 1000:
            return (
                f"Encoding takes {stream.latency_ms:.0f} ms per frame, too long for {wanted_fps} fps, "
                "so pick a lower resolution or fps in Discord."
            )
        if "codec" in drops:
            before = drops["codec"].removeprefix("was ")
            return (
                f"Discord switched from {before} to {stream.codec}, "
                f"most likely because someone watching can't play {before}."
            )
        lowered = " and ".join(item for item in ("resolution", "fps") if item in drops)
        culprit = "the connection to Discord" if health.upload_speed else "your internet connection"
        return f"Discord lowered the {lowered} though nothing on this PC is at its limit, so {culprit} is the likely cause."


def _outlook(red, health, others):
    if "game_fps" in red:
        sentence = _game_sentence(health, red)
    else:
        item = next((item for item in FPS_CAUSES if item in red), None)
        if item is None:
            return FINE
        sentence = _sentence(item, health, others, "is")
    return f"Still fine, but {sentence[0].lower()}{sentence[1:]}"


def _game_is_the_limit(stream, health, wanted_fps):
    """The game draws fewer frames than the stream should have, and the stream shows most of them."""
    fps = health.game_fps
    return fps is not None and fps < wanted_fps * FPS_LIMIT and stream.fps >= fps * 0.8


def _game_sentence(health, red):
    advice = "lower its graphics settings" if "gpu" in red else "the stream can't show more"
    return f"The game itself runs at only {health.game_fps:.0f} fps, so {advice}."


def _sentence(item, health, others, verb):
    """What is, or was, at its limit and what helps."""
    if item == "gpu":
        return f"The graphics card {verb} at {health.gpu:.0f}%, so cap the game's fps or lower its settings."
    if item == "encoder" and others:
        other = others[0].removesuffix(".exe")
        return f"The video encoder {verb} at {health.encoder:.0f}% and also works for {other}, so stop that recording first."
    if item == "encoder":
        return f"The video encoder {verb} at {health.encoder:.0f}%, so pick a lower resolution or fps in Discord."
    if item == "vram":
        return (
            f"Graphics memory {verb} at {health.vram:.1f} of {health.vram_total:.1f} GB, "
            "so lower the game's texture quality."
        )
    if item == "cpu":
        return f"The processor {verb} at {health.cpu:.0f}%, so close programs you don't need."
    return (
        f"Your upload {verb} at {health.upload:.1f} of {health.upload_speed} Mbit/s, "
        "so pause other uploads or pick a lower quality in Discord."
    )
