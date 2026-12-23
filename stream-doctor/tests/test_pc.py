import ctypes
import os
import sys
import time
import unittest
from ctypes.wintypes import RECT

from stream_doctor.sources import pc
from stream_doctor.sources.processes import process_names

MONITOR = RECT(0, 0, 2560, 1440)


class Rates(unittest.TestCase):
    """(seconds, (idle, all) processor time, bytes sent per adapter), before and after"""

    def test_processor(self):
        self.assertEqual(pc.rates((0, (0, 0), {}), (1, (25, 100), {}))[0], 75)
        self.assertEqual(pc.rates((0, (50, 100), {}), (1, (150, 200), {}))[0], 0)
        self.assertIsNone(pc.rates((0, (50, 100), {}), (1, (50, 100), {}))[0])

    def test_upload_in_megabits_per_second(self):
        before, after = (0, (0, 0), {1: 1000, 2: 0}), (2, (0, 1), {1: 1_001_000, 2: 250_000})
        self.assertEqual(pc.rates(before, after)[1], 5)

    def test_adapter_that_was_reset_plugged_in_or_pulled_out(self):
        before, after = (0, (0, 0), {1: 5_000_000, 3: 7}), (1, (0, 1), {1: 0, 2: 9_000_000})
        self.assertEqual(pc.rates(before, after)[1], 0)


class FullScreen(unittest.TestCase):
    def test_covers_the_monitor(self):
        for place in ((0, 0, 2560, 1440), (-1, -1, 2561, 1441), (1, 1, 2559, 1439), (-2560, 0, 2560, 1440)):
            self.assertTrue(pc.covers(RECT(*place), MONITOR), place)

    def test_does_not_cover_it(self):
        for place in ((0, 0, 2560, 1400), (0, 0, 2500, 1440), (10, 0, 2570, 1440), (0, 30, 2560, 1470), (0, 0, 0, 0)):
            self.assertFalse(pc.covers(RECT(*place), MONITOR), place)


class Layout(unittest.TestCase):
    def test_adapter_row_matches_windows_header_files(self):
        # Printed by a C program that includes netioapi.h, 64-bit.
        self.assertEqual(ctypes.sizeof(pc.AdapterRow), 1352)
        self.assertEqual((pc.AdapterRow.luid.offset, pc.AdapterRow.flags.offset, pc.AdapterRow.sent.offset), (0, 1152, 1280))


@unittest.skipUnless(sys.platform == "win32", "asks Windows")
class Windows(unittest.TestCase):
    def test_first_reading_has_nothing_to_compare_with(self):
        reader = pc.PcReader()
        self.assertEqual(reader.read(), (None, None))
        time.sleep(0.3)
        cpu, upload = reader.read()
        self.assertTrue(0 <= cpu <= 100, cpu)
        self.assertGreaterEqual(upload, 0)

    def test_processor_time_grows(self):
        idle, everything = pc.cpu_times()
        self.assertTrue(0 < idle <= everything)

    def test_window_in_front(self):
        window = pc.window_in_front(process_names())
        self.assertTrue(window is None or window.pid > 0)

    def test_own_process_is_listed(self):
        self.assertIn("python", process_names()[os.getpid()].lower())


if __name__ == "__main__":
    unittest.main()
