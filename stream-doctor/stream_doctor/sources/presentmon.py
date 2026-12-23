"""The game's own fps, from Intel's PresentMon.

PresentMon runs as a separate program and is told to follow the game's process and
no other. It reads Windows' log of drawn frames and puts nothing into the game.
"""

import subprocess
import threading
import time
from collections import defaultdict, deque
from contextlib import suppress
from pathlib import Path

EXE = Path(__file__).parent.parent / "presentmon" / "PresentMon-2.6.1-x64.exe"
SESSION = ("--session_name", "StreamDoctor")
FOLLOW = (
    *SESSION,
    "--stop_existing_session",  # one left behind by a crash, or the one for the last game
    "--terminate_on_proc_exit",
    "--output_stdout",
    "--no_console_stats",
    "--no_track_gpu",
    "--no_track_input",
)
STOP = (*SESSION, "--terminate_existing_session")

SILENT_AFTER = 3  # seconds without a frame until the game counts as standing still
RETRY_AFTER = 30  # seconds
HIDDEN = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # only exists on Windows


class FrameLog:
    """The last second of frames, from the lines PresentMon prints."""

    def __init__(self):
        self.error = ""  # what PresentMon complained about
        self._lock = threading.Lock()
        self._columns = None
        self._frames = deque()  # (swap chain, time in ms, ms since the frame before)
        self._last_heard = None

    def take(self, line):
        line = line.strip()
        if line.startswith("error: "):
            self.error = line.removeprefix("error: ")
        cells = line.split(",")
        if self._columns is None:
            if "MsBetweenPresents" in cells:
                # Counted from the right. A comma in the game's name would shift the count from the left,
                # and letters PresentMon can't print make it leave out the first few columns.
                names = ("SwapChainAddress", "TimeInMs", "MsBetweenPresents")
                self._columns = [cells.index(name) - len(cells) for name in names]
            return
        chain, at, gap = self._columns
        try:
            frame = cells[chain] if len(cells) >= -chain else "", float(cells[at]), float(cells[gap])
        except (IndexError, ValueError):  # a message, or a frame without these numbers
            return
        with self._lock:
            self._last_heard = time.monotonic()
            self._frames.append(frame)
            while self._frames[0][1] <= frame[1] - 1000:
                self._frames.popleft()

    def fps(self):
        """None until the first frame."""
        with self._lock:
            if self._last_heard is None:
                return None
            if time.monotonic() - self._last_heard > SILENT_AFTER:
                return 0.0
            chains = defaultdict(list)
            for chain, _at, gap in self._frames:
                chains[chain].append(gap)
        gaps = max(chains.values(), key=len)  # the game itself, not a small extra window
        return 1000 * len(gaps) / sum(gaps) if sum(gaps) > 0 else None


class FpsMeter:
    def __init__(self, program=(str(EXE),), patience=3):
        self._program = program
        self._patience = patience  # seconds PresentMon gets to end by itself
        self._pid = None  # of the game
        self._process = None  # of PresentMon
        self._log = FrameLog()
        self._error = ""
        self._retry_at = 0

    def watch(self, pid):
        """Follow the game with this process id from now on, or nothing."""
        if pid == self._pid and (pid is None or self._running() or time.monotonic() < self._retry_at):
            return
        if pid is None:
            self.close()
        else:
            self._start(pid)

    def fps(self):
        return self._log.fps() if self._running() else None

    def problem(self):
        """Why PresentMon isn't running although there is a game, or ""."""
        if self._process and not self._running():
            return f"PresentMon: {self._log.error or f'stopped with code {self._process.returncode}'}"
        return self._error

    def close(self):
        """Ends the trace, and PresentMon with it."""
        give_up = time.monotonic() + self._patience
        while self._running() and time.monotonic() < give_up:  # it may not have begun its trace yet
            self._end_trace()
            self._wait(0.5)
        if self._running():
            self._process.kill()
            self._wait(1)
            self._end_trace()  # without PresentMon, Windows would keep it running
        self._pid = self._process = None
        self._error = ""

    def _running(self):
        return self._process is not None and self._process.poll() is None

    def _wait(self, seconds):
        with suppress(subprocess.TimeoutExpired):
            self._process.wait(seconds)

    def _end_trace(self):
        quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        with suppress(OSError, subprocess.TimeoutExpired):
            subprocess.run([*self._program, *STOP], timeout=10, creationflags=HIDDEN, **quiet)

    def _start(self, pid):
        self._pid = pid
        self._process, self._log, self._error = None, FrameLog(), ""
        self._retry_at = time.monotonic() + RETRY_AFTER
        try:
            self._process = subprocess.Popen(
                [*self._program, "--process_id", str(pid), *FOLLOW],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=HIDDEN,
            )
        except OSError as error:
            self._error = f"PresentMon can't start: {error}"
            return
        threading.Thread(target=_listen, args=(self._process, self._log), name="presentmon", daemon=True).start()


def _listen(process, log):
    with process:  # waits for its end, so it is cleaned up even after another one took over
        for line in process.stdout:
            log.take(line)
