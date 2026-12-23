"""The project's hard rules, checked against the source: nothing may reach into Discord."""

import re
import unittest
from pathlib import Path

SOURCE = Path(__file__).parent.parent / "stream_doctor"
BANNED = {
    "opens or changes another process": r"OpenProcess|OpenThread|ReadProcessMemory|WriteProcessMemory|VirtualAllocEx"
    r"|CreateRemoteThread|SetWindowsHook|DebugActiveProcess|DuplicateHandle|NtOpenProcess|NtSuspendProcess",
    "psutil calls that open or look into every process": r"process_iter|cmdline|\.environ\(|\.cwd\(|memory_maps"
    r"|open_files|net_connections",
    "Discord's files or servers": r"discord[\\/]|Local Storage|leveldb|discord(app)?\.(com|gg|media)",
    "network traffic": r"\bpcap|scapy|pydivert|WinDivert|SOCK_RAW",
}


class HardRules(unittest.TestCase):
    def test_source_uses_nothing_banned(self):
        files = sorted(SOURCE.rglob("*.py"))
        self.assertGreater(len(files), 8)
        for file in files:
            for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
                for reason, pattern in BANNED.items():
                    self.assertIsNone(
                        re.search(pattern, line, re.IGNORECASE), f"{file.name}:{number} {reason}: {line.strip()}"
                    )


if __name__ == "__main__":
    unittest.main()
