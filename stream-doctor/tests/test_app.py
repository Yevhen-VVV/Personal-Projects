import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QWidget

from stream_doctor.app import main as app_main
from stream_doctor.app.main import StreamDoctor
from stream_doctor.core.sampler import Snapshot
from stream_doctor.core.settings import Settings, data_folder
from stream_doctor.sources.fake import ALL, SCENARIOS

app = QApplication.instance() or QApplication([])
app.setQuitOnLastWindowClosed(False)


class AppTest(unittest.TestCase):
    def setUp(self):
        self.file = data_folder() / "settings.json"
        self.file.unlink(missing_ok=True)

    def open(self, fake="Steady stream"):
        self.doctor = StreamDoctor(self.file, fake)
        self.addCleanup(self.doctor.window.close)
        return self.doctor

    def seconds(self, count):
        """Let that much scripted time pass, without waiting for it."""
        for _ in range(count):
            self.doctor.sampler.tick()
        self.doctor.refresh()
        app.processEvents()

    def shown(self):
        window = self.doctor.window
        return {item: label.text() for item, label in window.values.items()} | {"headline": window.headline.text()}

    def flagged(self):
        return [item for item, label in self.doctor.window.values.items() if label.property("dropped")]

    def choose(self, *names):
        """Click through the menu."""
        menu = self.doctor.menu
        for name in names:
            action = next(a for a in menu.actions() if a.text() == name)
            menu = action.menu()
        action.trigger()


class MiniWindow(AppTest):
    def test_shows_the_four_numbers(self):
        self.open().window.show()
        self.seconds(1)
        self.assertEqual(
            self.shown(),
            {
                "codec": "AV1",
                "resolution": "2560×1440",
                "fps": "60",
                "latency": "3.2 ms",
                "headline": "Stream is steady",
            },
        )
        self.assertEqual(self.flagged(), [])

    def test_flags_a_drop_in_colour_and_words_and_clears_it(self):
        window = self.open("Resolution drops").window
        window.show()
        self.seconds(12)
        self.assertEqual(self.flagged(), ["resolution"])
        self.assertEqual(window.notes["resolution"].text(), "was 2560×1440")
        self.assertEqual(window.headline.text(), "Resolution dropped")
        self.assertEqual(window.values["resolution"].palette().windowText().color().name(), "#ff9f43")
        self.assertEqual(window.values["fps"].palette().windowText().color().name(), "#e6edf3")
        self.seconds(5)
        self.assertEqual(self.flagged(), [])
        self.assertEqual(window.notes["resolution"].text(), "")

    def test_message_replaces_the_numbers_without_a_stream(self):
        window = self.open("Stream stops").window
        window.show()
        self.seconds(9)
        self.assertTrue(window.message.isVisible())
        self.assertFalse(window.values["codec"].isVisible())
        self.assertIn("isn't using the NVIDIA encoder", window.message.text())

    def test_fake_data_is_always_labelled(self):
        window = self.open().window
        window.show()
        for name in SCENARIOS:
            self.choose("Fake data", name)
            for _ in range(20):
                self.seconds(1)
                self.assertTrue(window.fake.isVisible(), name)

    def test_size_never_changes(self):
        window = self.open(ALL).window
        window.show_snapshot(Snapshot(0, error="Starts with a message, before any numbers"))
        window.show()
        app.processEvents()
        sizes = {(window.width(), window.height())}
        for _ in range(100):
            self.seconds(1)
            sizes.add((window.width(), window.height()))
        self.assertEqual(len(sizes), 1, sizes)

    def test_nothing_else_flashes_up_at_the_start(self):
        class Watch(QObject):
            shown = []

            def eventFilter(self, widget, event):
                if event.type() == QEvent.Type.Show and isinstance(widget, QWidget) and widget.isWindow():
                    self.shown.append(widget)
                return False

        watch = Watch()
        app.installEventFilter(watch)
        self.addCleanup(app.removeEventFilter, watch)
        window = self.open().window
        self.assertEqual(watch.shown, [])
        window.show()
        self.assertEqual(watch.shown, [window])

    def test_stays_on_top_and_never_takes_focus_when_shown(self):
        window = self.open().window
        self.assertTrue(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)
        self.assertTrue(window.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating))


class Menu(AppTest):
    def test_target_is_used_at_once_and_saved(self):
        self.open()
        self.seconds(3)
        self.assertEqual(self.flagged(), [])
        self.choose("Resolution picked in Discord", "2160p (4K)")
        self.seconds(3)
        self.assertEqual(self.flagged(), ["resolution"])
        self.assertEqual(self.doctor.window.notes["resolution"].text(), "target 2160p")
        self.assertEqual(Settings.load(self.file).target_height, 2160)
        self.choose("Resolution picked in Discord", "Not set")
        self.choose("Fps picked in Discord", "60 fps")
        self.assertEqual(Settings.load(self.file), Settings(target_fps=60))

    def test_saved_target_is_ticked_next_time(self):
        Settings(target_height=1440).save(self.file)
        self.open()
        submenu = next(a.menu() for a in self.doctor.menu.actions() if a.text() == "Resolution picked in Discord")
        self.assertEqual([a.text() for a in submenu.actions() if a.isChecked()], ["1440p"])

    def test_current_quality_can_become_the_new_normal(self):
        self.open("Resolution drops")
        self.seconds(12)
        self.assertEqual(self.flagged(), ["resolution"])
        self.choose("Compare with this quality from now on")
        self.seconds(3)
        self.assertEqual(self.flagged(), [])

    def test_fake_data_can_be_switched_off(self):
        self.open()
        real = mock.Mock(name="real reader")
        with mock.patch.object(app_main, "real_reader", return_value=real):
            self.choose("Fake data", "Off (real data)")
        self.assertIs(self.doctor.sampler.reader, real)

    def test_mini_window_can_be_hidden_and_brought_back_from_the_tray(self):
        window = self.open().window
        window.show()
        self.choose("Show or hide the mini window")
        self.assertFalse(window.isVisible())
        self.doctor.tray.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
        self.assertTrue(window.isVisible())


class Placement(AppTest):
    def test_starts_in_the_lower_right_corner(self):
        window = self.open().window
        window.place(None, None)
        window.show()
        screen = app.primaryScreen().availableGeometry()
        self.assertTrue(screen.contains(window.geometry()))
        self.assertLess(screen.bottomRight().x() - window.geometry().right(), 30)

    def test_place_is_saved_after_a_drag(self):
        window = self.open().window
        window.show()
        window.move(40, 50)
        window._settled.timeout.emit()
        self.assertEqual(json.loads(self.file.read_text())["window_x"], 40)

    def test_a_place_on_a_screen_that_is_gone_is_not_used(self):
        window = self.open().window
        window.place(40, 50)
        self.assertEqual(window.pos(), QPoint(40, 50))
        window.place(9000, 50)
        self.assertTrue(app.primaryScreen().availableGeometry().contains(window.pos()))


class Start(unittest.TestCase):
    """The app in a process of its own, as it really starts."""

    PROGRAM = """
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from stream_doctor.app import main

def start_then_quit(self, start=main.StreamDoctor.start):
    start(self)
    QTimer.singleShot(100, lambda: 1 / 0)
    QTimer.singleShot(1500, QApplication.quit)

main.StreamDoctor.start = start_then_quit
raise SystemExit(main.main(["--fake"]))
"""

    def test_runs_survives_an_error_logs_it_and_quits(self):
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run(
                [sys.executable, "-c", self.PROGRAM],
                env=os.environ | {"STREAM_DOCTOR_DATA": folder},
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=30,
            )
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn("ZeroDivisionError", Path(folder, "crash.log").read_text(encoding="utf-8"))

    def test_unknown_scenario_is_refused(self):
        with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
            app_main.main(["--fake", "nonsense"])


if __name__ == "__main__":
    unittest.main()
