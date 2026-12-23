import itertools
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from stream_doctor.core import stream_mode
from stream_doctor.core.settings import Settings
from stream_doctor.core.stream_mode import (
    BUSY,
    HIGH_PERFORMANCE,
    OFF,
    ON,
    ULTIMATE_PERFORMANCE,
    Program,
    Refused,
    Status,
    StreamMode,
    check_name,
    exe_name,
    short,
)
from stream_doctor.sources.fake import BALANCED, FakePc

POWER_SAVER = "a1841308-3541-4fab-bc81-f71556f20b4a"
CHANGES = ("use_power_plan", "store_game_mode", "close", "start")


def state(pc):
    return pc.plan, pc.mode, sorted(pc.running)


class PcOnDisk(FakePc):
    """Remembers its state in a file, the way Windows does when an app is killed."""

    def __init__(self, file):
        super().__init__()
        self._file = file
        if file.exists():
            self.__dict__ |= json.loads(file.read_text())

    def save(self):
        self._file.write_text(json.dumps({"plan": self.plan, "mode": self.mode, "running": self.running}))


def run_until_killed(folder, last):
    """Turns stream mode on and off, but the process ends just before step number `last`."""
    pc, steps = PcOnDisk(folder / "pc.json"), itertools.count()

    def step(function):
        def wrapper(*arguments, **options):
            if next(steps) == last:
                os._exit(9)
            function(*arguments, **options)
            pc.save()

        return wrapper

    for name in CHANGES:
        setattr(pc, name, step(getattr(pc, name)))
    os.replace, Path.unlink = step(os.replace), step(Path.unlink)  # the undo file
    mode = StreamMode(folder / "undo.json", pc, pc)
    for switch in (lambda: mode.turn_on(Settings()), mode.turn_off):
        switch()
        wait(mode)
    print(next(steps))


def wait(mode):
    while mode.status.state == BUSY:
        time.sleep(0.005)


class StreamModeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.file = self.folder / "undo.json"
        self.pc = FakePc()
        self.mode = StreamMode(self.file, self.pc, self.pc)

    def on(self, **settings):
        self.mode.turn_on(Settings(**settings))
        wait(self.mode)
        return self.mode.status

    def off(self):
        self.mode.turn_off()
        wait(self.mode)
        return self.mode.status


class OnAndOff(StreamModeTest):
    def test_changes_what_was_asked_and_puts_it_back(self):
        before = state(self.pc)
        self.assertEqual(self.on(), Status(ON, ("High performance", "Game Mode", "OneDrive closed", "Steam closed")))
        self.assertEqual(state(self.pc), (HIGH_PERFORMANCE, 1, ["Spotify.exe"]))
        self.assertEqual(self.off(), Status(OFF))
        self.assertEqual(state(self.pc), before)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_any_starting_point_comes_back_exactly(self):
        plans = (BALANCED, POWER_SAVER, HIGH_PERFORMANCE, ULTIMATE_PERFORMANCE)
        programs = ([], ["steam.exe"], ["OneDrive.exe", "Spotify.exe", "steam.exe"])
        ticks = (True, False)
        for plan, mode, running, power, game in itertools.product(plans, (None, 0, 1), programs, ticks, ticks):
            self.pc.plan, self.pc.mode, self.pc.running = plan, mode, running.copy()
            before = state(self.pc)
            with self.subTest(before=before, power=power, game=game):
                self.on(high_performance=power, game_mode=game, close_programs={"STEAM.exe": True, "Spotify.exe": False})
                fast = {ULTIMATE_PERFORMANCE: ULTIMATE_PERFORMANCE}.get(plan, HIGH_PERFORMANCE)
                left = sorted(name for name in running if name != "steam.exe")
                self.assertEqual(state(self.pc), (fast if power else plan, 1 if game else mode, left))
                self.assertEqual(self.off(), Status(OFF))
                self.assertEqual(state(self.pc), before)

    def test_nothing_is_noted_or_undone_when_all_is_as_wanted(self):
        self.pc.plan, self.pc.mode, self.pc.running = HIGH_PERFORMANCE, 1, []
        self.assertEqual(self.on(), Status(ON))
        self.assertFalse(self.file.exists())
        self.assertEqual(self.off(), Status(OFF))
        self.assertEqual(state(self.pc), (HIGH_PERFORMANCE, 1, []))

    def test_every_change_is_on_disk_before_it_is_made(self):
        noted = []
        for name in CHANGES[:3]:
            change = getattr(self.pc, name)
            setattr(
                self.pc,
                name,
                lambda *arguments, change=change: (noted.append(json.loads(self.file.read_text())[-1]), change(*arguments)),
            )
        self.on()
        self.assertEqual(
            noted,
            [
                {"kind": "power plan", "text": "High performance", "before": BALANCED, "after": HIGH_PERFORMANCE},
                {"kind": "game mode", "text": "Game Mode", "before": 0, "after": 1},
                {"kind": "program", "text": "OneDrive closed", "name": "OneDrive.exe", "target": "OneDrive.exe"},
                {"kind": "program", "text": "Steam closed", "name": "steam.exe", "target": "steam.exe"},
            ],
        )

    def test_what_you_change_yourself_meanwhile_stays(self):
        self.on()
        self.pc.plan, self.pc.mode = POWER_SAVER, 0
        self.pc.running.append("OneDrive.exe")
        self.assertEqual(self.off(), Status(OFF))
        self.assertEqual(state(self.pc), (POWER_SAVER, 0, ["OneDrive.exe", "Spotify.exe", "steam.exe"]))

    def test_shows_what_it_is_doing(self):
        seen = []
        close = self.pc.close
        self.pc.close = lambda program: (seen.append(self.mode.status), close(program))
        self.on(close_programs={"steam.exe": True})
        self.assertEqual(seen, [Status(BUSY, ("closing Steam…",))])

    def test_a_bug_does_not_leave_it_busy(self):
        self.pc.store_game_mode = mock.Mock(side_effect=ZeroDivisionError("a bug"))
        with mock.patch("threading.excepthook") as log:
            status = self.on()
            self.mode._work.join()
        self.assertEqual(status, Status(ON, problems=("Something went wrong: a bug",)))
        log.assert_called_once()
        self.assertEqual(self.off(), Status(OFF))
        self.assertEqual(self.pc.plan, BALANCED)


class Trouble(StreamModeTest):
    def test_no_high_performance_plan(self):
        self.pc.power_plans = lambda: {BALANCED: "Balanced"}
        status = self.on(close_programs={})
        self.assertEqual(status, Status(ON, ("Game Mode",), ("High performance: this PC doesn't have that power plan",)))
        self.assertEqual(self.pc.plan, BALANCED)

    def test_windows_ignores_the_new_plan(self):
        self.pc.use_power_plan = mock.Mock()
        self.assertEqual(self.on().problems, ("High performance: Windows didn't switch to that power plan",))

    def test_without_an_undo_file_nothing_is_changed(self):
        self.mode = StreamMode(self.folder / "missing" / "undo.json", self.pc, self.pc)
        before = state(self.pc)
        self.assertEqual(len(self.on().problems), 4)
        self.assertEqual(state(self.pc), before)

    def test_a_program_that_must_stay_open(self):
        self.pc.find = lambda name: Program(name, name, stays_open="one of its games is running")
        self.pc.close = mock.Mock()
        self.assertEqual(self.on(close_programs={"steam.exe": True}).problems, ("Steam: one of its games is running",))
        self.pc.close.assert_not_called()

    def test_a_slow_program_is_waited_for(self):
        answers = iter([Program("steam.exe", "steam.exe")] * 3)
        self.pc.find = lambda name: next(answers, None)
        with mock.patch.object(stream_mode.time, "sleep") as sleep:
            self.assertEqual(self.on(close_programs={"steam.exe": True}).details[-1], "Steam closed")
        self.assertEqual(sleep.mock_calls.count(mock.call(0.25)), 2)

    def test_a_program_that_does_not_close_is_reported_and_reopened_if_it_does_later(self):
        self.pc.close = mock.Mock()
        with mock.patch.object(stream_mode, "CLOSE_WITHIN", 0):
            status = self.on(close_programs={"steam.exe": True})
        self.assertEqual(status.problems, ("Steam: it is still running, so close it yourself if you want to",))
        self.pc.running.remove("steam.exe")
        self.assertEqual(self.off(), Status(OFF))
        self.assertIn("steam.exe", self.pc.running)

    def test_a_setting_that_cannot_be_restored_stays_on_the_list(self):
        self.on()
        restore, self.pc.use_power_plan = self.pc.use_power_plan, mock.Mock(side_effect=PermissionError("not now"))
        self.assertEqual(self.off(), Status(ON, ("High performance",), ("Couldn't undo “High performance”: not now",)))
        self.assertEqual((self.pc.mode, len(self.pc.running)), (0, 3))  # the rest is back
        self.pc.use_power_plan = restore
        self.assertEqual(self.off(), Status(OFF))
        self.assertEqual(self.pc.plan, BALANCED)

    def test_what_can_never_be_restored_is_told_once(self):
        self.on()
        self.pc.use_power_plan = mock.Mock(side_effect=FileNotFoundError("no such plan"))
        self.pc.start = mock.Mock(side_effect=PermissionError("no"))
        status = self.off()
        self.assertEqual(status.state, OFF)
        undone = ("Steam closed”: no", "OneDrive closed”: no", "High performance”: no such plan")
        self.assertEqual(status.problems, tuple(f"Couldn't undo “{end}" for end in undone))
        self.assertFalse(self.file.exists())

    def test_a_damaged_undo_file(self):
        for text in ("", "{", "\0\0\0"):
            self.file.write_text(text)
            self.mode.recover()
            wait(self.mode)
            self.assertEqual((self.mode.status.state, len(self.mode.status.problems)), (OFF, 1), text)
            self.assertIn("undo.json is damaged", self.mode.status.problems[0])
            self.assertFalse(self.file.exists())


class Leaving(StreamModeTest):
    def test_quitting_puts_everything_back(self):
        before = state(self.pc)
        self.on()
        self.mode.finish()
        self.assertEqual(state(self.pc), before)
        self.assertFalse(self.file.exists())

    def test_quitting_without_stream_mode_changes_nothing(self):
        self.pc.plan = HIGH_PERFORMANCE
        self.mode.finish()
        self.assertEqual(self.pc.plan, HIGH_PERFORMANCE)

    def test_quitting_while_a_program_closes(self):
        """It has to be gone before it can come back, and nothing else gets closed any more."""
        before, close = state(self.pc), self.pc.close

        def slowly(program):
            leave.start()
            time.sleep(0.2)
            close(program)

        leave = stream_mode.threading.Thread(target=self.mode.finish)
        self.pc.close = mock.Mock(side_effect=slowly)
        self.mode.turn_on(Settings())
        self.mode._work.join()
        leave.join()
        self.assertEqual(self.pc.close.call_count, 1)
        self.assertEqual(state(self.pc), before)
        self.assertFalse(self.file.exists())

    def test_signing_out_restores_settings_but_opens_nothing(self):
        self.on()
        self.pc.signing_out = lambda: True
        self.mode.finish()
        self.assertEqual(state(self.pc), (BALANCED, 0, ["Spotify.exe"]))
        self.assertFalse(self.file.exists())

    def test_what_fails_while_quitting_is_tried_and_told_at_the_next_start(self):
        self.on()
        self.pc.start = mock.Mock(side_effect=PermissionError("no"))
        self.mode.finish()
        self.assertTrue(self.file.exists())
        self.mode = StreamMode(self.file, self.pc, self.pc)
        self.mode.recover()
        wait(self.mode)
        problems = "Couldn't undo “Steam closed”: no", "Couldn't undo “OneDrive closed”: no"
        self.assertEqual(self.mode.status, Status(OFF, (), problems, after_crash=True))
        self.assertFalse(self.file.exists())

    def test_a_locked_undo_file_does_not_stop_the_app_from_ending(self):
        with mock.patch.object(Path, "read_text", side_effect=PermissionError("locked")):
            self.mode.finish()

    def test_nothing_to_recover(self):
        self.mode.recover()
        self.assertEqual(self.mode.status, Status())


class Killed(StreamModeTest):
    """The app in a process of its own that ends without any warning."""

    def run_until_killed(self, last):
        folder = self.folder / str(last)
        folder.mkdir()
        code = "import sys, pathlib; from tests.test_stream_mode import run_until_killed as run; "
        code += "run(pathlib.Path(sys.argv[1]), int(sys.argv[2]))"
        done = subprocess.run([sys.executable, "-c", code, folder, str(last)], capture_output=True, text=True, timeout=60)
        return folder, done

    def test_at_any_step_the_next_start_puts_everything_back(self):
        before = state(FakePc())
        _, whole = self.run_until_killed(-1)
        steps = int(whole.stdout)
        self.assertEqual(steps, 13, whole.stderr)  # 4 changes with their notes, and 5 to undo them
        with ThreadPoolExecutor(4) as pool:
            runs = list(pool.map(self.run_until_killed, range(steps)))
        halfway = set()
        for last, (folder, done) in enumerate(runs):
            with self.subTest(last=last):
                self.assertEqual(done.returncode, 9, done.stderr)
                pc = PcOnDisk(folder / "pc.json")
                halfway.add(str(state(pc)))
                mode = StreamMode(folder / "undo.json", pc, pc)
                mode.recover()
                wait(mode)
                self.assertEqual(mode.status, Status(OFF, after_crash=last > 0))
                self.assertEqual(state(pc), before)
                self.assertFalse((folder / "undo.json").exists())
        self.assertEqual(len(halfway), 5)  # it really was killed before, between and after the 4 changes


class Names(unittest.TestCase):
    def test_discord_is_refused_in_any_spelling(self):
        for name in ("Discord.exe", "DISCORD.EXE", "discord", "DiscordPTB.exe", "DiscordCanary.exe", "Update.exe"):
            with self.subTest(name=name), self.assertRaisesRegex(Refused, "never touches Discord"):
                check_name(exe_name(name))

    def test_the_app_itself_is_refused(self):
        with self.assertRaisesRegex(Refused, "Stream Doctor itself"):
            check_name(Path(sys.executable).name.upper())
        check_name("steam.exe")

    def test_exe_names(self):
        typed = {
            " spotify ": "spotify.exe",
            "Spotify.EXE": "Spotify.EXE",
            '"C:\\Program Files\\Epic Games\\EpicGamesLauncher.exe"': "EpicGamesLauncher.exe",
            "Battle.net": "Battle.net.exe",
            "  ": "",
        }
        self.assertEqual({text: exe_name(text) for text in typed}, typed)

    def test_short_names(self):
        names = {"steam.exe": "Steam", "OneDrive.exe": "OneDrive", "X.EXE": "X", ".exe": "", "Battle.net.exe": "Battle.net"}
        self.assertEqual({name: short(name) for name in names}, names)


if __name__ == "__main__":
    unittest.main()
