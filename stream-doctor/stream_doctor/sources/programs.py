"""Finds, closes and opens the programs you chose for stream mode.

Only here does the app open other processes, and only with the right to see where a
program is and since when it runs. Discord's are refused before that.
"""

import ctypes
import os
import sys
from ctypes import byref, wintypes
from pathlib import PureWindowsPath
from typing import NamedTuple

from stream_doctor.core.reading import is_discord
from stream_doctor.core.stream_mode import Program, Refused, check_name
from stream_doctor.sources.permission import OWN_TOKEN
from stream_doctor.sources.processes import process_names, processes

if sys.platform == "win32":
    import winreg

# {exe name: how to close it, how to start it without a window}
OWN_SWITCHES = {"steam.exe": ("-shutdown", "-silent"), "onedrive.exe": ("/shutdown", "/background")}
STEAM = r"Software\Valve\Steam"

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_ELEVATION_TYPE, ELEVATED = 18, 2
COINIT_APARTMENTTHREADED = 0x2
SW_SHOWMINNOACTIVE = 7
LONGEST_PATH, LONGEST_STORE_ID = 32_768, 130


class UniqueProcess(ctypes.Structure):
    """RM_UNIQUE_PROCESS. The start time tells two processes apart that got the same id one after the other."""

    _fields_ = [("pid", wintypes.DWORD), ("started_low", wintypes.DWORD), ("started_high", wintypes.DWORD)]


class AffectedProcess(ctypes.Structure):
    """RM_PROCESS_INFO"""

    _fields_ = [
        ("process", UniqueProcess),
        ("strAppName", wintypes.WCHAR * 256),
        ("strServiceShortName", wintypes.WCHAR * 64),
        ("ApplicationType", ctypes.c_int),
        ("AppStatus", wintypes.ULONG),
        ("TSSessionId", wintypes.DWORD),
        ("bRestartable", wintypes.BOOL),
    ]


class Details(NamedTuple):
    pid: int
    started: int  # in Windows' own time format
    path: str
    target: str  # what to open to start it again


def find(name):
    """The running program of that name, or None."""
    check_name(name)
    same = [process for process in processes() if process.exe.lower() == name.lower()]
    pids = {process.pid for process in same}
    mains = [_look_at(process.pid) for process in same if process.parent not in pids]  # the others are their helpers
    mains = [main for main in mains if main and PureWindowsPath(main.path).name.lower() == name.lower()]
    if not mains:
        return None
    return Program(
        name=same[0].exe,
        target=mains[0].target,
        processes=tuple((main.pid, main.started) for main in mains),
        stays_open=_why_it_stays_open(name, {main.path for main in mains}),
    )


def with_windows():
    """The exe names of the programs that show a window and may be closed."""
    user32 = ctypes.WinDLL("user32")
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    names, found = process_names(), set()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def note(window, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(window, byref(pid))
        name = names.get(pid.value)
        if name and not is_discord(name) and user32.IsWindowVisible(window):
            found.add(name)
        return True  # go on

    user32.EnumWindows(note, 0)
    return sorted(filter(_may_be_closed, found), key=str.lower)


def _may_be_closed(name):
    try:
        program = find(name)
    except Refused:
        return False
    return bool(program and not program.stays_open)


def close(program):
    """Asks it to close, and raises Refused if it doesn't want to. It is never forced."""
    check_name(program.name)
    if program.name.lower() in OWN_SWITCHES:
        _open(program.target, OWN_SWITCHES[program.name.lower()][0])
    else:
        _ask_to_close(program.processes)


def start(name, target):
    check_name(name)
    if _is_administrator():  # it would be one too
        raise Refused("open it yourself, because Stream Doctor is running as administrator")
    _open(target, OWN_SWITCHES.get(name.lower(), ("", ""))[1])


def _open(target, arguments):
    """The way the Start menu does it, but minimised."""
    ctypes.WinDLL("ole32").CoInitializeEx(None, COINIT_APARTMENTTHREADED)  # Windows may need it for the next step
    path, search_path = PureWindowsPath(target), os.environ["PATH"]
    os.environ["PATH"] = ";".join(folder for folder in search_path.split(";") if not folder.endswith("PySide6"))
    try:  # it gets the same PATH, but our Qt files are none of its business
        os.startfile(target, "open", arguments, str(path.parent) if path.is_absolute() else None, SW_SHOWMINNOACTIVE)
    finally:
        os.environ["PATH"] = search_path


def _look_at(pid):
    """Its Details, or None if it has ended or is another user's."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    handle = wintypes.HANDLE(kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid))
    if not handle:
        return None
    try:
        path, size = ctypes.create_unicode_buffer(LONGEST_PATH), wintypes.DWORD(LONGEST_PATH)
        started, *others = (ctypes.c_uint64() for _ in range(4))
        if not kernel32.QueryFullProcessImageNameW(handle, 0, path, byref(size)):
            return None
        if not kernel32.GetProcessTimes(handle, byref(started), *map(byref, others)):
            return None
        target = path.value
        if "\\WindowsApps\\" in target:  # from the Store, which has its own way to start programs
            store_id, size = ctypes.create_unicode_buffer(LONGEST_STORE_ID), wintypes.UINT(LONGEST_STORE_ID)
            if not kernel32.GetApplicationUserModelId(handle, byref(size), store_id):
                target = f"shell:AppsFolder\\{store_id.value}"
        return Details(pid, started.value, path.value, target)
    finally:
        kernel32.CloseHandle(handle)


def _why_it_stays_open(name, paths):
    if len(paths) > 1:
        return "two different programs have this name"
    if PureWindowsPath(*paths).is_relative_to(os.environ["SystemRoot"]):
        return "it is part of Windows"
    if _is_administrator():
        return "Stream Doctor is running as administrator, so anything it reopens would too"
    if name.lower() == "steam.exe" and _steam_game_is_running():
        return "one of its games is running"
    return ""


def _is_administrator():
    """Whether this app was started with more rights than programs normally have."""
    kind, size = wintypes.DWORD(), wintypes.DWORD()
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    if not advapi32.GetTokenInformation(OWN_TOKEN, TOKEN_ELEVATION_TYPE, byref(kind), 4, byref(size)):
        raise ctypes.WinError(ctypes.get_last_error())
    return kind.value == ELEVATED


def _steam_game_is_running():
    """Steam notes that in two places."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STEAM) as steam:
            if _number(steam, "RunningAppID"):
                return True
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{STEAM}\Apps") as apps:
            for index in range(winreg.QueryInfoKey(apps)[0]):
                with winreg.OpenKey(apps, winreg.EnumKey(apps, index)) as game:
                    if _number(game, "Running"):
                        return True
    except FileNotFoundError:
        pass
    return False


def _number(key, name):
    try:
        return winreg.QueryValueEx(key, name)[0]
    except FileNotFoundError:
        return 0


def _ask_to_close(pids_and_starts):
    """Through the Restart Manager, which installers use to close programs before an update."""
    manager = ctypes.WinDLL("rstrtmgr")
    ours = (UniqueProcess * len(pids_and_starts))(
        *((pid, started & 0xFFFFFFFF, started >> 32) for pid, started in pids_and_starts)
    )
    session, key = wintypes.DWORD(), ctypes.create_unicode_buffer(33)
    _check(manager.RmStartSession(byref(session), 0, key))
    try:
        _check(manager.RmRegisterResources(session, 0, None, len(ours), ours, 0, None))
        affected = (AffectedProcess * len(ours))()
        needed, count, reasons = wintypes.UINT(), wintypes.UINT(len(ours)), wintypes.DWORD()
        _check(manager.RmGetList(session, byref(needed), byref(count), affected, byref(reasons)))
        if {row.process.pid for row in affected[: count.value]} - {pid for pid, _started in pids_and_starts}:
            raise Refused("Windows would close other programs as well")
        if manager.RmShutdown(session, 0, None):  # 0 means: don't force anything
            raise Refused("it didn't close, so close it yourself if you want to")
    finally:
        manager.RmEndSession(session)


def _check(error):
    if error:
        raise ctypes.WinError(error)
