import json
import tempfile
import unittest
from pathlib import Path

from stream_doctor.core.limits import DEFAULT_LIMITS
from stream_doctor.core.settings import Settings


class SettingsFile(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "settings.json"

    def test_comes_back_as_saved(self):
        saved = Settings(
            target_height=1440,
            target_fps=60,
            window_x=-1900,
            window_y=0,
            limits=DEFAULT_LIMITS | {"gpu": (50, 60), "game_fps": (100, 90)},
            upload_speed=40,
            windowed_games=("minecraft.exe",),
            fps_permission_added=True,
        )
        saved.save(self.path)
        self.assertEqual(Settings.load(self.path), saved)
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["settings.json"])

    def test_missing_or_damaged_files_give_the_defaults(self):
        self.assertEqual(Settings.load(self.path), Settings())
        for text in ("", "{", "[1, 2]", "null", '"text"', "\x00\x00"):
            self.path.write_text(text, encoding="utf-8")
            self.assertEqual(Settings.load(self.path), Settings(), text)
        self.path.write_bytes(b"\xff\xfe\x00")
        self.assertEqual(Settings.load(self.path), Settings())

    def test_only_the_odd_values_are_dropped(self):
        self.path.write_text(
            '{"target_height": "1440", "target_fps": 60, "window_x": 1.5, "window_y": true, "from_the_future": 1}',
            encoding="utf-8",
        )
        self.assertEqual(Settings.load(self.path), Settings(target_fps=60))

    def test_odd_limits_are_dropped_one_by_one(self):
        good = {"cpu": [50, 60], "game_fps": [100, 90]}
        for item, odd in {
            "gpu": [97, 90],  # the wrong way round
            "encoder": [90, 90],
            "vram": [90],
            "upload": ["70", 90],
            "from_the_future": [1, 2],
        }.items():
            self.path.write_text(json.dumps({"limits": good | {item: odd}}), encoding="utf-8")
            wanted = DEFAULT_LIMITS | {"cpu": (50, 60), "game_fps": (100, 90)}
            self.assertEqual(Settings.load(self.path), Settings(limits=wanted), item)
        for odd in (None, [], "text", {"gpu": None}, {"game_fps": [30, 55]}, {"game_fps": [40, 40]}):
            self.path.write_text(json.dumps({"limits": odd}), encoding="utf-8")
            self.assertEqual(Settings.load(self.path), Settings(), odd)

    def test_other_odd_values(self):
        odd = {"windowed_games": "game.exe", "fps_permission_added": "yes", "upload_speed": 9.5}
        self.path.write_text(json.dumps(odd), encoding="utf-8")
        self.assertEqual(Settings.load(self.path), Settings())
        self.path.write_text(json.dumps({"windowed_games": ["a.exe", 5, None]}), encoding="utf-8")
        self.assertEqual(Settings.load(self.path).windowed_games, ("a.exe",))

    def test_changing_one_set_of_limits_leaves_the_defaults_alone(self):
        before = DEFAULT_LIMITS.copy()
        Settings().limits["gpu"] = (1, 2)
        self.assertEqual((Settings().limits, DEFAULT_LIMITS), (before, before))


if __name__ == "__main__":
    unittest.main()
