"""CPU load, upload and the window in front, from Windows. No other program is opened for this."""

import ctypes
import time
from ctypes import byref, wintypes

from stream_doctor.core.game import Window
from stream_doctor.core.reading import is_discord

GWL_STYLE = -16
WS_CAPTION = 0x00C00000  # has a title bar
MONITOR_DEFAULTTONEAREST = 2
PHYSICAL, FILTER = 1, 2  # flags of a network adapter
ROUGHLY = 2  # pixels


class AdapterRow(ctypes.Structure):
    """MIB_IF_ROW2, with everything this app doesn't need left as blocks of bytes."""

    _fields_ = [
        ("luid", ctypes.c_uint64),  # the adapter's own number
        ("_names", ctypes.c_byte * 1144),
        ("flags", ctypes.c_uint8),
        ("_state", ctypes.c_byte * 127),
        ("sent", ctypes.c_uint64),  # bytes
        ("_other_counters", ctypes.c_byte * 64),
    ]


class MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


class PcReader:
    def __init__(self):
        self._before = None

    def read(self):
        """(CPU %, upload in Mbit/s) since the last call, so the first call has no answer yet."""
        now = time.perf_counter(), cpu_times(), bytes_sent()
        before, self._before = self._before, now
        return rates(before, now) if before else (None, None)


def rates(before, now):
    (time_before, (idle_before, all_before), sent_before), (time_now, (idle_now, all_now), sent_now) = before, now
    cpu = 100 * (1 - (idle_now - idle_before) / (all_now - all_before)) if all_now > all_before else None
    # Adapter by adapter, because one that was just plugged in or reset would look like a huge upload.
    sent = sum(max(0, sent_now[luid] - sent_before[luid]) for luid in sent_now.keys() & sent_before.keys())
    return cpu, sent * 8 / 1e6 / (time_now - time_before)


def cpu_times():
    """(idle, all) processor time since Windows started, added up over all cores."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    idle, kernel, user = ctypes.c_uint64(), ctypes.c_uint64(), ctypes.c_uint64()
    if not kernel32.GetSystemTimes(byref(idle), byref(kernel), byref(user)):
        raise ctypes.WinError(ctypes.get_last_error())
    return idle.value, kernel.value + user.value  # Windows counts idle time as kernel time


def bytes_sent():
    """{adapter: bytes}, for physical adapters only. A VPN's adapter would count the same data twice."""
    iphlpapi = ctypes.WinDLL("iphlpapi")
    table = ctypes.c_void_p()
    error = iphlpapi.GetIfTable2(byref(table))
    if error:
        raise ctypes.WinError(error)
    try:
        count = wintypes.ULONG.from_address(table.value).value
        rows = (AdapterRow * count).from_address(table.value + 8)
        return {row.luid: row.sent for row in rows if row.flags & (PHYSICAL | FILTER) == PHYSICAL}
    finally:
        iphlpapi.FreeMibTable(table)


def window_in_front(names):
    """The window you are using, or None. Nothing more is asked about Discord's, or one of an unknown program."""
    user32 = ctypes.WinDLL("user32")
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.MonitorFromWindow.restype = wintypes.HMONITOR
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MonitorInfo)]

    window = user32.GetForegroundWindow()
    pid = wintypes.DWORD()
    if not window or not user32.GetWindowThreadProcessId(window, byref(pid)):
        return None
    app = names.get(pid.value)
    if app is None or is_discord(app):
        return None

    place, monitor = wintypes.RECT(), MonitorInfo(cbSize=ctypes.sizeof(MonitorInfo))
    full_screen = (
        user32.GetWindowLongW(window, GWL_STYLE) & WS_CAPTION != WS_CAPTION
        and user32.GetWindowRect(window, byref(place))
        and user32.GetMonitorInfoW(user32.MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST), byref(monitor))
        and covers(place, monitor.rcMonitor)
    )
    return Window(pid.value, app, bool(full_screen))


def covers(window, monitor):
    return (
        window.left <= monitor.left + ROUGHLY
        and window.top <= monitor.top + ROUGHLY
        and window.right >= monitor.right - ROUGHLY
        and window.bottom >= monitor.bottom - ROUGHLY
    )
