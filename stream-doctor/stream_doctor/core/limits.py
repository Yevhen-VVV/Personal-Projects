"""When a health reading turns yellow or red."""

from enum import IntEnum

from stream_doctor.core.drops import HOLD

# item: (yellow, red). Percentages, except for the game's fps, where lower is worse.
DEFAULT_LIMITS = {
    "gpu": (90, 97),
    "encoder": (75, 90),
    "vram": (90, 95),
    "cpu": (80, 95),
    "game_fps": (55, 30),
    "upload": (70, 90),  # of the upload speed you entered
}


class Level(IntEnum):
    NO_DATA = 0
    GREEN = 1
    YELLOW = 2
    RED = 3


def judged(health):
    """The numbers that the limits are compared with."""
    return {
        "gpu": health.gpu,
        "encoder": health.encoder,
        "vram": _percent(health.vram, health.vram_total),
        "cpu": health.cpu,
        "game_fps": health.game_fps,
        "upload": _percent(health.upload, health.upload_speed),
    }


def _percent(part, whole):
    return None if part is None or not whole else 100 * part / whole


def level(value, yellow, red):
    if value is None:
        return Level.NO_DATA
    value = round(value)  # 59.8 fps is shown as 60, so it is judged as 60 too
    if red < yellow:  # lower is worse
        return Level.RED if value < red else Level.YELLOW if value < yellow else Level.GREEN
    return Level.RED if value >= red else Level.YELLOW if value >= yellow else Level.GREEN


def held_levels(recent, limits):
    """Each item's level after the newest of the `recent` readings. Like a drop, yellow and red have to last."""
    levels = {}
    for item, (yellow, red) in limits.items():
        seen = [level(judged(health)[item], yellow, red) for health in recent]
        if seen[-1] is Level.NO_DATA:
            levels[item] = Level.NO_DATA
        else:
            levels[item] = max(Level.GREEN, min(seen)) if len(seen) >= HOLD else Level.GREEN
    return levels
