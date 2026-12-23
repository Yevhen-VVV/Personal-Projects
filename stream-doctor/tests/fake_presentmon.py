"""Stands in for PresentMon.exe: same options, same kind of output, no Windows trace.

The trace is a file that names the process it belongs to. As with the real one, a
new PresentMon takes the trace over, and the old one ends once its trace is gone.
"""

import os
import sys
import time
from pathlib import Path

folder, options = Path(sys.argv[1]), sys.argv[2:]
trace = folder / options[options.index("--session_name") + 1]
with open(folder / "calls.txt", "a", encoding="utf-8") as calls:
    print(*options, file=calls)

if "--terminate_existing_session" in options:
    if not trace.exists():
        sys.exit(7)
    trace.unlink()
    sys.exit(0)

if (folder / "refuse").exists():
    print("error: failed to start trace session: access denied.", file=sys.stderr)
    print("       PresentMon requires either administrative privileges or to be run by a user in the", file=sys.stderr)
    print('       "Performance Log Users" user group.  View the readme for more details.', file=sys.stderr)
    sys.exit(6)
if trace.exists() and "--stop_existing_session" not in options:
    sys.exit(6)


def owner():
    try:
        return trace.read_text()
    except OSError:
        return ""


time.sleep(0.2)  # like the real one, it needs a moment before its trace exists
trace.write_text(str(os.getpid()))
pid = options[options.index("--process_id") + 1]
print("Application,ProcessID,SwapChainAddress,TimeInMs,MsBetweenPresents,MsFlipDelay", flush=True)
frame = 0
while owner() == str(os.getpid()):
    frame += 1
    print(f"game.exe,{pid},0x1,{frame * int(pid) / 10},{int(pid) / 10},NA", flush=True)  # process 100: 10 ms a frame
    time.sleep(0.005)
