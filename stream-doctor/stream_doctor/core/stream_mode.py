"""Stream mode: changes Windows while you stream, and puts everything back afterwards.

Every change is written to the undo file before it is made. So even if the app is killed
halfway, its next start knows what to put back.
"""

import json
import re
import sys
import threading
import time
from contextlib import suppress
from dataclasses import dataclass
from functools import partial
from pathlib import Path, PureWindowsPath

from stream_doctor.core.settings import save_json

# Windows' own ids for these power plans, the same on every PC
HIGH_PERFORMANCE = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
ULTIMATE_PERFORMANCE = "e9a42b02-d5df-448d-aa00-03f14749eb61"
CLOSE_WITHIN = 30  # seconds
OFF, BUSY, ON = "off", "busy", "on"


class Refused(OSError):
    """Why something isn't done, in plain English."""


@dataclass(frozen=True)
class Status:
    """What the interface shows. Replaced as a whole, never edited."""

    state: str = OFF
    details: tuple[str, ...] = ()  # what is different now, or what is going on
    problems: tuple[str, ...] = ()
    after_crash: bool = False  # the last run ended without putting things back


@dataclass(frozen=True)
class Program:
    """A running program from the list of those to close."""

    name: str  # its exe, as Windows spells it
    target: str  # what to open to start it again
    processes: tuple[tuple[int, int], ...] = ()  # (pid, start time)
    stays_open: str = ""  # why, or "" if it may be closed


class StreamMode:
    """The interface calls `turn_on` and `turn_off`, which work in the background, and shows `status`.

    `windows` and `programs` are the modules windows_settings and programs, or a stand-in for both.
    """

    def __init__(self, undo_file, windows, programs):
        self.status = Status()
        self._undo_file = undo_file
        self._windows = windows
        self._programs = programs
        self._work = None
        self._leaving = threading.Event()

    def turn_on(self, settings):
        jobs = []
        if settings.high_performance:
            jobs.append(("High performance", self._use_high_performance))
        if settings.game_mode:
            jobs.append(("Game Mode", self._turn_on_game_mode))
        jobs += [(short(name), partial(self._close, name)) for name, ticked in settings.close_programs.items() if ticked]
        self._in_background(self._change, jobs)

    def turn_off(self):
        self._in_background(self._put_back)

    def recover(self):
        """For the start of the app: puts back what the last run left behind if it was killed. Returns whether it was."""
        if not self._undo_file.exists():
            return False
        self._in_background(self._put_back, True)
        return True

    def finish(self):
        """For the end of the app: puts everything back before it returns."""
        self._leaving.set()
        if self._work:  # let it finish what it is doing, but Windows won't wait while it is signing out
            self._work.join(1 if self._windows.signing_out() else CLOSE_WITHIN + 5)
        with suppress(OSError):  # the next start tries again
            self.status = self._put_back()

    def _in_background(self, job, *arguments):
        def work():
            try:
                self.status = job(*arguments)
            except Exception as error:  # a bug must not leave "busy" on screen for good
                state = ON if self._undo_file.exists() else OFF
                self.status = Status(state, problems=(f"Something went wrong: {error}",))
                raise

        self.status = Status(BUSY)
        self._work = threading.Thread(target=work, name="stream mode", daemon=True)
        self._work.start()

    def _change(self, jobs):
        done, problems = [], []
        for what, job in jobs:
            if self._leaving.is_set():
                break
            try:
                done += job()
            except OSError as error:
                problems.append(f"{what}: {error}")
        return Status(ON, tuple(done), tuple(problems))

    # Each job returns what it changed, which is nothing if everything was as wanted already.

    def _use_high_performance(self):
        before = self._windows.power_plan()
        if before in (HIGH_PERFORMANCE, ULTIMATE_PERFORMANCE):
            return []
        if HIGH_PERFORMANCE not in self._windows.power_plans():
            raise Refused("this PC doesn't have that power plan")
        text = "High performance"
        self._note({"kind": "power plan", "text": text, "before": before, "after": HIGH_PERFORMANCE})
        self._windows.use_power_plan(HIGH_PERFORMANCE)
        if self._windows.power_plan() != HIGH_PERFORMANCE:
            raise Refused("Windows didn't switch to that power plan")
        return [text]

    def _turn_on_game_mode(self):
        before = self._windows.game_mode()
        if before == 1:
            return []
        text = "Game Mode"
        self._note({"kind": "game mode", "text": text, "before": before, "after": 1})
        self._windows.store_game_mode(1)
        return [text]

    def _close(self, name):
        program = self._programs.find(name)
        if program is None:
            return []
        if program.stays_open:
            raise Refused(program.stays_open)
        self.status = Status(BUSY, (f"closing {short(name)}…",))
        text = f"{short(program.name)} closed"
        self._note({"kind": "program", "text": text, "name": program.name, "target": program.target})
        self._programs.close(program)
        give_up = time.monotonic() + CLOSE_WITHIN
        while self._programs.find(name):
            if time.monotonic() > give_up:
                raise Refused("it is still running, so close it yourself if you want to")
            time.sleep(0.25)
        return [text]

    def _note(self, step):
        save_json(self._undo_file, [*self._steps(), step])

    def _steps(self):
        """What to put back, oldest first."""
        try:
            return json.loads(self._undo_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []

    def _put_back(self, after_crash=False):
        """It does no harm to do this twice, for example because the app was killed in between."""
        left, problems = [], []
        try:
            steps = self._steps()
        except ValueError:
            steps = []
            problems.append(f"{self._undo_file.name} is damaged, so please check your power plan and Game Mode yourself")
        for step in reversed(steps):
            try:
                self._undo(step)
            except OSError as error:
                problems.append(f"Couldn't undo “{step['text']}”: {error}")
                hopeless = step["kind"] == "program" or isinstance(error, FileNotFoundError)
                if not hopeless or self._leaving.is_set():  # the next start tries again, and can tell you
                    left.insert(0, step)
        with suppress(OSError):
            if left:
                save_json(self._undo_file, left)
            else:
                self._undo_file.unlink(missing_ok=True)
        return Status(ON if left else OFF, tuple(step["text"] for step in left), tuple(problems), after_crash)

    def _undo(self, step):
        """Leaves alone what you have changed yourself in the meantime."""
        if step["kind"] == "power plan":
            if self._windows.power_plan() == step["after"]:
                self._windows.use_power_plan(step["before"])
        elif step["kind"] == "game mode":
            if self._windows.game_mode() == step["after"]:
                self._windows.store_game_mode(step["before"])
        elif not self._windows.signing_out() and not self._programs.find(step["name"]):
            self._programs.start(step["name"], step["target"])

    # What the window that asks you first shows

    def look_at_power_plan(self):
        """(whether this PC has the High performance plan, what is in use now)"""
        plan, plans = self._windows.power_plan(), self._windows.power_plans()
        if plan in (HIGH_PERFORMANCE, ULTIMATE_PERFORMANCE):
            return True, "on already"
        if HIGH_PERFORMANCE not in plans:
            return False, "this PC doesn't have it"
        return True, f"now {plans.get(plan) or 'another one'}"

    def look_at_game_mode(self):
        return {0: "now off", 1: "on already"}.get(self._windows.game_mode(), "left at Windows' default")

    def look_at_program(self, name):
        try:
            program = self._programs.find(name)
        except Refused as why:
            return f"stays open: {why}"
        if program and program.stays_open:
            return f"stays open: {program.stays_open}"
        return "running" if program else "not running"

    def programs_with_windows(self):
        return self._programs.with_windows()


def check_name(name):
    """Raises Refused for the programs that are never opened, closed or started."""
    name = name.lower()
    if name.startswith("discord") or name == "update.exe":  # Discord's updater is called that
        raise Refused("Stream Doctor never touches Discord")
    if name == Path(sys.executable).name.lower():
        raise Refused("that is Stream Doctor itself")


def exe_name(text):
    """What you typed or pasted, as an exe name. For example, "spotify" becomes "spotify.exe"."""
    name = PureWindowsPath(text.strip().strip('"')).name
    return name if not name or name.lower().endswith(".exe") else f"{name}.exe"


def short(name):
    """An exe name the way people say it. For example, "steam.exe" becomes "Steam"."""
    text = re.sub(r"\.exe$", "", name, flags=re.IGNORECASE)
    return text[:1].upper() + text[1:]
