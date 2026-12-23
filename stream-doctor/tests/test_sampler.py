import sys
import time
import unittest
from dataclasses import replace
from unittest import mock

from stream_doctor.core import sampler, wording
from stream_doctor.core.diagnosis import FINE
from stream_doctor.core.drops import DropWatcher
from stream_doctor.core.limits import DEFAULT_LIMITS, Level
from stream_doctor.core.reading import Health, Reading, Session
from stream_doctor.core.sampler import Sampler
from stream_doctor.core.stream_mode import ON, Status
from stream_doctor.sources.fake import ALL, CALM, GOOD, OVERLAY, SCENARIOS, FakeReader, discord, scene


class Always:
    """A reader that gives the same answer every time, or raises it."""

    def __init__(self, answer):
        self.answer = answer

    def read(self):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    def close(self):
        self.closed = True


def after(reader, ticks=1, watcher=None):
    s = Sampler(reader, watcher or DropWatcher())
    for _ in range(ticks):
        s.tick()
    return s.current()


class PickingTheStream(unittest.TestCase):
    def test_largest_discord_session_wins_and_other_apps_are_named(self):
        small, large = discord(size=(1280, 720)), discord()
        got = after(Always(Reading((OVERLAY, small, large))))
        self.assertEqual((got.stream, got.discord_count, got.others), (large, 2, ("NVIDIA Overlay.exe",)))

    def test_every_discord_version_counts_whatever_the_case(self):
        for name in ("Discord.exe", "DISCORD.EXE", "DiscordPTB.exe", "DiscordCanary.exe"):
            self.assertIsNotNone(after(Always(Reading((Session(name, "AV1", 1920, 1080, 60, 2),)))).stream, name)

    def test_other_apps_are_never_taken_for_discord(self):
        for name in ("", "obs64.exe", "NotDiscord.exe", "discord.exe.exe"):
            self.assertIsNone(after(Always(Reading((Session(name, "AV1", 1920, 1080, 60, 2),)))).stream, name)


class WhenThingsGoWrong(unittest.TestCase):
    def test_a_bug_in_a_reader_shows_as_an_error_and_is_logged_once(self):
        with mock.patch.object(sys, "excepthook") as hook:
            got = after(Always(RuntimeError("boom")), ticks=5)
        self.assertEqual(got.error, "Taking a reading failed: boom")
        self.assertIsNone(got.stream)
        self.assertEqual(set(got.levels.values()), {Level.NO_DATA})
        self.assertEqual(hook.call_count, 1)

    def test_old_numbers_do_not_stay_on_screen_when_readings_stop(self):
        s = Sampler(Always(Reading((discord(),))), DropWatcher())
        s.tick()
        self.assertEqual(s.current().error, "")
        with mock.patch.object(time, "monotonic", return_value=time.monotonic() + sampler.STUCK_AFTER + 1):
            self.assertEqual(s.current().error, "Readings have stopped. The NVIDIA driver may not be answering.")
            self.assertIsNone(s.current().stream)
            self.assertEqual((s.current().health, s.current().levels), (Health(), {}))

    def test_a_reading_from_a_replaced_reader_is_thrown_away(self):
        s = Sampler(None, DropWatcher())
        s.reader = mock.Mock(read=lambda: setattr(s, "reader", Always(Reading())) or Reading((discord(),)))
        s.tick()
        self.assertIsNone(s.current())

    def test_a_replaced_reader_is_closed_and_leaves_nothing_behind(self):
        old, new = Always(scene(GOOD, gpu=99)), Always(scene(GOOD))
        s = Sampler(old, DropWatcher())
        for _ in range(3):
            s.tick()
        self.assertEqual(s.current().levels["gpu"], Level.RED)
        s.reader = new
        s.reader.answer = scene(GOOD, gpu=99)
        s.tick()
        self.assertTrue(old.closed)
        self.assertFalse(hasattr(new, "closed"))
        self.assertEqual(s.current().levels["gpu"], Level.GREEN)  # counts to three again
        self.assertEqual(s.current().diagnosis, FINE)

    def test_the_last_reader_is_closed_when_the_app_ends(self):
        reader = Always(Reading())
        s = Sampler(reader, DropWatcher())
        s.start()
        time.sleep(0.2)
        s.stop()
        self.assertTrue(reader.closed)

    def test_starts_and_stops_and_reads_once_a_second(self):
        reader = mock.Mock(read=mock.Mock(return_value=Reading()))
        s = Sampler(reader, DropWatcher())
        s.start()
        time.sleep(1.5)
        s.stop()
        self.assertEqual(reader.read.call_count, 2)
        self.assertFalse(s._thread.is_alive())


class HealthNumbers(unittest.TestCase):
    def test_goes_through_with_its_levels(self):
        got = after(Always(scene(GOOD, gpu=99, cpu=85)), ticks=3)
        self.assertEqual(got.health, replace(CALM, gpu=99, cpu=85))
        wanted = {"gpu": Level.RED, "cpu": Level.YELLOW}
        self.assertEqual({item: got.levels[item] for item in wanted}, wanted)

    def test_an_error_from_the_driver_does_not_hide_the_rest(self):
        got = after(Always(Reading(health=Health(cpu=99), error="No driver")), ticks=3)
        self.assertEqual((got.error, got.levels["cpu"], got.levels["gpu"]), ("No driver", Level.RED, Level.NO_DATA))

    def test_new_limits_count_at_once_and_keep_the_comparison(self):
        s = Sampler(Always(scene(GOOD, gpu=80)), DropWatcher())
        for _ in range(3):
            s.tick()
        s.limits = DEFAULT_LIMITS | {"gpu": (70, 75)}
        s.reader.answer = scene(discord(size=(1280, 720)), gpu=80)
        for _ in range(3):
            s.tick()
        self.assertEqual(s.current().levels["gpu"], Level.RED)
        self.assertEqual(s.current().drops, {"resolution": "was 2560×1440"})


class FakeStreams(unittest.TestCase):
    """The scripted streams go through the same code as real ones."""

    def play(self, name, seconds):
        """The different (headline, start of the diagnosis) in the order they appear."""
        s = Sampler(FakeReader(name), DropWatcher())
        seen = []
        for _ in range(seconds):
            s.tick()
            self.assertTrue(s.current().fake)
            seen.append((wording.headline(s.current()), " ".join(s.current().diagnosis.split()[:3])))
        return list(dict.fromkeys(seen))

    FINE = ("Stream is steady", "Nothing is holding")
    EXPECTED = {
        "Steady stream": [],
        "Upload is full": [("Resolution dropped", "Your upload is")],
        "Game uses the whole graphics card": [("Fps dropped", "The graphics card")],
        "Encoder is overloaded": [("Fps dropped", "The video encoder")],
        "Processor is overloaded": [("Fps dropped", "The processor is")],
        "Graphics memory is full": [("Fps dropped", "Graphics memory is")],
        "Game itself is slow": [("Fps dropped", "The game itself")],
        "Connection is poor": [("Resolution and fps dropped", "Discord lowered the")],
        "Falls back to H.264": [("Fell back to H.264", "Discord switched from")],
        "Trouble ahead": [("Stream is steady", "Still fine, but")],
        "Several sessions on the encoder": [],
        "Stream stops": [("No Discord stream", "")],
        "Driver error": [("No data", "")],
    }

    def test_each_scenario_shows_what_its_name_says(self):
        self.assertEqual(set(self.EXPECTED), set(SCENARIOS) - {ALL})
        for name, expected in self.EXPECTED.items():
            self.assertEqual(self.play(name, 60), [self.FINE, *expected], name)

    def test_all_in_turn_shows_everything(self):
        everything = [self.FINE, *(each for expected in self.EXPECTED.values() for each in expected)]
        self.assertEqual(self.play(ALL, sum(seconds for seconds, _ in SCENARIOS[ALL])), everything)


class Wording(unittest.TestCase):
    def test_several_drops_in_one_line(self):
        s = Sampler(Always(Reading((discord(),))), DropWatcher())
        for _ in range(3):
            s.tick()
        s.reader = Always(Reading((discord("H.264", (1280, 720), 20),)))
        for _ in range(3):
            s.tick()
        self.assertEqual(wording.headline(s.current()), "Resolution and fps dropped, fell back to H.264")

    def test_health_in_numbers_and_notes(self):
        got = after(Always(scene(GOOD, discord(size=(1280, 720)), OVERLAY)), ticks=3)
        self.assertEqual(
            wording.health_values(got.health),
            {"gpu": "72%", "encoder": "24%", "vram": "7.9 GB", "cpu": "36%", "game_fps": "118", "upload": "6.2 Mbit/s"},
        )
        self.assertEqual(
            wording.health_notes(got),
            {"encoder": "Discord (2), NVIDIA Overlay", "game_fps": "game", "vram": "of 12.0 GB", "upload": "of 10 Mbit/s"},
        )

    def test_health_without_numbers(self):
        got = after(Always(Reading()))
        self.assertEqual(set(wording.health_values(got.health).values()), {"–"})
        self.assertEqual(set(wording.health_notes(got).values()), {""})

    def test_asks_for_the_upload_speed_until_it_is_known(self):
        got = after(Always(scene(GOOD, upload_speed=None)))
        self.assertEqual(wording.health_notes(got)["upload"], "enter your speed under Limits")

    def test_every_colour_has_a_word(self):
        words = [wording.level_word("cpu", level) for level in Level]
        self.assertEqual(words, ["", "ok", "high", "too high"])
        self.assertEqual([wording.level_word("game_fps", level) for level in Level], ["", "ok", "low", "too low"])

    def test_tooltip_fits_windows_limit(self):
        steady = after(Always(Reading((discord("H.264", (5120, 2880), 120, 100.2),), fake=True)))
        longest = replace(steady, drops=dict.fromkeys(("codec", "resolution", "fps"), ""))
        text = wording.tooltip(longest, Status(ON))
        self.assertLess(len(text), 128)
        for part in ("fps dropped, fell back", "5120×2880, 120 fps, 100.2 ms", "Stream mode is on", "FAKE DATA"):
            self.assertIn(part, text)
        self.assertNotIn("Stream mode", wording.tooltip(longest, Status()))


if __name__ == "__main__":
    unittest.main()
