import ctypes
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import PySide6

from stream_doctor.core.stream_mode import Program, Refused
from stream_doctor.sources import programs
from stream_doctor.sources.processes import Process
from stream_doctor.sources.programs import AffectedProcess, Details, UniqueProcess

WINDOW = """
import os, sys
from PySide6.QtWidgets import QApplication, QLabel
app = QApplication([])
if "stay" in sys.argv:
    app.commitDataRequest.connect(lambda manager: manager.cancel())
label = QLabel("Stream Doctor test")
label.setVisible("hidden" not in sys.argv)
label.winId()
print(os.getpid(), flush=True)
app.exec()
"""


class Find(unittest.TestCase):
    """What gets picked from a made-up list of processes."""

    def setUp(self):
        self.processes, self.paths, self.opened = [], {}, []
        self.administrator = self.playing = False

        def look_at(pid):
            self.opened.append(pid)
            path = self.paths.get(pid)
            return path and Details(pid, started=pid * 100, path=path, target=path)

        for patch in (
            mock.patch.object(programs, "processes", lambda: self.processes),
            mock.patch.object(programs, "_look_at", look_at),
            mock.patch.object(programs, "_is_administrator", lambda: self.administrator),
            mock.patch.object(programs, "_steam_game_is_running", lambda: self.playing),
            mock.patch.dict(os.environ, {"SystemRoot": r"C:\Windows"}),
        ):
            patch.start()
            self.addCleanup(patch.stop)

    def run_program(self, pid, path, parent=1):
        self.processes.append(Process(pid, parent, path.rpartition("\\")[2]))
        self.paths[pid] = path

    def test_only_the_main_process_counts_not_its_helpers(self):
        path = r"C:\Apps\Spotify.exe"
        self.run_program(10, path)
        self.run_program(11, path, parent=10)
        self.run_program(12, path, parent=11)
        self.run_program(13, r"C:\Apps\other.exe")
        self.assertEqual(programs.find("spotify.EXE"), Program("Spotify.exe", path, ((10, 1000),)))
        self.assertEqual(self.opened, [10])

    def test_several_copies_belong_together(self):
        for pid in (10, 20):
            self.run_program(pid, r"C:\Apps\player.exe")
        self.assertEqual(programs.find("player.exe").processes, ((10, 1000), (20, 2000)))

    def test_not_running(self):
        self.run_program(10, r"C:\Apps\Spotify.exe")
        self.assertIsNone(programs.find("steam.exe"))
        self.assertEqual(self.opened, [])

    def test_processes_of_other_users_do_not_count(self):
        self.run_program(10, r"C:\Apps\Spotify.exe")
        self.paths.clear()
        self.assertIsNone(programs.find("Spotify.exe"))

    def test_a_process_id_that_now_belongs_to_another_program(self):
        self.run_program(10, r"C:\Apps\Spotify.exe")
        self.paths[10] = r"C:\Apps\important.exe"
        self.assertIsNone(programs.find("Spotify.exe"))

    def test_discord_is_never_opened_in_any_spelling(self):
        for pid, name in enumerate(("Discord.exe", "DiscordPTB.exe", "DiscordCanary.exe", "Update.exe"), 10):
            self.run_program(pid, rf"C:\Apps\{name}")
            for spelling in (name, name.lower(), name.upper()):
                program = Program(name=spelling, target=spelling, processes=((pid, 1),))
                for touch in (programs.find, lambda _, p=program: programs.close(p), lambda s: programs.start(s, s)):
                    with self.subTest(spelling), mock.patch.multiple(programs, _open=None, _ask_to_close=None):
                        self.assertRaisesRegex(Refused, "never touches Discord", touch, spelling)
        self.assertEqual(self.opened, [])

    def test_reasons_to_leave_a_program_open(self):
        self.run_program(10, r"C:\Windows\explorer.exe")
        self.run_program(11, r"C:\Steam\steam.exe")
        self.run_program(12, r"C:\Game one\launcher.exe")
        self.run_program(13, r"C:\Game two\launcher.exe")
        self.run_program(14, r"C:\Apps\Spotify.exe")
        self.assertIn("part of Windows", programs.find("explorer.exe").stays_open)
        self.assertIn("two different programs", programs.find("launcher.exe").stays_open)
        self.assertEqual(programs.find("steam.exe").stays_open, "")
        self.playing = True
        self.assertIn("one of its games is running", programs.find("steam.exe").stays_open)
        self.assertEqual(programs.find("Spotify.exe").stays_open, "")
        self.administrator = True
        self.assertIn("running as administrator", programs.find("steam.exe").stays_open)


class CloseAndStart(unittest.TestCase):
    def setUp(self):
        self.open, self.ask = mock.Mock(), mock.Mock()
        patch = mock.patch.multiple(programs, _open=self.open, _ask_to_close=self.ask, _is_administrator=lambda: False)
        patch.start()
        self.addCleanup(patch.stop)

    def test_steam_and_onedrive_have_their_own_switches(self):
        for name, close, start in (("steam.exe", "-shutdown", "-silent"), ("OneDrive.exe", "/shutdown", "/background")):
            programs.close(Program(name, target=name, processes=((1, 2),)))
            programs.start(name, name)
            self.assertEqual(self.open.call_args_list[-2:], [mock.call(name, close), mock.call(name, start)])
        self.ask.assert_not_called()

    def test_other_programs_are_asked_by_windows(self):
        programs.close(Program("Spotify.exe", target="path", processes=((1, 2),)))
        self.ask.assert_called_once_with(((1, 2),))
        programs.start("Spotify.exe", "path")
        self.open.assert_called_once_with("path", "")

    def test_an_administrator_opens_nothing(self):
        with mock.patch.object(programs, "_is_administrator", lambda: True), self.assertRaises(Refused):
            programs.start("Spotify.exe", "path")
        self.open.assert_not_called()


class RestartManager(unittest.TestCase):
    """The order of the calls and what the answers lead to, with a made-up rstrtmgr.dll."""

    def ask(self, affected=(10,), room=0, shutdown=0):
        self.calls = []

        def get_list(_session, _needed, count, rows, _reasons):
            for row, pid in zip(rows, affected):
                row.process.pid = pid
            return 0 if len(affected) <= count._obj.value else 234

        manager = mock.Mock(
            RmStartSession=lambda *_: self.calls.append("start"),
            RmRegisterResources=lambda _s, _f, _n, count, rows, *_: self.calls.append(
                [(row.pid, row.started_high << 32 | row.started_low) for row in rows[:count]]
            ),
            RmGetList=get_list,
            RmShutdown=lambda _session, flags, _: self.calls.append(f"shut down {flags}") or shutdown,
            RmEndSession=lambda _: self.calls.append("end"),
        )
        with (
            mock.patch.object(ctypes, "WinDLL", lambda _: manager, create=True),
            mock.patch.object(ctypes, "WinError", lambda code: OSError(code, "error"), create=True),
        ):
            programs._ask_to_close(((10, 0x1_2345_6789_ABCD),))

    def test_closes_without_force(self):
        self.ask()
        self.assertEqual(self.calls, ["start", [(10, 0x1_2345_6789_ABCD)], "shut down 0", "end"])

    def test_nothing_is_closed_if_that_would_close_others_too(self):
        self.assertRaises(Refused, self.ask, affected=(11,))
        self.assertEqual(self.calls[2:], ["end"])
        self.assertRaises(OSError, self.ask, affected=(10, 11))
        self.assertEqual(self.calls[2:], ["end"])

    def test_a_program_may_refuse(self):
        self.assertRaisesRegex(Refused, "didn't close", self.ask, shutdown=351)
        self.assertEqual(self.calls[-1], "end")


class StorePrograms(unittest.TestCase):
    """Programs from the Microsoft Store can't be started through their path."""

    def look_at(self, path, error):
        def name(_handle, _flags, text, _size):
            text.value = path
            return 1

        def store_id(_handle, _size, text):
            text.value = "Some.App_1234!App"
            return error

        kernel32 = mock.Mock(
            OpenProcess=mock.Mock(return_value=5), QueryFullProcessImageNameW=name, GetApplicationUserModelId=store_id
        )
        with mock.patch.object(ctypes, "WinDLL", lambda *_, **__: kernel32, create=True):
            details = programs._look_at(10)
        kernel32.OpenProcess.assert_called_once_with(0x1000, False, 10)
        kernel32.CloseHandle.assert_called_once()
        return details

    def test_target(self):
        store = r"C:\Program Files\WindowsApps\Some.App_1.0_x64__1234\App.exe"
        self.assertEqual(self.look_at(store, 0).target, r"shell:AppsFolder\Some.App_1234!App")
        self.assertEqual(self.look_at(store, 15703).target, store)  # it has no such id
        self.assertEqual(self.look_at(r"C:\Apps\App.exe", 0).target, r"C:\Apps\App.exe")


@unittest.skipUnless(sys.platform == "win32", "asks Windows")
class RealWindows(unittest.TestCase):
    def test_structures_have_the_sizes_windows_expects(self):
        self.assertEqual((ctypes.sizeof(UniqueProcess), ctypes.sizeof(AffectedProcess)), (12, 668))

    def test_looks_at_a_process(self):
        details = programs._look_at(os.getpid())
        self.assertEqual(Path(details.path).name.lower(), Path(sys._base_executable).name.lower())
        since = time.time() - (details.started / 1e7 - 11_644_473_600)  # Windows counts from 1601
        self.assertTrue(0 <= since < 3600, since)
        self.assertIsNone(programs._look_at(0))

    def open_window(self, *arguments):
        """A program with a window, in a process of its own."""
        window = subprocess.Popen(
            [Path(sys.base_prefix, "pythonw.exe"), "-c", WINDOW, *arguments],
            env=os.environ | {"PYTHONPATH": str(Path(PySide6.__file__).parent.parent)},
            stdout=subprocess.PIPE,
            text=True,
        )
        self.addCleanup(window.stdout.close)
        self.addCleanup(window.wait, 10)
        self.addCleanup(window.terminate)
        details = programs._look_at(int(window.stdout.readline()))
        return window, ((details.pid, details.started),)

    def test_closes_a_real_window(self):
        window, processes = self.open_window()
        programs._ask_to_close(processes)
        self.assertEqual(window.wait(10), 0)

    def test_a_window_that_wants_to_stay_is_left_open(self):
        window, processes = self.open_window("stay")
        self.assertRaises(Refused, programs._ask_to_close, processes)
        self.assertIsNone(window.poll())

    def test_starts_a_program_in_its_own_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            result, before = Path(folder, "result.txt"), os.environ["PATH"]
            code = f"import os, pathlib; pathlib.Path(r'{result}').write_text(os.getcwd() + '|' + os.environ['PATH'])"
            programs._open(str(Path(sys.base_prefix, "pythonw.exe")), f'-c "{code}"')
            for _ in range(200):
                if result.exists() and result.read_text():
                    break
                time.sleep(0.05)
            started_in, path = result.read_text().split("|")
        self.assertEqual(started_in.lower(), sys.base_prefix.lower())
        self.assertIn("PySide6", before)
        self.assertNotIn("PySide6", path)  # else it might load our Qt files
        self.assertEqual(os.environ["PATH"], before)

    def test_programs_with_windows(self):
        names = programs.with_windows()
        self.assertEqual(names, sorted(names, key=str.lower))
        self.assertNotIn("explorer.exe", [name.lower() for name in names])

    def test_only_visible_windows_count(self):
        """And only programs that stream mode would close, so none as administrator."""
        for argument, administrator, offered in (
            ("hidden", False, []),
            ("visible", False, ["pythonw.exe"]),
            ("visible", True, []),
        ):
            window, _ = self.open_window(argument)
            with mock.patch.multiple(  # as if nothing else was running
                programs,
                processes=lambda pid=window.pid: [Process(pid, 1, "pythonw.exe")],
                process_names=lambda pid=window.pid: {pid: "pythonw.exe"},
                _is_administrator=lambda administrator=administrator: administrator,
            ):
                self.assertEqual(programs.with_windows(), offered, (argument, administrator))

    def test_nothing_is_asked_about_discords_windows(self):
        window, _ = self.open_window()
        user32 = ctypes.WinDLL("user32")
        asked = mock.Mock(side_effect=user32.IsWindowVisible)
        library = mock.Mock(wraps=user32, IsWindowVisible=asked)
        for name, times in (("Discord.exe", 0), ("other.exe", 1)):
            asked.reset_mock()
            with (
                mock.patch.object(ctypes, "WinDLL", lambda _: library),
                mock.patch.object(programs, "process_names", lambda name=name: {window.pid: name}),
                mock.patch.object(programs, "_may_be_closed", lambda _: True),
            ):
                self.assertEqual(programs.with_windows(), [name] * times)
            self.assertEqual(asked.called, bool(times))

    def test_running_steam_game(self):
        import winreg

        own = r"Software\StreamDoctorTest"
        keys = [own, rf"{own}\Apps", rf"{own}\Apps\10", rf"{own}\Apps\20"]

        def store(key, name, value):
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as opened:
                winreg.SetValueEx(opened, name, 0, winreg.REG_DWORD, value)

        with mock.patch.object(programs, "STEAM", own):
            self.assertFalse(programs._steam_game_is_running())  # no Steam at all
            for key in keys:
                winreg.CreateKey(winreg.HKEY_CURRENT_USER, key).Close()
                self.addCleanup(winreg.DeleteKey, winreg.HKEY_CURRENT_USER, key)
            self.assertFalse(programs._steam_game_is_running())
            for key, name in ((own, "RunningAppID"), (keys[2], "Running"), (keys[3], "Running")):
                store(key, name, 1)
                self.assertTrue(programs._steam_game_is_running(), key)
                store(key, name, 0)
                self.assertFalse(programs._steam_game_is_running(), key)


if __name__ == "__main__":
    unittest.main()
