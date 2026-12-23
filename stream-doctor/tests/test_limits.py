import unittest
from dataclasses import replace

from stream_doctor.core.limits import DEFAULT_LIMITS, Level, held_levels, level
from stream_doctor.core.reading import Health
from stream_doctor.sources.fake import CALM


def levels(*readings, limits=DEFAULT_LIMITS):
    return held_levels(readings, limits)


class OneReading(unittest.TestCase):
    def test_each_side_of_every_limit(self):
        for item, (yellow, red) in DEFAULT_LIMITS.items():
            step = 1 if red > yellow else -1  # towards worse
            first_bad = 0 if step == 1 else -1  # "from 90" includes 90, "below 55" doesn't include 55
            self.assertEqual(level(yellow + first_bad - step, yellow, red), Level.GREEN, item)
            self.assertEqual(level(yellow + first_bad, yellow, red), Level.YELLOW, item)
            self.assertEqual(level(red + first_bad - step, yellow, red), Level.YELLOW, item)
            self.assertEqual(level(red + first_bad, yellow, red), Level.RED, item)

    def test_judges_the_rounded_number_on_screen(self):
        self.assertEqual(level(59.6, 60, 30), Level.GREEN)
        self.assertEqual(level(59.4, 60, 30), Level.YELLOW)
        self.assertEqual(level(89.6, 90, 97), Level.YELLOW)

    def test_no_number_has_no_level(self):
        self.assertEqual(level(None, 90, 97), Level.NO_DATA)


class SeveralReadings(unittest.TestCase):
    def test_everything_calm_is_green(self):
        self.assertEqual(set(levels(CALM, CALM, CALM).values()), {Level.GREEN})

    def test_a_colour_has_to_last_three_readings(self):
        hot, warm = replace(CALM, gpu=99), replace(CALM, gpu=93)
        self.assertEqual(levels(hot)["gpu"], Level.GREEN)
        self.assertEqual(levels(hot, hot)["gpu"], Level.GREEN)
        self.assertEqual(levels(hot, hot, hot)["gpu"], Level.RED)
        self.assertEqual(levels(hot, warm, hot)["gpu"], Level.YELLOW)
        self.assertEqual(levels(CALM, hot, hot)["gpu"], Level.GREEN)
        self.assertEqual(levels(hot, hot, CALM)["gpu"], Level.GREEN)

    def test_a_gap_in_the_numbers(self):
        nothing, hot = replace(CALM, gpu=None), replace(CALM, gpu=99)
        self.assertEqual(levels(hot, hot, nothing)["gpu"], Level.NO_DATA)
        self.assertEqual(levels(nothing, hot, hot)["gpu"], Level.GREEN)

    def test_memory_and_upload_are_shares_of_what_there_is(self):
        full = replace(CALM, vram=15.3, vram_total=16.0, upload=19, upload_speed=20)
        self.assertEqual((levels(*[full] * 3)["vram"], levels(*[full] * 3)["upload"]), (Level.RED, Level.RED))
        roomy = replace(full, vram_total=24.0, upload_speed=100)
        self.assertEqual((levels(*[roomy] * 3)["vram"], levels(*[roomy] * 3)["upload"]), (Level.GREEN, Level.GREEN))

    def test_upload_is_not_judged_before_you_enter_your_speed(self):
        unknown = replace(CALM, upload=500, upload_speed=None)
        self.assertEqual(levels(*[unknown] * 3)["upload"], Level.NO_DATA)

    def test_your_own_limits_count(self):
        mine = DEFAULT_LIMITS | {"gpu": (50, 60)}
        self.assertEqual(levels(*[replace(CALM, gpu=60)] * 3, limits=mine)["gpu"], Level.RED)

    def test_no_data_at_all(self):
        self.assertEqual(set(levels(*[Health()] * 3).values()), {Level.NO_DATA})


if __name__ == "__main__":
    unittest.main()
