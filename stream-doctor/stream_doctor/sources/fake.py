"""Scripted streams, so everything can be tested without going live."""

from dataclasses import replace
from itertools import count

from stream_doctor.core.reading import Health, Reading, Session


def discord(codec="AV1", size=(2560, 1440), fps=60, latency_ms=3.2):
    return Session("Discord.exe", codec, *size, fps, latency_ms)


GOOD = discord()
SMALL = discord(size=(1280, 720), latency_ms=1.4)
OVERLAY = Session("NVIDIA Overlay.exe", "H.264", 2560, 1440, 60, 4.1)
CALM = Health(
    gpu=72,
    encoder=24,
    vram=7.9,
    vram_total=12.0,
    cpu=36,
    game_fps=118,
    game_note="game",
    upload=6.2,
    upload_speed=10,
)


def scene(*sessions, **changes):
    return Reading(sessions, replace(CALM, **changes), fake=True)


NO_DRIVER = Reading(
    health=replace(CALM, gpu=None, encoder=None, vram=None, vram_total=None),
    error="The NVIDIA driver didn't answer: Driver Not Loaded",
    fake=True,
)
# name: [(seconds, what is seen), ...], played in a loop
SCENARIOS = {
    "Steady stream": [(8, scene(GOOD))],
    "Upload is full": [(8, scene(GOOD)), (8, scene(SMALL, upload=9.6))],
    "Game uses the whole graphics card": [(8, scene(GOOD)), (8, scene(discord(fps=38, latency_ms=9.7), gpu=99))],
    "Encoder is overloaded": [(8, scene(GOOD)), (8, scene(discord(fps=41, latency_ms=21.5), OVERLAY, encoder=97))],
    "Processor is overloaded": [(8, scene(GOOD)), (8, scene(discord(fps=44, latency_ms=6.8), cpu=98))],
    "Graphics memory is full": [(8, scene(GOOD)), (8, scene(discord(fps=35, latency_ms=8.3), vram=11.8))],
    "Game itself is slow": [(8, scene(GOOD)), (8, scene(discord(fps=41), game_fps=42))],
    "Connection is poor": [(8, scene(GOOD)), (8, scene(discord(size=(1280, 720), fps=40, latency_ms=1.4)))],
    "Falls back to H.264": [(8, scene(GOOD)), (8, scene(discord("H.264", latency_ms=2.6)))],
    "Trouble ahead": [(8, scene(GOOD)), (8, scene(GOOD, gpu=99))],
    "Several sessions on the encoder": [(8, scene(GOOD, SMALL, OVERLAY))],
    "Stream stops": [(8, scene(GOOD)), (12, scene())],
    "Driver error": [(4, scene(GOOD)), (6, NO_DRIVER)],
}
ALL = "All of these in turn"
SCENARIOS[ALL] = [step for steps in SCENARIOS.values() for step in steps]


class FakeReader:
    """Moves on one scripted second with every read."""

    def __init__(self, name):
        self._seconds = [reading for seconds, reading in SCENARIOS[name] for _ in range(seconds)]
        self._count = count()

    def read(self):
        n = next(self._count)
        reading = self._seconds[n % len(self._seconds)]
        health = reading.health
        # Real numbers are never perfectly still.
        return replace(
            reading,
            sessions=tuple(
                replace(s, fps=s.fps - (n % 4 == 3), latency_ms=s.latency_ms + n % 3 / 10) for s in reading.sessions
            ),
            health=replace(
                health, cpu=health.cpu + n % 3, game_fps=health.game_fps - n % 2, upload=health.upload + n % 3 / 10
            ),
        )

    def close(self):
        pass
