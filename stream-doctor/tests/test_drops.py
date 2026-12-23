import unittest

from stream_doctor.core.drops import ENDED_AFTER, HOLD, DropWatcher
from stream_doctor.sources.fake import discord

QHD, HD = (2560, 1440), (1280, 720)


def feed(watcher, stream, times=HOLD):
    for _ in range(times):
        result = watcher.update(stream)
    return result


class WithoutTarget(unittest.TestCase):
    def setUp(self):
        self.watcher = DropWatcher()

    def test_steady_stream_is_not_flagged(self):
        for fps in (60, 59, 60, 58, 61, 60, 57, 60):
            self.assertEqual(self.watcher.update(discord(fps=fps)), {})

    def test_resolution_drop_is_flagged_on_the_third_reading_and_clears_at_once(self):
        feed(self.watcher, discord())
        self.assertEqual(self.watcher.update(discord(size=HD)), {})
        self.assertEqual(self.watcher.update(discord(size=HD)), {})
        self.assertEqual(self.watcher.update(discord(size=HD)), {"resolution": "was 2560×1440"})
        self.assertEqual(self.watcher.update(discord()), {})

    def test_fps_drop(self):
        feed(self.watcher, discord(fps=60))
        self.assertEqual(feed(self.watcher, discord(fps=38)), {"fps": "was 60"})

    def test_ten_percent_is_the_fps_limit(self):
        feed(self.watcher, discord(fps=60))
        self.assertEqual(feed(self.watcher, discord(fps=54)), {})
        self.assertEqual(feed(self.watcher, discord(fps=53)), {"fps": "was 60"})

    def test_codec_fallback(self):
        feed(self.watcher, discord("AV1"))
        self.assertEqual(feed(self.watcher, discord("H.264")), {"codec": "was AV1"})
        self.assertEqual(feed(self.watcher, discord("AV1")), {})

    def test_better_codec_is_not_a_drop(self):
        feed(self.watcher, discord("H.264"))
        self.assertEqual(feed(self.watcher, discord("AV1")), {})

    def test_codec_the_driver_does_not_name_is_not_a_drop(self):
        feed(self.watcher, discord("AV1"))
        self.assertEqual(feed(self.watcher, discord("Unknown")), {})

    def test_everything_at_once(self):
        feed(self.watcher, discord())
        self.assertEqual(
            feed(self.watcher, discord("H.264", HD, 20)),
            {"codec": "was AV1", "resolution": "was 2560×1440", "fps": "was 60"},
        )

    def test_a_short_dip_is_ignored(self):
        feed(self.watcher, discord())
        self.assertEqual(feed(self.watcher, discord(size=HD, fps=5), times=HOLD - 1), {})
        self.assertEqual(self.watcher.update(discord()), {})

    def test_a_short_peak_does_not_raise_the_bar(self):
        feed(self.watcher, discord(fps=30))
        feed(self.watcher, discord(fps=60), times=HOLD - 1)
        self.assertEqual(feed(self.watcher, discord(fps=30), times=10), {})

    def test_quality_that_climbs_at_the_start_is_not_flagged(self):
        for size, fps in ((HD, 30), (HD, 30), (HD, 45), ((1920, 1080), 60), (QHD, 60), (QHD, 60), (QHD, 60)):
            self.assertEqual(self.watcher.update(discord(size=size, fps=fps)), {})

    def test_a_few_pixels_less_is_the_same_resolution(self):
        feed(self.watcher, discord())
        self.assertEqual(feed(self.watcher, discord(size=(2540, 1420))), {})

    def test_a_gap_while_discord_restarts_its_encoder_keeps_the_comparison(self):
        feed(self.watcher, discord())
        self.assertEqual(feed(self.watcher, None, times=ENDED_AFTER - 1), {})
        self.assertEqual(feed(self.watcher, discord(size=HD)), {"resolution": "was 2560×1440"})

    def test_short_gaps_do_not_add_up(self):
        feed(self.watcher, discord())
        for _ in range(5):
            feed(self.watcher, None, times=ENDED_AFTER // 2)
            self.watcher.update(discord())
        self.assertEqual(feed(self.watcher, discord(size=HD)), {"resolution": "was 2560×1440"})

    def test_a_new_stream_starts_fresh(self):
        feed(self.watcher, discord())
        feed(self.watcher, None, times=ENDED_AFTER)
        self.assertEqual(feed(self.watcher, discord(size=HD, fps=30), times=10), {})


class WithTarget(unittest.TestCase):
    def test_flagged_from_the_start_of_the_stream(self):
        watcher = DropWatcher(target_height=1440, target_fps=60)
        self.assertEqual(
            feed(watcher, discord(size=HD, fps=30)), {"resolution": "target 1440p", "fps": "target 60"}
        )

    def test_reaching_the_target_is_enough(self):
        watcher = DropWatcher(target_height=1080, target_fps=30)
        feed(watcher, discord())
        self.assertEqual(feed(watcher, discord(size=(1920, 1080), fps=30)), {})

    def test_an_ultrawide_picture_can_match_in_width(self):
        watcher = DropWatcher(target_height=1440)
        self.assertEqual(feed(watcher, discord(size=(2560, 1072))), {})
        self.assertEqual(feed(watcher, discord(size=(1280, 536))), {"resolution": "target 1440p"})

    def test_only_one_target_set(self):
        watcher = DropWatcher(target_fps=60)
        feed(watcher, discord())
        self.assertEqual(
            feed(watcher, discord(size=HD, fps=30)), {"resolution": "was 2560×1440", "fps": "target 60"}
        )


if __name__ == "__main__":
    unittest.main()
