"""One look at the PC, put together from NVIDIA's driver, Windows and PresentMon."""

from dataclasses import replace

from stream_doctor.core.game import GameFinder
from stream_doctor.core.reading import NEEDS_PERMISSION
from stream_doctor.sources.nvidia import NvidiaReader
from stream_doctor.sources.pc import PcReader, window_in_front
from stream_doctor.sources.presentmon import FpsMeter
from stream_doctor.sources.processes import process_names


class RealReader:
    def __init__(self, settings, fps_allowed):
        self._settings = settings
        self._card = NvidiaReader()
        self._pc = PcReader()
        self._games = GameFinder()
        self._fps = FpsMeter() if fps_allowed else None

    def read(self):
        names = process_names()
        reading = self._card.read(names)
        cpu, upload = self._pc.read()
        fps, note = self._game_fps(names)
        health = replace(
            reading.health,
            cpu=cpu,
            upload=upload,
            upload_speed=self._settings.upload_speed,
            game_fps=fps,
            game_note=note,
        )
        return replace(reading, health=health)

    def close(self):
        if self._fps:
            self._fps.close()
        self._card.close()

    def _game_fps(self, names):
        """(fps, the game's name), or (None, why not)."""
        if self._fps is None:
            added = self._settings.fps_permission_added
            return None, "sign out of Windows and in again" if added else NEEDS_PERMISSION
        game = self._games.update(window_in_front(names), names, self._settings.windowed_games)
        self._fps.watch(game.pid if game else None)
        if game is None:
            return None, "no full-screen game"
        fps = self._fps.fps()
        if fps is None:
            return None, self._fps.problem() or "measuring…"
        return fps, game.app.removesuffix(".exe")
