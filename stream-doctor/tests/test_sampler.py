import sys
import time
import unittest
from unittest import mock

from stream_doctor.core import sampler, wording
from stream_doctor.core.drops import DropWatcher
from stream_doctor.core.encoder import Reading, Session
from stream_doctor.core.sampler import Sampler
from stream_doctor.sources.fake import ALL, OVERLAY, SCENARIOS, FakeReader, discord


class Always:
    """A reader that gives the same answer every time, or raises it."""

    def __init__(self, answer):
        self.answer = answer

    def read(self):
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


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
        self.assertEqual(got.error, "Reading the encoder failed: boom")
        self.assertIsNone(got.stream)
        self.assertEqual(hook.call_count, 1)

    def test_old_numbers_do_not_stay_on_screen_when_readings_stop(self):
        s = Sampler(Always(Reading((discord(),))), DropWatcher())
        s.tick()
        self.assertEqual(s.current().error, "")
        with mock.patch.object(time, "monotonic", return_value=time.monotonic() + sampler.STUCK_AFTER + 1):
            self.assertEqual(s.current().error, "The NVIDIA driver has stopped answering.")
            self.assertIsNone(s.current().stream)

    def test_a_reading_from_a_replaced_reader_is_thrown_away(self):
        s = Sampler(None, DropWatcher())
        s.reader = mock.Mock(read=lambda: setattr(s, "reader", Always(Reading())) or Reading((discord(),)))
        s.tick()
        self.assertIsNone(s.current())

    def test_starts_and_stops_and_reads_once_a_second(self):
        reader = mock.Mock(read=mock.Mock(return_value=Reading()))
        s = Sampler(reader, DropWatcher())
        s.start()
        time.sleep(1.5)
        s.stop()
        self.assertEqual(reader.read.call_count, 2)
        self.assertFalse(s._thread.is_alive())


class FakeStreams(unittest.TestCase):
    """The scripted streams go through the same code as real ones."""

    def headlines(self, name, seconds):
        s = Sampler(FakeReader(name), DropWatcher())
        seen = []
        for _ in range(seconds):
            s.tick()
            self.assertTrue(s.current().fake)
            seen.append(wording.headline(s.current()))
        return list(dict.fromkeys(seen))

    def test_each_scenario_shows_what_its_name_says(self):
        steady = "Stream is steady"
        expected = {
            "Steady stream": [steady],
            "Resolution drops": [steady, "Resolution dropped"],
            "Fps drops": [steady, "Fps dropped"],
            "Falls back to H.264": [steady, "Fell back to H.264"],
            "Other sessions on the encoder": [steady],
            "Stream stops": [steady, "No Discord stream"],
            "Driver error": [steady, "No data"],
        }
        self.assertEqual(set(expected), set(SCENARIOS) - {ALL})
        for name, headlines in expected.items():
            self.assertEqual(self.headlines(name, 60), headlines, name)

    def test_all_in_turn_shows_everything(self):
        self.assertEqual(
            self.headlines(ALL, sum(seconds for seconds, _ in SCENARIOS[ALL])),
            ["Stream is steady", "Resolution dropped", "Fps dropped", "Fell back to H.264", "No Discord stream", "No data"],
        )


class Wording(unittest.TestCase):
    def test_several_drops_in_one_line(self):
        s = Sampler(Always(Reading((discord(),))), DropWatcher())
        for _ in range(3):
            s.tick()
        s.reader = Always(Reading((discord("H.264", (1280, 720), 20),)))
        for _ in range(3):
            s.tick()
        self.assertEqual(wording.headline(s.current()), "Resolution and fps dropped, fell back to H.264")

    def test_no_stream_names_who_else_is_encoding(self):
        got = after(Always(Reading((OVERLAY,))))
        self.assertEqual(
            wording.detail(got),
            "You're not live, or Discord isn't using the NVIDIA encoder. Also encoding: NVIDIA Overlay.",
        )

    def test_tooltip_fits_windows_limit(self):
        longest = after(Always(Reading((discord("Unknown", (5120, 2880), 120, 100.2),), fake=True)))
        self.assertLess(len(wording.tooltip(longest)), 128)
        self.assertIn("5120×2880, 120 fps, 100.2 ms", wording.tooltip(longest))


if __name__ == "__main__":
    unittest.main()
