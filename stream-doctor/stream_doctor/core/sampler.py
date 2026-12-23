"""Takes one reading a second in the background."""

import sys
import threading
import time
from dataclasses import dataclass, field

from stream_doctor.core.encoder import Reading, Session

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
    error: str = ""
    fake: bool = False


class Sampler:
    """The interface only calls `current()`. It may replace `reader` or `watcher` at any time."""

    def __init__(self, reader, watcher):
        self.reader = reader
        self.watcher = watcher
        self.snapshot = None  # until the first reading
        self._created = time.monotonic()
        self._last_failure = ""
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._run, name="sampler", daemon=True)

    def start(self):
        self._thread.start()

    def stop(self):
        self._stopping.set()
        self._thread.join(timeout=2)

    def _run(self):
        due = time.monotonic()
        while not self._stopping.is_set():
            self.tick()
            due = max(due + INTERVAL, time.monotonic())  # never catch up after a pause
            self._stopping.wait(due - time.monotonic())

    def current(self):
        """The latest snapshot, or an error once readings stop coming."""
        latest = self.snapshot
        taken = latest.taken if latest else self._created
        if time.monotonic() - taken > STUCK_AFTER:
            return Snapshot(taken, error="The NVIDIA driver has stopped answering.", fake=bool(latest and latest.fake))
        return latest

    def tick(self):
        reader, watcher = self.reader, self.watcher
        reading = self._read(reader)
        discord = [s for s in reading.sessions if s.is_discord]
        stream = max(discord, key=lambda s: s.pixels, default=None)
        snapshot = Snapshot(
            taken=time.monotonic(),
            stream=stream,
            discord_count=len(discord),
            others=tuple(sorted({s.app for s in reading.sessions if s.app and not s.is_discord})),
            drops=watcher.update(stream),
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
            return Reading(error=f"Reading the encoder failed: {error}")
