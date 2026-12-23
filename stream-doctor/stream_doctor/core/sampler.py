"""Takes one reading a second in the background."""

import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field

from stream_doctor.core.diagnosis import Diagnosis
from stream_doctor.core.drops import HOLD
from stream_doctor.core.limits import DEFAULT_LIMITS, Level, held_levels
from stream_doctor.core.reading import Health, Reading, Session, is_discord

INTERVAL = 1.0
STUCK_AFTER = 5.0


@dataclass(frozen=True)
class Snapshot:
    """Everything the interface shows. Replaced as a whole, never edited."""

    taken: float  # time.monotonic()
    stream: Session | None = None
    discord_count: int = 0
    others: tuple[str, ...] = ()  # other apps using the encoder
    drops: dict[str, str] = field(default_factory=dict)
    health: Health = Health()
    levels: dict[str, Level] = field(default_factory=dict)
    diagnosis: str = ""
    error: str = ""
    fake: bool = False


class Sampler:
    """The interface only calls `current()`. It may replace `reader`, `watcher` or `limits` at any time."""

    def __init__(self, reader, watcher, limits=DEFAULT_LIMITS):
        self.reader = reader
        self.watcher = watcher
        self.limits = limits
        self.snapshot = None  # until the first reading
        self._reader_in_use = None
        self._recent = self._diagnosis = None  # belong to the reader in use
        self._created = time.monotonic()
        self._last_failure = ""
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._run, name="sampler", daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stopping.set()
        self._thread.join(timeout=STUCK_AFTER)

    def _run(self):
        due = time.monotonic()
        while not self._stopping.is_set():
            self.tick()
            due = max(due + INTERVAL, time.monotonic())  # never catch up after a pause
            self._stopping.wait(due - time.monotonic())
        self._close_reader()

    def _close_reader(self):
        if self._reader_in_use:
            self._reader_in_use.close()

    def current(self):
        """The latest snapshot, or an error once readings stop coming."""
        latest = self.snapshot
        taken = latest.taken if latest else self._created
        if time.monotonic() - taken > STUCK_AFTER:
            error = "Readings have stopped. The NVIDIA driver may not be answering."
            return Snapshot(taken, error=error, fake=bool(latest and latest.fake))
        return latest

    def tick(self):
        reader, watcher = self.reader, self.watcher
        if reader is not self._reader_in_use:
            self._close_reader()
            self._reader_in_use = reader
            self._recent, self._diagnosis = deque(maxlen=HOLD), Diagnosis()

        reading = self._read(reader)
        self._recent.append(reading.health)
        discord = [s for s in reading.sessions if is_discord(s.app)]
        stream = max(discord, key=lambda s: s.pixels, default=None)
        others = tuple(sorted({s.app for s in reading.sessions if s.app and not is_discord(s.app)}))
        drops = watcher.update(stream)
        levels = held_levels(self._recent, self.limits)
        snapshot = Snapshot(
            taken=time.monotonic(),
            stream=stream,
            discord_count=len(discord),
            others=others,
            drops=drops,
            health=reading.health,
            levels=levels,
            diagnosis=self._diagnosis.update(stream, drops, reading.health, levels, others, watcher.wanted_fps),
            error=reading.error,
            fake=reading.fake,
        )
        if reader is self.reader and watcher is self.watcher:  # not replaced meanwhile
            self.snapshot = snapshot

    def _read(self, reader):
        try:
            return reader.read()
        except Exception as error:  # a bug must not leave old numbers on screen as if they were live
            if str(error) != self._last_failure:
                self._last_failure = str(error)
                sys.excepthook(*sys.exc_info())  # goes to crash.log
            return Reading(error=f"Taking a reading failed: {error}")
