import unittest
from unittest import mock

from stream_doctor.core.game import Window
from stream_doctor.core.reading import DISCORD, NEEDS_PERMISSION, Health, Reading
from stream_doctor.core.settings import Settings
from stream_doctor.sources import pc, real
from stream_doctor.sources.fake import GOOD

NAMES = {10: "eldenring.exe", 20: "Discord.exe", 30: "Minecraft.exe"}
GAME = Window(10, "eldenring.exe", True)


class RealReader(unittest.TestCase):
    """The reader with a made-up driver, Windows and PresentMon."""

    def setUp(self):
        self.settings = Settings(upload_speed=40)
        self.card = mock.Mock(read=mock.Mock(return_value=Reading((GOOD,), Health(gpu=71, vram=6, vram_total=12))))
        self.meter = mock.Mock(fps=mock.Mock(return_value=118.4), problem=mock.Mock(return_value=""))
        self.front = GAME
        self.names = NAMES
        for name, new in {
            "NvidiaReader": lambda: self.card,
            "PcReader": lambda: mock.Mock(read=lambda: (37.5, 6.2)),
            "FpsMeter": lambda: self.meter,
            "process_names": lambda: self.names,
            "window_in_front": lambda names: self.front,
        }.items():
            patch = mock.patch.object(real, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        self.reader = real.RealReader(self.settings, fps_allowed=True)

    def test_puts_everything_together(self):
        wanted = Health(
            gpu=71, vram=6, vram_total=12, cpu=37.5, upload=6.2, upload_speed=40, game_fps=118.4, game_note="eldenring"
        )
        self.assertEqual(self.reader.read(), Reading((GOOD,), wanted))
        self.card.read.assert_called_with(NAMES)
        self.meter.watch.assert_called_with(10)

    def test_a_driver_error_does_not_hide_the_rest(self):
        self.card.read.return_value = Reading(error="No driver")
        got = self.reader.read()
        self.assertEqual((got.error, got.health.cpu, got.health.game_fps), ("No driver", 37.5, 118.4))

    def test_no_game(self):
        self.front = None
        self.assertEqual(self.reader.read().health.game_note, "no full-screen game")
        self.meter.watch.assert_called_with(None)

    def test_no_number_yet_or_no_number_at_all(self):
        self.meter.fps.return_value = None
        self.assertEqual(self.reader.read().health.game_note, "measuring…")
        self.meter.problem.return_value = "PresentMon: access denied"
        self.assertEqual(self.reader.read().health.game_note, "PresentMon: access denied")

    def test_a_windowed_game_counts_as_soon_as_you_list_it(self):
        self.front = Window(30, "Minecraft.exe", False)
        self.assertIsNone(self.reader.read().health.game_fps)
        self.settings.windowed_games = ("minecraft.exe",)
        self.assertEqual(self.reader.read().health.game_note, "Minecraft")

    def test_without_permission_presentmon_never_runs(self):
        reader = real.RealReader(self.settings, fps_allowed=False)
        self.assertEqual(reader.read().health.game_note, NEEDS_PERMISSION)
        self.settings.fps_permission_added = True
        self.assertEqual(reader.read().health.game_note, "sign out of Windows and in again")
        reader.close()
        self.meter.watch.assert_not_called()

    def test_closes_what_it_opened(self):
        self.reader.close()
        self.meter.close.assert_called_once_with()
        self.card.close.assert_called_once_with()


class NeverDiscord(unittest.TestCase):
    """Discord is in front and fills the screen, and somebody even listed it as a game."""

    def test_nothing_is_asked_about_its_window_and_presentmon_never_follows_it(self):
        user32, meter = mock.Mock(), mock.Mock()
        user32.GetWindowThreadProcessId.side_effect = lambda window, pid: setattr(pid._obj, "value", 20) or 1
        settings = Settings(windowed_games=tuple(DISCORD))
        with (
            mock.patch.object(real, "FpsMeter", lambda: meter),
            mock.patch.object(real, "PcReader", lambda: mock.Mock(read=lambda: (None, None))),
            mock.patch.object(real, "NvidiaReader", lambda: mock.Mock(read=lambda names: Reading())),
            mock.patch.object(pc.ctypes, "WinDLL", lambda name: user32, create=True),
        ):
            running = [{20: name} for name in ("Discord.exe", "DiscordPTB.exe", "DiscordCanary.exe", "DISCORD.EXE")]
            for names in (*running, {}):  # {}: it started after the list was made
                with mock.patch.object(real, "process_names", lambda names=names: names):
                    reader = real.RealReader(settings, fps_allowed=True)
                    self.assertEqual(reader.read().health.game_note, "no full-screen game")
        self.assertEqual([call.args for call in meter.watch.call_args_list], [(None,)] * 5)
        asked = {call[0] for call in user32.method_calls}
        self.assertEqual(asked, {"GetForegroundWindow", "GetWindowThreadProcessId"})


if __name__ == "__main__":
    unittest.main()
