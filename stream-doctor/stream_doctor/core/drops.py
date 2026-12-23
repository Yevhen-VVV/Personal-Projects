"""Notices when the stream's resolution, frame rate or codec gets worse.

The app can't see what was picked in Discord. So it compares the stream with the
target you set or, without one, with the best this stream has held so far.
"""

from collections import deque

HOLD = 3  # readings in a row before a change counts, so a one-second dip is ignored
ENDED_AFTER = 10  # readings without a stream before the next one starts fresh
SIZE_LIMIT = 0.95  # a game window can lose a few pixels without the stream dropping
FPS_LIMIT = 0.9
CODEC_RANK = {"H.264": 1, "HEVC": 2, "AV1": 3}


def size_text(session):
    return f"{session.width}×{session.height}"


class DropWatcher:
    def __init__(self, target_height=None, target_fps=None):
        self.target_height = target_height
        self.target_fps = target_fps
        self._start_over()

    def _start_over(self):
        self._recent = deque(maxlen=HOLD)
        self._missing = 0
        self._best_size = self._best_codec = None  # the session that held it
        self._best_fps = 0

    @property
    def wanted_fps(self):
        return self.target_fps or self._best_fps

    def update(self, stream):
        """Take one reading. Returns {"resolution": "was 2560×1440", ...}, empty if all is well."""
        if stream is None:
            self._missing += 1
            if self._missing >= ENDED_AFTER:
                self._start_over()
            return {}
        self._missing = 0
        self._recent.append(stream)
        if len(self._recent) < HOLD:
            return {}

        checks = {"codec": self._codec(), "resolution": self._resolution(), "fps": self._fps()}
        return {item: note for item, note in checks.items() if note}

    def _resolution(self):
        held = min(self._recent, key=lambda s: s.pixels)
        if self._best_size is None or held.pixels > self._best_size.pixels:
            self._best_size = held
        if self.target_height:
            # An ultrawide picture can match the target in width instead of height.
            height = self.target_height * SIZE_LIMIT
            if all(s.height < height and s.width < height * 16 / 9 for s in self._recent):
                return f"target {self.target_height}p"
        elif all(s.pixels < self._best_size.pixels * SIZE_LIMIT for s in self._recent):
            return f"was {size_text(self._best_size)}"
        return ""

    def _fps(self):
        self._best_fps = max(self._best_fps, min(s.fps for s in self._recent))
        if all(s.fps < self.wanted_fps * FPS_LIMIT for s in self._recent):
            return f"target {self.target_fps}" if self.target_fps else f"was {self._best_fps}"
        return ""

    def _codec(self):
        ranks = [CODEC_RANK.get(s.codec, 0) for s in self._recent]
        if 0 in ranks:  # the driver didn't name the codec
            return ""
        best = CODEC_RANK.get(self._best_codec, 0)
        if min(ranks) > best:
            self._best_codec = min(self._recent, key=lambda s: CODEC_RANK[s.codec]).codec
        return f"was {self._best_codec}" if max(ranks) < best else ""
