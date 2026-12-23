"""Stream Doctor, step 1: what does the NVIDIA driver say about a Discord stream?

Lists every NVENC encoder session once a second (process, codec, size, fps,
latency) and ends with a short RESULT block that answers one question: does
NVML report AV1 when Discord Go Live encodes in AV1 on this card?

    py -m pip install nvidia-ml-py
    py encoder_probe.py              watch for 2 minutes (Ctrl+C ends early)
    py encoder_probe.py 300          watch for 300 seconds

It only reads. Encoder data comes from the NVIDIA driver (NVML). Process names
come from the Windows process list, so Discord itself is never opened.
"""

import ctypes
import sys
import time
from ctypes import wintypes

DISCORD = {"discord.exe", "discordptb.exe", "discordcanary.exe"}
CODECS = {0: "H.264", 1: "HEVC", 2: "AV1", 255: "unknown"}


class ProcessEntry(ctypes.Structure):
    """PROCESSENTRY32W, one row of the Windows process list."""

    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


def process_names():
    """{pid: exe name} from one snapshot, without opening any process."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    for step in (kernel32.Process32FirstW, kernel32.Process32NextW):
        step.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessEntry)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    snapshot = kernel32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if snapshot == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    names = {}
    try:
        entry = ProcessEntry(dwSize=ctypes.sizeof(ProcessEntry))
        more = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            names[entry.th32ProcessID] = entry.szExeFile
            more = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return names


def may_start_traces():
    """(running as administrator, in the Performance Log Users group)."""
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    sid = ctypes.c_void_p()
    member = wintypes.BOOL()
    # By SID, because the group's name is translated on non-English Windows.
    if advapi32.ConvertStringSidToSidW("S-1-5-32-559", ctypes.byref(sid)):
        advapi32.CheckTokenMembership(None, sid, ctypes.byref(member))
        ctypes.WinDLL("kernel32").LocalFree(sid)
    return bool(ctypes.windll.shell32.IsUserAnAdmin()), bool(member)


def encoder_sessions(nvml, gpu):
    """NVML's session list. It can grow between NVML's two calls, so retry."""
    for attempt in range(3):
        try:
            return nvml.nvmlDeviceGetEncoderSessions(gpu)
        except nvml.NVMLError as error:
            if error.value != nvml.NVML_ERROR_INSUFFICIENT_SIZE or attempt == 2:
                raise


def text(value):
    return value.decode() if isinstance(value, bytes) else str(value)


def ask(call, *args):
    """A driver value for the header, or the driver's reason for not giving it."""
    try:
        return text(call(*args))
    except Exception as error:  # an old driver must not stop the probe
        return f"n/a ({error})"


def spread(values):
    return f"{min(values):g}" if min(values) == max(values) else f"{min(values):g} to {max(values):g}"


def main():
    if sys.platform != "win32":
        sys.exit("Run this on the Windows PC that streams.")
    try:
        import pynvml as nvml  # the nvidia-ml-py package installs this module
    except ImportError:
        sys.exit("NVIDIA's library is missing. Run this first:\n  py -m pip install nvidia-ml-py")

    seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    try:
        nvml.nvmlInit()
    except nvml.NVMLError as error:
        sys.exit(f"The NVIDIA driver did not answer: {error}")
    gpus = [nvml.nvmlDeviceGetHandleByIndex(i) for i in range(nvml.nvmlDeviceGetCount())]
    build = sys.getwindowsversion().build
    head = [
        f"Windows {11 if build >= 22000 else 10} (build {build}), Python {sys.version.split()[0]}, "
        f"driver {ask(nvml.nvmlSystemGetDriverVersion)}, NVML {ask(nvml.nvmlSystemGetNVMLVersion)}"
    ]
    for gpu in gpus:
        head.append(
            f"{ask(nvml.nvmlDeviceGetName, gpu)}: free encoder capacity (%)"
            f" H.264 {ask(nvml.nvmlDeviceGetEncoderCapacity, gpu, 0)},"
            f" HEVC {ask(nvml.nvmlDeviceGetEncoderCapacity, gpu, 1)},"
            f" AV1 {ask(nvml.nvmlDeviceGetEncoderCapacity, gpu, 2)}"
        )
    admin, log_user = may_start_traces()
    head.append(
        f"Administrator: {'yes' if admin else 'no'}. Performance Log Users: {'yes' if log_user else 'no'}. "
        f"PresentMon {'can' if admin or log_user else 'can NOT'} run from this window."
    )
    print("\n".join(head))
    print(f"\nWatching for {seconds} seconds. Start Go Live with someone watching. Ctrl+C ends early.\n")

    seen = {}  # (is Discord, name, codec number, size) -> [(fps, latency in ms), ...]
    errors = {}
    most_at_once = busiest = 0
    try:
        for _ in range(seconds):
            now = time.strftime("%H:%M:%S")
            rows = []
            for gpu in gpus:
                try:
                    busiest = max(busiest, nvml.nvmlDeviceGetEncoderUtilization(gpu)[0])
                    rows += encoder_sessions(nvml, gpu)
                except nvml.NVMLError as error:
                    errors[str(error)] = errors.get(str(error), 0) + 1
                    print(f"{now}  NVML: {error}")
            if not rows:
                print(f"{now}  no encoder sessions")
            names = process_names() if rows else {}
            for row in rows:
                name = names.get(row.pid, "(process not found)")
                discord = name.lower() in DISCORD
                size = f"{row.hResolution}x{row.vResolution}"
                latency = row.encodeLatency / 1000  # NVML gives microseconds
                seen.setdefault((discord, name, row.codecType, size), []).append((row.averageFps, latency))
                print(
                    f"{now} {'>' if discord else ' '}{name} pid {row.pid} session {row.sessionId}: "
                    f"{CODECS.get(row.codecType, '?')} (codecType {row.codecType}) {size} "
                    f"{row.averageFps} fps {latency:.1f} ms"
                )
            most_at_once = max(most_at_once, sum(names.get(r.pid, "").lower() in DISCORD for r in rows))
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        nvml.nvmlShutdown()

    print("\n===== RESULT: copy from here =====")
    print("\n".join(head))
    for (_, name, codec, size), samples in sorted(seen.items(), key=lambda item: not item[0][0]):
        print(
            f"{name}: {CODECS.get(codec, '?')} (codecType {codec}) {size}, seen {len(samples)} times, "
            f"{spread([fps for fps, _ in samples])} fps, {spread([round(ms, 1) for _, ms in samples])} ms"
        )
    for error, count in errors.items():
        print(f"NVML error, {count} times: {error}")
    print(f"Discord sessions at the same time: {most_at_once}. Busiest encoder reading: {busiest}%.")
    codecs = {codec for discord, _, codec, _ in seen if discord}
    if 2 in codecs:
        print("AV1: YES, NVML reports codecType 2 (AV1) for Discord.")
    elif codecs:
        print("AV1: NOT SEEN. Discord was encoding, but not in AV1 or not reported as AV1.")
    else:
        print("AV1: UNKNOWN. No Discord encoder session was seen.")
    print("===== to here =====")


if __name__ == "__main__":
    main()
