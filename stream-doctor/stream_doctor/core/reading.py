"""What one look at the PC returns."""

from dataclasses import dataclass

DISCORD = frozenset({"discord.exe", "discordptb.exe", "discordcanary.exe"})
NEEDS_PERMISSION = "needs your permission once"  # as a game_note: the interface offers the way to give it


def is_discord(app):
    return app.lower() in DISCORD


@dataclass(frozen=True)
class Session:
    """One video being encoded by the graphics card (NVENC)."""

    app: str  # exe name, or "" when Windows no longer lists the process
    codec: str
    width: int
    height: int
    fps: int  # the driver's own average
    latency_ms: float

    @property
    def pixels(self):
        return self.width * self.height


@dataclass(frozen=True)
class Health:
    """How busy the PC is. None means there is no number."""

    gpu: float | None = None  # %
    encoder: float | None = None  # %
    vram: float | None = None  # GB in use
    vram_total: float | None = None
    cpu: float | None = None  # %
    game_fps: float | None = None
    game_note: str = ""  # the game's name, or why there is no fps
    upload: float | None = None  # Mbit/s, everything the PC sends
    upload_speed: int | None = None  # Mbit/s the connection can do, if you told the app


@dataclass(frozen=True)
class Reading:
    sessions: tuple[Session, ...] = ()
    health: Health = Health()
    error: str = ""  # why there are no sessions, in plain English
    fake: bool = False
