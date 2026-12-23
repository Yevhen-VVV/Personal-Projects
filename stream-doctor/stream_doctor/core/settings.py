"""The settings file, in %APPDATA%\\StreamDoctor."""

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path


def data_folder():
    override = os.environ.get("STREAM_DOCTOR_DATA")  # lets tests stay out of the real folder
    return Path(override) if override else Path(os.environ.get("APPDATA") or Path.home()) / "StreamDoctor"


@dataclass
class Settings:
    target_height: int | None = None  # what you picked in Discord, if you told the app
    target_fps: int | None = None
    window_x: int | None = None
    window_y: int | None = None

    @classmethod
    def load(cls, path):
        """Missing, damaged or odd values fall back to the defaults."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        return cls(**{f.name: data[f.name] for f in fields(cls) if type(data.get(f.name)) is int})

    def save(self, path):
        """Written to a second file first, so a crash can't leave half a file."""
        new = path.with_suffix(".new")
        new.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        os.replace(new, path)
