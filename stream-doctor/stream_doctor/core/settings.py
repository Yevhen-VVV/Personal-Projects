"""The settings file, in %APPDATA%\\StreamDoctor."""

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from stream_doctor.core.limits import DEFAULT_LIMITS


def data_folder():
    override = os.environ.get("STREAM_DOCTOR_DATA")  # lets tests stay out of the real folder
    return Path(override) if override else Path(os.environ.get("APPDATA") or Path.home()) / "StreamDoctor"


@dataclass
class Settings:
    target_height: int | None = None  # what you picked in Discord, if you told the app
    target_fps: int | None = None
    window_x: int | None = None
    window_y: int | None = None
    limits: dict[str, tuple[int, int]] = field(default_factory=DEFAULT_LIMITS.copy)
    upload_speed: int | None = None  # Mbit/s
    windowed_games: tuple[str, ...] = ()  # exe names in lower case
    fps_permission_added: bool = False  # by this app, so it can take it back

    @classmethod
    def load(cls, path):
        """Missing, damaged or odd values fall back to the defaults."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        numbers = ("target_height", "target_fps", "window_x", "window_y", "upload_speed")
        games = data.get("windowed_games")
        return cls(
            **{name: data[name] for name in numbers if type(data.get(name)) is int},
            limits=_good_limits(data.get("limits")),
            windowed_games=tuple(name for name in games if type(name) is str) if type(games) is list else (),
            fps_permission_added=data.get("fps_permission_added") is True,
        )

    def save(self, path):
        """Written to a second file first, so a crash can't leave half a file."""
        new = path.with_suffix(".new")
        new.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        os.replace(new, path)


def _good_limits(saved):
    limits = DEFAULT_LIMITS.copy()
    for item, pair in saved.items() if type(saved) is dict else ():
        if item in limits and type(pair) is list and [type(limit) for limit in pair] == [int, int]:
            yellow, red = limits[item]
            if pair[0] != pair[1] and (pair[0] < pair[1]) == (yellow < red):
                limits[item] = tuple(pair)
    return limits
