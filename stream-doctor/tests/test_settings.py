import tempfile
import unittest
from pathlib import Path

from stream_doctor.core.settings import Settings


class SettingsFile(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "settings.json"

    def test_comes_back_as_saved(self):
        saved = Settings(target_height=1440, target_fps=60, window_x=-1900, window_y=0)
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


if __name__ == "__main__":
    unittest.main()
