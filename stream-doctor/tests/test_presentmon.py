import hashlib
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from stream_doctor.sources import presentmon
from stream_doctor.sources.presentmon import EXE, FpsMeter, FrameLog

HERE = Path(__file__).parent
HEADER = "Application,ProcessID,SwapChainAddress,PresentMode,TimeInMs,MsBetweenPresents,MsFlipDelay"


def log_of(*lines):
    log = FrameLog()
    for line in lines:
        log.take(line + "\n")
    return log


def frames(count, gap, chain="0x1", app="game.exe", start=0.0):
    return [f"{app},10,{chain},Composed: Flip,{start + n * gap},{gap},NA" for n in range(1, count + 1)]


class ReadingTheOutput(unittest.TestCase):
    def test_a_real_recording(self):
        """From PresentMon's own test files (MIT), cut to the columns this app asks for.

        Frames 11.1 ms apart, and a second swap chain that draws only a few frames.
        """
        log = log_of(*(HERE / "presentmon_recording.csv").read_text(encoding="ascii").splitlines())
        self.assertAlmostEqual(log.fps(), 90.28, places=2)

    def test_counts_only_the_last_second(self):
        log = log_of(HEADER, *frames(60, 100), *frames(100, 10, start=6000))
        self.assertAlmostEqual(log.fps(), 100)

    def test_long_frames_count_in_full(self):
        self.assertAlmostEqual(log_of(HEADER, *frames(4, 500)).fps(), 2)

    def test_the_busiest_swap_chain_is_the_game(self):
        log = log_of(HEADER, *frames(5, 100, chain="0x2"), *frames(50, 10), *frames(5, 100, chain="0x3"))
        self.assertAlmostEqual(log.fps(), 100)

    def test_a_name_with_commas(self):
        self.assertAlmostEqual(log_of(HEADER, *frames(9, 20, app="Papers, Please, 2.exe")).fps(), 50)

    def test_a_name_presentmon_cannot_print(self):
        # Its C library gives up at the first such letter, and the columns up to the present flags are lost.
        header, *rows = (HERE / "presentmon_recording.csv").read_text(encoding="ascii").splitlines()
        cut = ["Pok," + ",".join(row.split(",")[6:]) for row in rows]
        self.assertAlmostEqual(log_of(header, *cut).fps(), 90, delta=1)

    def test_before_the_first_frame(self):
        self.assertIsNone(log_of().fps())
        self.assertIsNone(log_of("warning: something harmless", HEADER).fps())

    def test_a_game_that_stopped_drawing_has_no_fps_left(self):
        log = log_of(HEADER, *frames(9, 20))
        with mock.patch.object(time, "monotonic", return_value=time.monotonic() + presentmon.SILENT_AFTER + 1):
            self.assertEqual(log.fps(), 0)

    def test_rows_without_numbers_are_skipped(self):
        log = log_of(HEADER, *frames(9, 20), "game.exe,10,0x1,Composed: Flip,NA,NA,NA", "", "warning: lost some events")
        self.assertAlmostEqual(log.fps(), 50)


class RunningIt(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.stand_in = sys.executable, str(HERE / "fake_presentmon.py"), folder.name
        self.meter = FpsMeter(self.stand_in, patience=30)  # Python starts far more slowly than PresentMon
        self.addCleanup(self.meter.close)

    def calls(self):
        return (self.folder / "calls.txt").read_text(encoding="utf-8").splitlines()

    def wait_for(self, what, seconds=15):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if found := what():
                return found
            time.sleep(0.05)
        self.fail("nothing happened")

    def test_follows_the_game_and_only_the_game(self):
        self.meter.watch(100)
        self.assertEqual((self.meter.fps(), self.meter.problem()), (None, ""))
        self.assertAlmostEqual(self.wait_for(self.meter.fps), 100)
        self.meter.watch(100)
        self.assertEqual([call.split()[:2] for call in self.calls()], [["--process_id", "100"]])

    def test_a_new_game_takes_over(self):
        self.meter.watch(100)
        self.wait_for(self.meter.fps)
        first = self.meter._process
        self.meter.watch(200)
        self.assertIsNone(self.meter.fps())  # none of the old game's frames
        self.assertAlmostEqual(self.wait_for(self.meter.fps), 50)
        self.wait_for(lambda: first.returncode is not None)

    def test_ends_with_its_trace_when_the_game_is_gone(self):
        self.meter.watch(100)
        self.wait_for(self.meter.fps)
        process = self.meter._process
        self.meter.watch(None)
        self.assertEqual(process.returncode, 0)
        self.assertFalse((self.folder / "StreamDoctor").exists())
        self.assertEqual((self.meter.fps(), self.meter.problem()), (None, ""))

    def test_leaves_no_trace_behind_even_if_presentmon_has_to_be_killed(self):
        meter = FpsMeter(self.stand_in, patience=0)
        meter.watch(100)
        self.wait_for(meter.fps)
        process = meter._process
        meter.close()
        self.assertNotIn(process.returncode, (None, 0))
        self.assertFalse((self.folder / "StreamDoctor").exists())

    def test_can_be_stopped_before_its_trace_has_begun(self):
        self.meter.watch(100)
        process = self.meter._process
        self.meter.close()
        self.assertEqual(process.returncode, 0)

    def test_says_why_it_was_refused_and_tries_again_later(self):
        (self.folder / "refuse").touch()
        self.meter.watch(100)
        self.wait_for(lambda: "access denied" in self.meter.problem())
        self.assertEqual(self.meter.problem(), "PresentMon: failed to start trace session: access denied.")
        refused = self.meter._process
        self.meter.watch(100)
        self.assertIs(self.meter._process, refused)
        (self.folder / "refuse").unlink()
        with mock.patch.object(presentmon, "RETRY_AFTER", 0):
            self.meter._retry_at = 0
            self.meter.watch(100)
        self.assertAlmostEqual(self.wait_for(self.meter.fps), 100)

    def test_a_missing_program_is_reported(self):
        meter = FpsMeter((str(self.folder / "gone.exe"),))
        meter.watch(100)
        self.assertIn("PresentMon can't start", meter.problem())
        self.assertIsNone(meter.fps())
        meter.watch(None)
        self.assertEqual(meter.problem(), "")

    def test_nothing_runs_without_a_game(self):
        self.meter.watch(None)
        self.meter.close()
        self.assertFalse((self.folder / "calls.txt").exists())


class TheProgram(unittest.TestCase):
    def test_is_intels_own_release(self):
        """Published at https://github.com/GameTechDev/PresentMon/releases/tag/v2.6.1 and signed by Intel."""
        self.assertEqual(
            hashlib.sha256(EXE.read_bytes()).hexdigest(),
            "809c339627136cb618b1c702a330045614d90bed42a9a4c74f0d817d8142845a",
        )
        self.assertTrue({"LICENSE.txt", "THIRD_PARTY.txt"} <= {file.name for file in EXE.parent.iterdir()})

    @unittest.skipUnless(sys.platform == "win32", "runs the real PresentMon")
    def test_accepts_every_option(self):
        """It then follows this test, which draws nothing. Without the Windows permission it says so."""
        meter = FpsMeter()
        meter.watch(os.getpid())
        time.sleep(1.5)
        problem = meter.problem()
        meter.close()
        self.assertIn(problem, ("", "PresentMon: failed to start trace session: access denied."))


if __name__ == "__main__":
    unittest.main()
