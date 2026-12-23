"""Scripted streams, so everything can be tested without going live."""

from itertools import count

from stream_doctor.core.encoder import Reading, Session


def discord(codec="AV1", size=(2560, 1440), fps=60, latency_ms=3.2):
    return Session("Discord.exe", codec, *size, fps, latency_ms)


GOOD = discord()
OVERLAY = Session("NVIDIA Overlay.exe", "H.264", 2560, 1440, 60, 4.1)

# name: [(seconds, sessions or an error), ...], played in a loop
SCENARIOS = {
    "Steady stream": [(8, [GOOD])],
    "Resolution drops": [(8, [GOOD]), (8, [discord(size=(1280, 720), latency_ms=1.4)])],
    "Fps drops": [(8, [GOOD]), (8, [discord(fps=38, latency_ms=9.7)])],
    "Falls back to H.264": [(8, [GOOD]), (8, [discord("H.264", latency_ms=2.6)])],
    "Other sessions on the encoder": [(8, [GOOD, discord(size=(1280, 720), latency_ms=1.4), OVERLAY])],
    "Stream stops": [(8, [GOOD]), (12, [])],
    "Driver error": [(4, [GOOD]), (6, "The NVIDIA driver didn't answer: Driver Not Loaded")],
}
ALL = "All of these in turn"
SCENARIOS[ALL] = [step for steps in SCENARIOS.values() for step in steps]


class FakeReader:
    """Moves on one scripted second with every read."""

    def __init__(self, name):
        self._seconds = [content for seconds, content in SCENARIOS[name] for _ in range(seconds)]
        self._count = count()

    def read(self):
        n = next(self._count)
        content = self._seconds[n % len(self._seconds)]
        if isinstance(content, str):
            return Reading(error=content, fake=True)
        # A real encoder is never perfectly still.
        return Reading(
            tuple(
                Session(s.app, s.codec, s.width, s.height, s.fps - (n % 4 == 3), s.latency_ms + n % 3 / 10)
                for s in content
            ),
            fake=True,
        )

    def close(self):
        pass
