"""Starts the app and connects its parts."""

import argparse
import ctypes
import faulthandler
import sys
import threading
import time
import traceback

from PySide6.QtCore import QTimer
from PySide6.QtGui import QActionGroup
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from stream_doctor.app.look import STATE_COLOUR, pulse_icon
from stream_doctor.app.mini_window import MiniWindow
from stream_doctor.core import wording
from stream_doctor.core.drops import DropWatcher
from stream_doctor.core.sampler import Sampler
from stream_doctor.core.settings import Settings, data_folder
from stream_doctor.sources.fake import ALL, SCENARIOS, FakeReader

HEIGHTS = {"Not set": None, "720p": 720, "1080p": 1080, "1440p": 1440, "2160p (4K)": 2160}
FRAME_RATES = {"Not set": None, "30 fps": 30, "60 fps": 60}
ERROR_ALREADY_EXISTS = 183


def real_reader():
    from stream_doctor.sources.nvidia import NvidiaReader  # not needed, or possible, with fake data

    return NvidiaReader()


class StreamDoctor:
    def __init__(self, settings_file, fake=None):
        self.settings_file = settings_file
        self.settings = Settings.load(settings_file)
        self.sampler = Sampler(FakeReader(fake) if fake else real_reader(), self._watcher())
        self._shown = self._icon_state = object()  # nothing yet

        self.menu = QMenu()
        self.window = MiniWindow(self.menu)
        self.tray = QSystemTrayIcon()
        self.icons = {state: pulse_icon(colour) for state, colour in STATE_COLOUR.items()}
        self._fill_menu(fake)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._tray_clicked)
        self.window.moved.connect(self._remember_place)

        self.timer = QTimer(interval=250)
        self.timer.timeout.connect(self.refresh)

    def start(self):
        self.refresh()
        self.window.place(self.settings.window_x, self.settings.window_y)
        self.window.show()
        self.tray.show()
        self.sampler.start()
        self.timer.start()

    def stop(self):
        self.timer.stop()
        self.sampler.stop()
        self.sampler.reader.close()
        self.tray.hide()

    def refresh(self):
        snapshot = self.sampler.current()
        if snapshot == self._shown:
            return
        self._shown = snapshot
        self.window.show_snapshot(snapshot)
        self.tray.setToolTip(wording.tooltip(snapshot))
        state = wording.state(snapshot)
        if state != self._icon_state:
            self._icon_state = state
            self.tray.setIcon(self.icons[state])

    def _watcher(self):
        return DropWatcher(self.settings.target_height, self.settings.target_fps)

    def _fill_menu(self, fake):
        self.menu.addAction("Show or hide the mini window", self._toggle_window)
        self.menu.addSeparator()
        self._choices("Resolution picked in Discord", HEIGHTS, self.settings.target_height, self._set_height)
        self._choices("Fps picked in Discord", FRAME_RATES, self.settings.target_fps, self._set_fps)
        self.menu.addAction("Compare with this quality from now on", self._start_over)
        self.menu.addSeparator()
        scenarios = {"Off (real data)": None} | {name: name for name in SCENARIOS}
        self._choices("Fake data", scenarios, fake, self._use_fake)
        self.menu.addSeparator()
        self.menu.addAction("Quit", QApplication.quit)

    def _choices(self, title, options, current, choose):
        """A submenu where exactly one option is ticked."""
        submenu = self.menu.addMenu(title)
        group = QActionGroup(submenu)
        for name, value in options.items():
            action = submenu.addAction(name)
            action.setCheckable(True)
            action.setChecked(value == current)
            action.triggered.connect(lambda _checked, value=value: choose(value))
            group.addAction(action)

    def _set_height(self, height):
        self.settings.target_height = height
        self._save_and_compare_again()

    def _set_fps(self, fps):
        self.settings.target_fps = fps
        self._save_and_compare_again()

    def _save_and_compare_again(self):
        self._start_over()
        self.settings.save(self.settings_file)

    def _start_over(self):
        self.sampler.watcher = self._watcher()

    def _use_fake(self, name):
        self.sampler.reader = FakeReader(name) if name else real_reader()
        self._start_over()

    def _remember_place(self, place):
        self.settings.window_x, self.settings.window_y = place.x(), place.y()
        self.settings.save(self.settings_file)

    def _tray_clicked(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._toggle_window()

    def _toggle_window(self):
        self.window.setVisible(not self.window.isVisible())


def log_crashes(path):
    log = open(path, "a", encoding="utf-8", buffering=1)  # stays open while the app runs
    faulthandler.enable(log)

    def write(kind, error, trace):
        log.write(f"\n{time.strftime('%Y-%m-%d %H:%M:%S')}\n{''.join(traceback.format_exception(kind, error, trace))}")
        sys.__excepthook__(kind, error, trace)

    sys.excepthook = write
    threading.excepthook = lambda args: write(args.exc_type, args.exc_value, args.exc_traceback)


def already_running(folder):
    """Claims a name that Windows frees by itself when the app ends, even after a crash."""
    if sys.platform != "win32":
        return False
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel32.CreateMutexW(None, False, f"StreamDoctor {folder.as_posix()}")
    return ctypes.get_last_error() == ERROR_ALREADY_EXISTS


def main(arguments=None):
    parser = argparse.ArgumentParser(prog="stream_doctor", description="Shows how well Discord Go Live is being encoded.")
    parser.add_argument("--fake", nargs="?", const=ALL, choices=SCENARIOS, help="use scripted streams instead of real data")
    options = parser.parse_args(arguments)

    app = QApplication(sys.argv[:1])
    app.setApplicationName("Stream Doctor")
    app.setQuitOnLastWindowClosed(False)  # hiding the mini window leaves the tray icon
    folder = data_folder()
    folder.mkdir(parents=True, exist_ok=True)
    log_crashes(folder / "crash.log")

    if already_running(folder):
        QMessageBox.information(None, "Stream Doctor", "Stream Doctor is already running. Look for its icon in the tray.")
        return 1

    doctor = StreamDoctor(folder / "settings.json", options.fake)
    app.aboutToQuit.connect(doctor.stop)
    doctor.start()
    return app.exec()
