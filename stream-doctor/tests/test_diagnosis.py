import unittest
from dataclasses import replace

from stream_doctor.core.diagnosis import FINE, LOOK_BACK, MEMORY
from stream_doctor.core.drops import DropWatcher
from stream_doctor.core.limits import DEFAULT_LIMITS
from stream_doctor.core.sampler import Sampler
from stream_doctor.sources.fake import CALM, GOOD, OVERLAY, SMALL, discord, scene

SLOW = discord(fps=38)
CONNECTION = "so the connection to Discord is the likely cause."


class Script:
    """Plays readings one after another and stays at the last one."""

    def __init__(self, *readings):
        self.readings = list(readings)

    def read(self):
        return self.readings.pop(0) if len(self.readings) > 1 else self.readings[0]

    def close(self):
        pass


def diagnosis(*readings, watcher=None):
    """The sentence after those readings, which follow a good start."""
    script = [scene(GOOD)] * 5 + list(readings)
    sampler = Sampler(Script(*script), watcher or DropWatcher())
    for _ in script:
        sampler.tick()
    return sampler.current().diagnosis


class OneCause(unittest.TestCase):
    def check(self, sentence, *sessions, **health):
        self.assertEqual(diagnosis(*[scene(*sessions, **health)] * 5), sentence)

    def test_graphics_card(self):
        self.check("The graphics card is at 99%, so cap the game's fps or lower its settings.", SLOW, gpu=99)

    def test_encoder(self):
        self.check("The video encoder is at 97%, so pick a lower resolution or fps in Discord.", SLOW, encoder=97)

    def test_encoder_shared_with_a_recorder(self):
        self.check(
            "The video encoder is at 97% and also works for NVIDIA Overlay, so stop that recording first.",
            SLOW,
            OVERLAY,
            encoder=97,
        )

    def test_encoder_that_is_too_slow_although_the_driver_calls_it_idle(self):
        self.check(
            "Encoding takes 25 ms per frame, too long for 60 fps, so pick a lower resolution or fps in Discord.",
            discord(fps=38, latency_ms=25.4),
            encoder=0,
        )
        self.assertIn(CONNECTION, diagnosis(*[scene(discord(fps=38, latency_ms=16.6))] * 5))

    def test_processor(self):
        self.check("The processor is at 97%, so close programs you don't need.", SLOW, cpu=97)

    def test_graphics_memory(self):
        self.check("Graphics memory is at 11.7 of 12.0 GB, so lower the game's texture quality.", SLOW, vram=11.7)

    def test_upload(self):
        for sessions in ((SMALL,), (SLOW,)):
            self.check(
                "Your upload is at 9.4 of 10 Mbit/s, so pause other uploads or pick a lower quality in Discord.",
                *sessions,
                upload=9.4,
            )

    def test_codec(self):
        self.check(
            "Discord switched from AV1 to H.264, most likely because someone watching can't play AV1.",
            discord("H.264"),
        )

    def test_connection(self):
        self.check(f"Discord lowered the resolution though nothing on this PC is at its limit, {CONNECTION}", SMALL)
        self.check(f"Discord lowered the fps though nothing on this PC is at its limit, {CONNECTION}", SLOW)
        self.check(
            f"Discord lowered the resolution and fps though nothing on this PC is at its limit, {CONNECTION}",
            discord(size=(1280, 720), fps=38),
        )

    def test_connection_may_be_the_upload_when_its_speed_is_unknown(self):
        sentence = diagnosis(*[scene(SMALL, upload_speed=None)] * 5)
        self.assertIn("so your internet connection is the likely cause.", sentence)

    def test_nothing_wrong(self):
        self.check(FINE, GOOD)

    def test_no_stream(self):
        self.check("", gpu=99)


class TheGameItself(unittest.TestCase):
    SENTENCE = "The game itself runs at only 40 fps, so the stream can't show more."

    def test_the_stream_shows_all_the_frames_there_are(self):
        self.assertEqual(diagnosis(*[scene(discord(fps=39), game_fps=40)] * 5), self.SENTENCE)

    def test_better_advice_when_the_graphics_card_is_why(self):
        self.assertEqual(
            diagnosis(*[scene(discord(fps=39), game_fps=40, gpu=99)] * 5),
            "The game itself runs at only 40 fps, so lower its graphics settings.",
        )

    def test_not_to_blame_when_the_stream_loses_frames_on_top(self):
        self.assertNotEqual(diagnosis(*[scene(discord(fps=30), game_fps=40)] * 5), self.SENTENCE)

    def test_not_to_blame_when_it_draws_enough(self):
        self.assertIn(CONNECTION, diagnosis(*[scene(discord(fps=50), game_fps=60)] * 5))

    def test_judged_by_your_target(self):
        slow = [scene(discord(fps=60), game_fps=60)] * 5
        self.assertEqual(diagnosis(*slow, watcher=DropWatcher(target_fps=120)), self.SENTENCE.replace("40", "60"))

    def test_does_not_explain_a_lower_resolution(self):
        self.assertIn(CONNECTION, diagnosis(*[scene(discord(size=(1280, 720), fps=39), game_fps=40)] * 5))


class SeveralCauses(unittest.TestCase):
    def test_upload_comes_first_for_the_resolution_and_last_for_the_fps(self):
        busy = {"upload": 9.4, "gpu": 99, "encoder": 80}
        self.assertTrue(diagnosis(*[scene(SMALL, **busy)] * 5).startswith("Your upload"))
        self.assertTrue(diagnosis(*[scene(SLOW, **busy)] * 5).startswith("The graphics card"))
        both = discord(size=(1280, 720), fps=38)
        self.assertTrue(diagnosis(*[scene(both, **busy)] * 5).startswith("Your upload"))
        self.assertTrue(diagnosis(*[scene(both, **busy | {"encoder": 97})] * 5).startswith("Your upload"))

    def test_order_for_the_fps(self):
        busy = {"encoder": 97, "gpu": 99, "cpu": 98, "vram": 11.9, "upload": 9.9}
        for start in ("The video encoder", "The graphics card", "The processor", "Graphics memory", "Your upload"):
            self.assertTrue(diagnosis(*[scene(SLOW, **busy)] * 5).startswith(start), start)
            busy.pop(next(iter(busy)))

    def test_a_red_item_does_not_explain_a_codec(self):
        self.assertIn("someone watching", diagnosis(*[scene(discord("H.264"), gpu=99)] * 5))

    def test_a_red_item_explains_the_rest_of_a_codec_fallback(self):
        worse = discord("H.264", size=(1280, 720))
        self.assertIn("graphics card", diagnosis(*[scene(worse, gpu=99)] * 5))
        self.assertIn("someone watching", diagnosis(*[scene(worse)] * 5))

    def test_yellow_is_not_blamed(self):
        self.assertIn(CONNECTION, diagnosis(*[scene(SLOW, gpu=93, cpu=88, encoder=80)] * 5))


class Warning(unittest.TestCase):
    def test_red_items_are_named_before_anything_drops(self):
        self.assertEqual(
            diagnosis(*[scene(GOOD, gpu=99)] * 5),
            "Still fine, but the graphics card is at 99%, so cap the game's fps or lower its settings.",
        )
        self.assertEqual(
            diagnosis(*[scene(GOOD, upload=9.4)] * 5),
            "Still fine, but your upload is at 9.4 of 10 Mbit/s, so pause other uploads or pick a lower quality in Discord.",
        )

    def test_a_slow_game_is_named_first(self):
        self.assertIn("runs at only 20 fps", diagnosis(*[scene(GOOD, gpu=99, game_fps=20)] * 5))


class Memory(unittest.TestCase):
    """The cause is often over before Discord recovers."""

    def test_a_cause_that_is_over_is_told_in_the_past_with_its_own_numbers(self):
        sentence = diagnosis(*[scene(SLOW, gpu=99)] * 5, *[scene(SLOW, gpu=60)] * 10)
        self.assertEqual(sentence, "The graphics card was at 99%, so cap the game's fps or lower its settings.")

    def test_it_is_forgotten_after_a_while(self):
        cause, after = [scene(SLOW, gpu=99)] * 5, scene(SLOW, gpu=60)
        self.assertIn("was at 99%", diagnosis(*cause, *[after] * MEMORY))
        self.assertIn(CONNECTION, diagnosis(*cause, *[after] * (MEMORY + 1)))

    def test_shortly_before_the_drop_counts_long_before_does_not(self):
        cause, good, slow = [scene(GOOD, gpu=99)] * 5, scene(GOOD), [scene(SLOW)] * 3
        # The drop is noticed in its third reading.
        self.assertIn("was at 99%", diagnosis(*cause, *[good] * (LOOK_BACK - 3), *slow))
        self.assertIn(CONNECTION, diagnosis(*cause, *[good] * (LOOK_BACK - 2), *slow))

    def test_one_busy_second_is_not_a_cause(self):
        self.assertIn(CONNECTION, diagnosis(scene(SLOW, cpu=100), scene(SLOW, cpu=100), *[scene(SLOW)] * 3))


class LimitsMatter(unittest.TestCase):
    def test_your_own_red_limit_decides_what_is_blamed(self):
        script = [scene(GOOD)] * 5 + [scene(SLOW, gpu=93)] * 5
        sampler = Sampler(Script(*script), DropWatcher(), DEFAULT_LIMITS | {"gpu": (80, 92)})
        for _ in script:
            sampler.tick()
        self.assertIn("The graphics card is at 93%", sampler.current().diagnosis)


class Numbers(unittest.TestCase):
    def test_missing_numbers_are_no_problem(self):
        nothing = dict.fromkeys(("gpu", "encoder", "vram", "vram_total", "cpu", "game_fps", "upload", "upload_speed"))
        self.assertIn("your internet connection", diagnosis(*[scene(SLOW, **nothing)] * 5))
        self.assertEqual(replace(CALM, **nothing).gpu, None)


if __name__ == "__main__":
    unittest.main()
