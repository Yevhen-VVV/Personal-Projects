"""The Windows permission that measuring a game's fps needs, and how to take it back.

Windows lets two groups follow the frames a game draws: administrators and "Performance
Log Users". Nothing changes until you ask for it.
"""

import ctypes
import os
import re
from ctypes import byref, wintypes

PERFORMANCE_LOG_USERS = "S-1-5-32-559"  # the same on every PC, while the name depends on the language
# The two groups' numbers for CreateWellKnownSid
WIN_BUILTIN_ADMINISTRATORS, WIN_BUILTIN_PERF_LOGGING_USERS = 26, 58
MAX_SID_SIZE = 68
OWN_TOKEN, TOKEN_USER = wintypes.HANDLE(-4), 1  # this app's own rights, and the part that says whose they are

SEE_MASK_NOCLOSEPROCESS = 0x40
SEE_MASK_NOASYNC = 0x100
SW_HIDE = 0
ERROR_CANCELLED = 1223
STILL_ACTIVE = 259
TIMEOUT = 30_000  # ms
STILL_WORKING = "PowerShell hasn't finished yet, so the change may still go through."


class ShellExecuteInfo(ctypes.Structure):
    """SHELLEXECUTEINFOW"""

    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("fMask", wintypes.ULONG),
        ("hwnd", wintypes.HWND),
        ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR),
        ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE),
        ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR),
        ("hkeyClass", wintypes.HKEY),
        ("dwHotKey", wintypes.DWORD),
        ("hIcon", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    ]


def allowed():
    """Whether PresentMon may run. Windows settles that when you sign in, not when the group changes."""
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    for group in (WIN_BUILTIN_PERF_LOGGING_USERS, WIN_BUILTIN_ADMINISTRATORS):
        sid, size = ctypes.create_string_buffer(MAX_SID_SIZE), wintypes.DWORD(MAX_SID_SIZE)
        member = wintypes.BOOL()
        if not advapi32.CreateWellKnownSid(group, None, sid, byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        if not advapi32.CheckTokenMembership(None, sid, byref(member)):
            raise ctypes.WinError(ctypes.get_last_error())
        if member:
            return True
    return False


def account():
    """(name, security id) of whoever is signed in."""
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    user, size = (ctypes.c_void_p * 16)(), wintypes.DWORD()  # starts with a pointer to the id
    text = wintypes.LPWSTR()
    if not advapi32.GetTokenInformation(OWN_TOKEN, TOKEN_USER, user, ctypes.sizeof(user), byref(size)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not advapi32.ConvertSidToStringSidW(ctypes.c_void_p(user[0]), byref(text)):
        raise ctypes.WinError(ctypes.get_last_error())
    sid = text.value
    ctypes.WinDLL("kernel32").LocalFree(text)
    return os.getlogin(), sid


def change_membership(add, sid, window):
    """Puts the account in the group or takes it out. Windows asks for administrator approval first.

    Returns "" when that worked, else why not.
    """
    if not re.fullmatch(r"S(-\d+)+", sid):  # it goes into a command with administrator rights
        return "Windows didn't tell which account this is."
    job = ShellExecuteInfo(
        cbSize=ctypes.sizeof(ShellExecuteInfo),
        fMask=SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NOASYNC,
        hwnd=window,
        lpVerb="runas",  # makes Windows ask
        lpFile=f"{_system_folder()}\\WindowsPowerShell\\v1.0\\powershell.exe",
        lpParameters=f"-NoProfile -NonInteractive -Command {_add(sid) if add else _remove(sid)}",
        nShow=SW_HIDE,
    )
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    if not ctypes.WinDLL("shell32", use_last_error=True).ShellExecuteExW(byref(job)):
        error = ctypes.get_last_error()
        return "You declined, so nothing changed." if error == ERROR_CANCELLED else str(ctypes.WinError(error))
    code = wintypes.DWORD()
    kernel32.WaitForSingleObject(job.hProcess, TIMEOUT)
    kernel32.GetExitCodeProcess(job.hProcess, byref(code))
    kernel32.CloseHandle(job.hProcess)
    if code.value == STILL_ACTIVE:
        return STILL_WORKING
    return f"Windows refused the change (code {code.value})." if code.value else ""


def _add(sid):
    return f"Add-LocalGroupMember -SID {PERFORMANCE_LOG_USERS} -Member {sid}"


def _remove(sid):
    """Also counts as done if you have taken the account out by hand already."""
    return (
        f"try {{ Remove-LocalGroupMember -SID {PERFORMANCE_LOG_USERS} -Member {sid} -ErrorAction Stop }} "
        "catch { if ($_.FullyQualifiedErrorId -notlike 'MemberNotFound*') { exit 1 } }; exit 0"
    )


def _system_folder():
    folder = ctypes.create_unicode_buffer(260)
    ctypes.WinDLL("kernel32").GetSystemDirectoryW(folder, len(folder))
    return folder.value
