"""The Windows settings that stream mode changes: the power plan and Game Mode."""

import ctypes
import sys
import uuid
from ctypes import byref, wintypes

if sys.platform == "win32":
    import winreg

ACCESS_SCHEME = 16  # list power plans
GAME_BAR, GAME_MODE = r"Software\Microsoft\GameBar", "AutoGameModeEnabled"
SM_SHUTTINGDOWN = 0x2000

Guid = ctypes.c_ubyte * 16


def power_plan():
    """The id of the power plan in use."""
    plan = ctypes.POINTER(Guid)()
    _check(ctypes.WinDLL("powrprof").PowerGetActiveScheme(None, byref(plan)))
    try:
        return _text(plan.contents)
    finally:
        ctypes.WinDLL("kernel32").LocalFree(plan)


def power_plans():
    """{id: name in your language} of every power plan this PC has."""
    powrprof = ctypes.WinDLL("powrprof")
    plans = {}
    plan, size = Guid(), wintypes.DWORD(ctypes.sizeof(Guid))
    while not powrprof.PowerEnumerate(None, None, None, ACCESS_SCHEME, len(plans), byref(plan), byref(size)):
        name = ctypes.create_unicode_buffer(200)
        powrprof.PowerReadFriendlyName(None, byref(plan), None, None, name, byref(wintypes.DWORD(ctypes.sizeof(name))))
        plans[_text(plan)] = name.value
    return plans


def use_power_plan(plan):
    _check(ctypes.WinDLL("powrprof").PowerSetActiveScheme(None, Guid(*uuid.UUID(plan).bytes_le)))


def game_mode():
    """1 for on, 0 for off, or None if Windows has no such value yet."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, GAME_BAR) as key:
            return winreg.QueryValueEx(key, GAME_MODE)[0]
    except FileNotFoundError:
        return None


def store_game_mode(value):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, GAME_BAR) as key:
        if value is None:
            winreg.DeleteValue(key, GAME_MODE)
        else:
            winreg.SetValueEx(key, GAME_MODE, 0, winreg.REG_DWORD, value)


def signing_out():
    """Also while Windows shuts down or restarts."""
    return bool(ctypes.WinDLL("user32").GetSystemMetrics(SM_SHUTTINGDOWN))


def _text(guid):
    return str(uuid.UUID(bytes_le=bytes(guid)))


def _check(error):
    if error:
        raise ctypes.WinError(error)
