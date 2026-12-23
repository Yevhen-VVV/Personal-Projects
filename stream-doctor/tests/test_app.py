import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QWidget

from stream_doctor.app import main as app_main
from stream_doctor.app.main import StreamDoctor
from stream_doctor.core.drops import DropWatcher
from stream_doctor.core.sampler import Sampler, Snapshot
from stream_doctor.core.settings import Settings, data_folder
from stream_doctor.sources.fake import ALL, GOOD, OVERLAY, SCENARIOS, discord, scene

app = QApplication.instance() or QApplication([])
app.setQuitOnLastWindowClosed(False)
if sys.platform == "win32":  # the real app gets this font from Windows, but without a screen Qt finds none
    for file in ("segoeui.ttf", "seguisb.ttf"):
        QFontDatabase.addApplicationFont(f"{os.environ['WINDIR']}\\Fonts\\{file}")
    app.setFont(QFont("Segoe UI", 9))


def colour(label):
    return label.palette().windowText().color().name()


def longest_sentences():
    """Every diagnosis there is, with wide numbers."""
    wide = {"gpu": 100, "encoder": 100, "vram": 24.0, "vram_total": 24.0, "cpu": 100, "upload": 1000.0, "upload_speed": 1000}
    slow, small = discord(fps=20, latency_ms=100), discord("Unknown", (1280, 720), 20)
    reds = [{"vram": wide["vram"], "vram_total": wide["vram_total"]}, {"upload": wide["upload"], "upload_speed": 1000}]
    reds += [{item: wide[item]} for item in ("gpu", "encoder", "cpu")] + [{"game_fps": 20}, {"game_fps": 20, "gpu": 100}]
    now = [scene(GOOD, **red) for red in reds] + [scene(GOOD, OVERLAY, encoder=100)]
    now += [scene(slow, **red) for red in reds] + [scene(slow, OVERLAY, encoder=100), scene(slow), scene(small)]
    now += [scene(small, upload_speed=None), scene(discord("H.264"))]
    sentences = set()
    for reading in now:
        for end in ([], [scene(*reading.sessions)] * 3):  # also once the cause is over: "was"
            readings = [scene(GOOD)] * 5 + [reading] * 5 + end
            sampler = Sampler(mock.Mock(read=mock.Mock(side_effect=readings)), DropWatcher())
            for _ in readings:
                sampler.tick()
            sentences.add(sampler.current().diagnosis)
    return sentences


class AppTest(unittest.TestCase):
    def setUp(self):
        self.file = data_folder() / "settings.json"
        self.file.unlink(missing_ok=True)

    def open(self, fake="Steady stream"):
        self.doctor = StreamDoctor(self.file, fake)
        for window in (self.doctor.window, self.doctor.panel, self.doctor.limits):
            self.addCleanup(window.close)
        return self.doctor

    def seconds(self, count):
        """Let that much scripted time pass, without waiting for it."""
        for _ in range(count):
            self.doctor.sampler.tick()
        self.doctor.refresh()
        app.processEvents()

    def flagged(self):
        return [item for item, label in self.doctor.window.view.values.items() if label.property("dropped")]

    def choose(self, *names):
        """Click through the menu."""
        menu = self.doctor.menu
        for name in names:
            action = next(a for a in menu.actions() if a.text() == name)
            menu = action.menu()
        action.trigger()


class MiniWindow(AppTest):
    def test_shows_the_four_numbers(self):
        view = self.open().window.view
        self.seconds(1)
        self.assertEqual([label.text() for label in view.values.values()], ["AV1", "2560×1440", "60", "3.2 ms"])
        self.assertEqual(view.headline.text(), "Stream is steady")
        self.assertEqual(view.diagnosis.text(), "Nothing is holding the stream back.")
        self.assertEqual(self.flagged(), [])

    def test_flags_a_drop_in_colour_and_words_and_clears_it(self):
        window = self.open("Upload is full").window
        window.show()
        view = window.view
        self.seconds(12)
        self.assertEqual(self.flagged(), ["resolution"])
        self.assertEqual(view.notes["resolution"].text(), "was 2560×1440")
        self.assertEqual(view.headline.text(), "Resolution dropped")
        self.assertEqual(colour(view.values["resolution"]), "#ff9f43")
        self.assertEqual(colour(view.values["fps"]), "#e6edf3")
        self.seconds(5)
        self.assertEqual(self.flagged(), [])
        self.assertEqual(view.notes["resolution"].text(), "")

    def test_every_diagnosis_fits_its_two_lines(self):
        """With the widest numbers, in the font the app really has: Segoe UI on Windows."""
        window = self.open().window
        window.show()
        diagnosis = window.view.diagnosis
        for sentence in longest_sentences():
            diagnosis.setText(sentence)
            self.assertLessEqual(diagnosis.heightForWidth(diagnosis.width()), diagnosis.height(), sentence)

    def test_message_replaces_the_numbers_without_a_stream(self):
        window = self.open("Stream stops").window
        window.show()
        self.seconds(9)
        self.assertTrue(window.view.message.isVisible())
        self.assertFalse(window.view.values["codec"].isVisible())
        self.assertIn("isn't using the NVIDIA encoder", window.view.message.text())

    def test_fake_data_is_always_labelled(self):
        doctor = self.open()
        for name in SCENARIOS:
            self.choose("Fake data", name)
            for _ in range(20):
                self.seconds(1)
                for window in (doctor.window, doctor.panel):
                    self.assertFalse(window.view.fake.isHidden(), name)

    def test_sizes_never_change(self):
        doctor = self.open(ALL)
        windows = doctor.window, doctor.panel
        for window in windows:
            window.show_snapshot(Snapshot(0, error="Starts with a message, before any numbers"))
            window.show()
        app.processEvents()
        sizes = {tuple(window.size().toTuple() for window in windows)}
        for _ in range(sum(seconds for seconds, _ in SCENARIOS[ALL])):
            self.seconds(1)
            sizes.add(tuple(window.size().toTuple() for window in windows))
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
        self.assertEqual(self.doctor.window.view.notes["resolution"].text(), "target 2160p")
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
        self.open("Upload is full")
        self.seconds(12)
        self.assertEqual(self.flagged(), ["resolution"])
        self.choose("Compare with this quality from now on")
        self.seconds(3)
        self.assertEqual(self.flagged(), [])

    def test_fake_data_can_be_switched_off(self):
        self.open()
        real = mock.Mock(name="real reader")
        with mock.patch.object(app_main, "real_reader", return_value=real) as wanted:
            self.choose("Fake data", "Off (real data)")
        self.assertIs(self.doctor.sampler.reader, real)
        wanted.assert_called_once_with(self.doctor.settings)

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
