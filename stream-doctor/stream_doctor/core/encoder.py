"""What one look at the graphics card's video encoder (NVENC) returns."""

from dataclasses import dataclass

DISCORD = frozenset({"discord.exe", "discordptb.exe", "discordcanary.exe"})


@dataclass(frozen=True)
class Session:
    """One video being encoded."""

    app: str  # exe name, or "" when Windows no longer lists the process
    codec: str
    width: int
    height: int
    fps: int  # the driver's own average
    latency_ms: float

    @property
    def pixels(self):
        return self.width * self.height

    @property
    def is_discord(self):
        return self.app.lower() in DISCORD


@dataclass(frozen=True)
class Reading:
    sessions: tuple[Session, ...] = ()
    error: str = ""  # why there is no data, in plain English
    fake: bool = False
