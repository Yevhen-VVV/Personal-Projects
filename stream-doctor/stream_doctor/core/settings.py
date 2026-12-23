"""The settings file, in %APPDATA%\\StreamDoctor."""

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from stream_doctor.core.limits import DEFAULT_LIMITS

DEFAULT_PROGRAMS = {"OneDrive.exe": True, "steam.exe": True}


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
    high_performance: bool = True  # what stream mode does
    game_mode: bool = True
    close_programs: dict[str, bool] = field(default_factory=DEFAULT_PROGRAMS.copy)  # {exe name: ticked}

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
            high_performance=data.get("high_performance") is not False,
            game_mode=data.get("game_mode") is not False,
            close_programs=_good_programs(data.get("close_programs")),
        )

    def save(self, path):
        save_json(path, asdict(self))


def save_json(path, data):
    """Written to a second file first, so that neither a crash nor a power cut can leave half a file."""
    new = path.with_suffix(".new")
    with open(new, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)
        file.flush()
        os.fsync(file.fileno())
    os.replace(new, path)


def _good_limits(saved):
    limits = DEFAULT_LIMITS.copy()
    for item, pair in saved.items() if type(saved) is dict else ():
        if item in limits and type(pair) is list and [type(limit) for limit in pair] == [int, int]:
            yellow, red = limits[item]
            if pair[0] != pair[1] and (pair[0] < pair[1]) == (yellow < red):
                limits[item] = tuple(pair)
    return limits


def _good_programs(saved):
    if type(saved) is not dict:
        return DEFAULT_PROGRAMS.copy()
    return {name: ticked for name, ticked in saved.items() if type(ticked) is bool}
