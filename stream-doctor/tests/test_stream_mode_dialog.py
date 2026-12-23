import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox

from stream_doctor.app import main as app_main
from stream_doctor.app import stream_mode_dialog
from stream_doctor.app.health_panel import NAME, NOTE, WORD
from stream_doctor.app.stream_mode_dialog import EXE, NOT_TICKED, TICKED
from stream_doctor.core.settings import DEFAULT_PROGRAMS, Settings
from stream_doctor.core.stream_mode import BUSY, HIGH_PERFORMANCE, OFF, ON, Program, Status
from stream_doctor.sources.fake import BALANCED, FakePc
from tests.test_app import AppTest, app, colour


class StreamModeTest(AppTest):
    """Everything here happens on a made-up PC."""

    def setUp(self):
        super().setUp()
        self.undo_file = self.file.with_name("undo.json")
        self.undo_file.unlink(missing_ok=True)
        self.pc = FakePc()  # stands in for the real one
        patch = mock.patch.multiple(app_main, windows_settings=self.pc, programs=self.pc, real_reader=mock.Mock())
        patch.start()
        self.addCleanup(patch.stop)

    def open(self, fake=None):
        doctor = super().open(fake)
        self.dialog, self.panel = doctor.ask_stream_mode, doctor.panel
        self.addCleanup(self.dialog.close)
        doctor.tray.showMessage = mock.Mock()
        doctor.refresh()
        return doctor

    def settle(self):
        """Wait until it has finished switching."""
        while self.doctor.stream_mode.status.state == BUSY:
            time.sleep(0.005)
        self.doctor.refresh()

    def press(self, name):
        buttons = self.dialog.findChild(QDialogButtonBox).buttons()
        next(button for button in buttons if button.text().replace("&", "") == name).click()
        self.settle()

    def turn_on(self):
        self.panel.switch.click()
        self.press("Turn on")

    def rows(self):
        rows = {row.text(): row.checkState() == TICKED for row in self.dialog._rows()}
        self.assertEqual(len(rows), self.dialog.programs.count())
        return rows

    def last_message(self):
        return self.doctor.tray.showMessage.call_args.args[:2]


class AsksFirst(StreamModeTest):
    def test_shows_what_would_change_and_changes_nothing_yet(self):
        self.open()
        before = vars(self.pc).copy()
        self.panel.switch.click()
        self.assertTrue(self.dialog.isVisible())
        self.assertFalse(self.dialog.pretend.isVisible())
        self.assertEqual(self.dialog.high_performance.text(), "High performance power plan (now Balanced)")
        self.assertEqual(self.dialog.game_mode.text(), "Game Mode (now off)")
        self.assertEqual(self.rows(), {"OneDrive (running)": True, "Steam (running)": True})
        self.assertEqual(vars(self.pc), before)
        self.assertEqual(self.doctor.stream_mode.status, Status(OFF))
        self.assertFalse(self.undo_file.exists())

    def test_cancel_changes_nothing(self):
        self.open()
        before = vars(self.pc).copy()
        self.panel.switch.click()
        self.dialog.game_mode.setChecked(False)
        self.dialog.programs.item(0).setCheckState(NOT_TICKED)
        self.press("Cancel")
        self.assertFalse(self.dialog.isVisible())
        self.assertEqual((vars(self.pc), self.file.exists(), self.undo_file.exists()), (before, False, False))
        self.panel.switch.click()
        self.assertTrue(self.dialog.game_mode.isChecked())
        self.assertEqual(self.rows(), {"OneDrive (running)": True, "Steam (running)": True})

    def test_shows_what_was_ticked_last_time(self):
        close = {"OneDrive.exe": False, "steam.exe": True}
        Settings(high_performance=False, game_mode=False, close_programs=close).save(self.file)
        self.open()
        self.panel.switch.click()
        self.assertFalse(self.dialog.high_performance.isChecked() or self.dialog.game_mode.isChecked())
        self.assertEqual(self.rows(), {"OneDrive (running)": False, "Steam (running)": True})

    def test_enter_means_turn_on(self):
        self.open()
        for part in (self.dialog.turn_on, self.dialog.game_mode, self.dialog.programs, self.dialog.add):
            self.panel.switch.click()
            part.setFocus()
            QTest.keyClick(part, Qt.Key.Key_Return)
            self.settle()
            self.assertEqual(self.doctor.stream_mode.status.state, ON)
            self.panel.switch.click()
            self.settle()

    def test_says_what_is_on_already_or_not_possible(self):
        self.open()
        for plan, mode, plans, notes, possible in (
            (HIGH_PERFORMANCE, 1, {HIGH_PERFORMANCE: "Höchstleistung"}, ("on already", "on already"), True),
            (BALANCED, None, {BALANCED: "Ausbalanciert"}, ("this PC doesn't have it", "left at Windows' default"), False),
            ("custom", 0, {HIGH_PERFORMANCE: ""}, ("now another one", "now off"), True),
        ):
            self.pc.plan, self.pc.mode, self.pc.power_plans = plan, mode, lambda plans=plans: plans
            self.panel.switch.click()
            for tick, note in zip((self.dialog.high_performance, self.dialog.game_mode), notes):
                self.assertTrue(tick.text().endswith(f"({note})"), tick.text())
            state = self.dialog.high_performance.isEnabled(), self.dialog.high_performance.isChecked()
            self.assertEqual(state, (possible, possible))
            self.press("Cancel")

    def test_says_why_a_program_stays_open(self):
        Settings(close_programs={"Discord.exe": True, "steam.exe": True, "gone.exe": True}).save(self.file)
        self.open()
        find = self.pc.find
        self.pc.find = lambda name: find(name) and Program(name, name, stays_open="busy")
        self.panel.switch.click()
        never = "Discord (stays open: Stream Doctor never touches Discord)"
        self.assertEqual(list(self.rows()), [never, "Steam (stays open: busy)", "Gone (not running)"])

    def test_a_second_click_keeps_what_was_just_ticked(self):
        self.open()
        self.panel.switch.click()
        self.dialog.game_mode.setChecked(False)
        self.choose("Stream mode…")
        self.assertTrue(self.dialog.isVisible())
        self.assertFalse(self.dialog.game_mode.isChecked())


class Switching(StreamModeTest):
    def test_turns_on_what_is_ticked_remembers_it_and_one_click_turns_it_off(self):
        self.open()
        before = vars(self.pc) | {"running": self.pc.running.copy()}
        self.panel.switch.click()
        self.dialog.game_mode.setChecked(False)
        self.dialog.programs.item(0).setCheckState(NOT_TICKED)
        self.press("Turn on")
        self.assertFalse(self.dialog.isVisible())
        after = {"plan": HIGH_PERFORMANCE, "mode": 0, "running": ["OneDrive.exe", "Spotify.exe"]}
        self.assertEqual(vars(self.pc), after)
        saved = Settings(game_mode=False, close_programs={"OneDrive.exe": False, "steam.exe": True})
        self.assertEqual(Settings.load(self.file), saved)
        for switch in (self.panel.switch, self.doctor.switch):
            self.assertEqual(switch.text(), "Turn off stream mode")
        self.panel.switch.click()
        self.settle()
        self.assertEqual(vars(self.pc), before)
        self.assertFalse(self.dialog.isVisible())
        for switch in (self.panel.switch, self.doctor.switch):
            self.assertEqual(switch.text(), "Stream mode…")

    def test_works_from_the_menu_too(self):
        self.open()
        self.choose("Stream mode…")
        self.press("Turn on")
        self.assertEqual(self.pc.plan, HIGH_PERFORMANCE)
        self.choose("Turn off stream mode")
        self.settle()
        self.assertEqual(self.pc.plan, BALANCED)

    def test_tells_when_it_is_done(self):
        self.open()
        self.turn_on()
        changes = "High performance, Game Mode, OneDrive closed, Steam closed"
        self.assertEqual(self.last_message(), ("Stream mode is on", changes))
        self.panel.switch.click()
        self.settle()
        self.assertEqual(self.last_message(), ("Stream mode is off", "Everything is back as it was."))
        self.assertEqual(self.doctor.tray.showMessage.call_count, 2)
        self.turn_on()
        self.pc.start = mock.Mock(side_effect=PermissionError("not allowed"))
        self.panel.switch.click()
        self.settle()
        undone = "Couldn't undo “Steam closed”: not allowed\nCouldn't undo “OneDrive closed”: not allowed"
        self.assertEqual(self.last_message(), ("Stream mode is off", undone))

    def test_tells_what_did_not_work(self):
        self.open()
        find = self.pc.find
        self.pc.find = lambda name: find(name) and Program(name, name, stays_open="busy")
        self.panel.switch.click()
        self.dialog.game_mode.setChecked(False)
        self.press("Turn on")
        self.assertEqual(self.last_message()[1], "High performance\nOneDrive: busy\nSteam: busy")
        self.panel.switch.click()
        self.settle()
        self.panel.switch.click()
        self.dialog.high_performance.setChecked(False)
        self.press("Turn on")
        self.assertEqual(self.last_message()[1], "OneDrive: busy\nSteam: busy")

    def test_says_so_when_there_was_nothing_to_change(self):
        self.pc.plan, self.pc.mode, self.pc.running = HIGH_PERFORMANCE, 1, []
        self.open()
        self.turn_on()
        self.assertEqual(self.last_message(), ("Stream mode is on", "Nothing had to be changed."))

    def test_the_panel_shows_every_state_without_changing_its_size(self):
        self.open()
        self.panel.show()
        long = "Steam: " + "one of its games is running, " * 9
        for status, word, note, wanted, enabled in (
            (Status(OFF), "off", "", "#8b949e", True),
            (Status(BUSY, ("closing Steam…",)), "wait", "closing Steam…", "#8b949e", False),
            (Status(ON, ("High performance", "Game Mode")), "on", "High performance, Game Mode", "#3fb950", True),
            (Status(ON, ("Game Mode",), (long,)), "on", f"{long}; Game Mode", "#e3b341", True),
            (Status(OFF, (), (long,)), "off", long, "#e3b341", True),
        ):
            labels = self.panel.stream_mode
            before = self.panel.size(), [label.geometry() for label in labels]
            self.doctor.stream_mode.status = status
            self.doctor.refresh()
            app.processEvents()
            self.assertEqual((labels[WORD].text(), labels[NOTE].toolTip(), colour(labels[WORD])), (word, note, wanted))
            self.assertTrue(note.startswith(labels[NOTE].text().removesuffix("…")))
            self.assertEqual([switch.isEnabled() for switch in (self.panel.switch, self.doctor.switch)], [enabled] * 2)
            self.assertEqual((self.panel.size(), [label.geometry() for label in labels]), before)

    def test_every_row_of_the_panel_has_a_line_of_its_own(self):
        self.open()
        self.panel.show()
        app.processEvents()
        lines = [labels[NAME].y() for labels in (*self.panel.cells.values(), self.panel.stream_mode)]
        self.assertEqual(lines, sorted(set(lines)))
        self.assertGreater(lines[1], lines[0] + 10)


class ProgramList(StreamModeTest):
    def menu(self):
        """What Add offers."""
        menu = self.dialog.add.menu()
        menu.aboutToShow.emit()
        return {action.text(): action for action in menu.actions() if action.text()}

    def test_add_offers_programs_with_windows_that_are_not_listed_yet(self):
        self.open()
        self.panel.switch.click()
        menu = self.menu()
        self.assertEqual(list(menu), ["Spotify", "Another program…"])
        menu["Spotify"].trigger()
        self.assertEqual(list(self.rows())[-1], "Spotify (running)")
        self.assertEqual(list(self.menu()), ["Another program…"])
        self.press("Turn on")
        self.assertEqual(self.pc.running, [])
        self.assertEqual(Settings.load(self.file).close_programs, DEFAULT_PROGRAMS | {"Spotify.exe": True})

    def test_add_by_name(self):
        self.open()
        self.panel.switch.click()
        self.dialog.programs.item(1).setCheckState(NOT_TICKED)
        for typed in ((" vlc ", True), ("", True), ("chrome", False), ("STEAM", True)):
            with mock.patch.object(stream_mode_dialog.QInputDialog, "getText", return_value=typed):
                self.menu()["Another program…"].trigger()
        self.assertEqual([row.data(EXE) for row in self.dialog._rows()], ["OneDrive.exe", "steam.exe", "vlc.exe"])
        self.assertTrue(all(self.rows().values()))  # typing a name that is listed already ticks it

    def test_discord_and_this_app_are_refused(self):
        self.open()
        self.panel.switch.click()
        rows = self.rows()
        for name, why in (("Discord", "never touches Discord"), ("StreamDoctor", "Stream Doctor itself")):
            with (
                mock.patch.object(sys, "executable", str(Path("StreamDoctor.exe").resolve())),
                mock.patch.object(stream_mode_dialog.QInputDialog, "getText", return_value=(name, True)),
                mock.patch.object(stream_mode_dialog.QMessageBox, "information") as told,
            ):
                self.menu()["Another program…"].trigger()
            self.assertIn(why, told.call_args.args[2])
        self.assertEqual(self.rows(), rows)

    def test_remove(self):
        self.open()
        self.panel.switch.click()
        self.assertFalse(self.dialog.remove.isEnabled())
        for left in (["Steam (running)"], []):
            self.dialog.programs.setCurrentRow(0)
            self.dialog.remove.click()
            self.assertEqual(list(self.rows()), left)
        self.assertFalse(self.dialog.remove.isEnabled())
        self.press("Turn on")
        self.assertEqual(Settings.load(self.file).close_programs, {})


class FakeData(StreamModeTest):
    def test_changes_a_made_up_pc_and_says_so(self):
        self.open("Steady stream")
        before = vars(self.pc).copy()
        self.panel.switch.click()
        self.assertTrue(self.dialog.pretend.isVisible())
        self.press("Turn on")
        self.assertEqual(self.doctor.stream_mode.status.state, ON)
        self.assertEqual(self.last_message()[0], "Stream mode is on (fake data)")
        self.assertEqual(vars(self.pc), before)
        self.assertFalse(self.undo_file.exists())

    def test_going_back_to_real_data_ends_it(self):
        self.open("Steady stream")
        self.turn_on()
        self.choose("Fake data", "Upload is full")
        self.assertEqual(self.doctor.stream_mode.status.state, ON)
        self.choose("Fake data", "Off (real data)")
        self.assertEqual(self.doctor.stream_mode.status, Status(OFF))
        self.doctor.refresh()
        self.assertEqual(self.doctor.tray.showMessage.call_count, 1)  # when it was turned on
        self.panel.switch.click()
        self.assertFalse(self.dialog.pretend.isVisible())

    def test_the_window_never_asks_about_the_other_pc(self):
        self.open()
        self.panel.switch.click()
        self.choose("Fake data", "Steady stream")
        self.assertFalse(self.dialog.isVisible())
        self.panel.switch.click()
        self.assertTrue(self.dialog.pretend.isVisible())

    def test_a_real_one_stays_on_until_you_turn_it_off(self):
        self.open()
        self.turn_on()
        self.choose("Fake data", "Steady stream")
        self.choose("Fake data", "Off (real data)")
        self.doctor.refresh()
        self.assertEqual((self.pc.plan, self.panel.switch.text()), (HIGH_PERFORMANCE, "Turn off stream mode"))
        self.choose("Fake data", "Steady stream")
        self.panel.switch.click()
        self.settle()
        self.assertEqual((self.pc.plan, len(self.pc.running)), (BALANCED, 3))


class LeavingAndComingBack(StreamModeTest):
    def test_quitting_hides_the_windows_and_puts_everything_back(self):
        doctor = self.open()
        doctor.sampler.stop = mock.Mock()
        self.turn_on()
        windows = doctor.window, doctor.panel, doctor.limits, doctor.ask_stream_mode
        for window in windows:
            window.show()
        finish = doctor.stream_mode.finish
        seen = []
        doctor.stream_mode.finish = lambda: (seen.extend(window.isVisible() for window in windows), finish())
        doctor.stop()
        self.assertEqual(seen, [False] * 4)
        self.assertEqual((self.pc.plan, self.pc.mode, len(self.pc.running)), (BALANCED, 0, 3))
        self.assertFalse(self.undo_file.exists())

    def test_the_next_start_puts_everything_back_and_says_so(self):
        self.open()
        self.turn_on()  # and then the app is killed
        doctor = self.open("Steady stream")  # with fake data, but it was the real PC that had changed
        with mock.patch.object(doctor.sampler, "start"):
            doctor.start()
        self.addCleanup(doctor.timer.stop)
        self.settle()
        self.assertEqual((self.pc.plan, self.pc.mode, len(self.pc.running)), (BALANCED, 0, 3))
        told = "It was still on when Stream Doctor last ended.\nEverything is back as it was."
        self.assertEqual(self.last_message(), ("Stream mode is off", told))

    def test_a_normal_start_says_nothing(self):
        doctor = self.open()
        with mock.patch.object(doctor.sampler, "start"):
            doctor.start()
        self.addCleanup(doctor.timer.stop)
        self.settle()
        doctor.tray.showMessage.assert_not_called()


@unittest.skipUnless(sys.platform == "win32", "about the Windows console")
class Console(unittest.TestCase):
    PROGRAM = """
import ctypes, time
from PySide6.QtCore import QTimer
from stream_doctor.app import main
from stream_doctor.core.stream_mode import ON

def start(self, start=main.StreamDoctor.start):
    start(self)
    self.panel.switch.click()
    self.ask_stream_mode.accept()
    QTimer.singleShot(1000, lambda: self.stream_mode.status.state == ON and
                      ctypes.WinDLL("kernel32").GenerateConsoleCtrlEvent(0, 0))

main.StreamDoctor.start = start
raise SystemExit(main.main(["--fake", "Steady stream"]))
"""

    def test_ctrl_c_quits_and_puts_everything_back(self):
        with tempfile.TemporaryDirectory() as folder:
            done = subprocess.run(
                [sys.executable, "-c", self.PROGRAM],
                env=os.environ | {"STREAM_DOCTOR_DATA": folder},
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=30,
                creationflags=subprocess.CREATE_NO_WINDOW,  # a console of its own
            )
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(sorted(os.listdir(folder)), ["crash.log", "settings.json"])
            self.assertEqual(Path(folder, "crash.log").read_text(encoding="utf-8"), "")
            self.assertTrue(json.loads(Path(folder, "settings.json").read_text())["game_mode"])


if __name__ == "__main__":
    unittest.main()
