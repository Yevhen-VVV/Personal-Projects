"""The project's hard rules, checked against the source: nothing may reach into Discord."""

import re
import unittest
from pathlib import Path

from stream_doctor.sources.presentmon import FOLLOW

SOURCE = Path(__file__).parent.parent / "stream_doctor"
BANNED = {
    "opens or changes another process": r"OpenProcess|OpenThread|ReadProcessMemory|WriteProcessMemory|VirtualAllocEx"
    r"|CreateRemoteThread|SetWindowsHook|DebugActiveProcess|DuplicateHandle|NtOpenProcess|NtSuspendProcess",
    "psutil opens every process it lists": r"psutil",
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

    def test_presentmon_follows_one_process_and_no_input(self):
        """Without --process_id it would open every program that draws, Discord included."""
        source = (SOURCE / "sources" / "presentmon.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("subprocess.Popen("), 1)
        self.assertIn('[*self._program, "--process_id", str(pid), *FOLLOW]', source)
        self.assertIn("--no_track_input", FOLLOW)


if __name__ == "__main__":
    unittest.main()
