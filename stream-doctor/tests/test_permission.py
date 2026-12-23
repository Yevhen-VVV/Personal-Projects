import ctypes
import subprocess
import sys
import unittest
from unittest import mock

from stream_doctor.sources import permission

ME = "S-1-5-21-1111111111-2222222222-3333333333-1001"


class ChangingTheGroup(unittest.TestCase):
    """What is handed to Windows. A made-up Windows takes it and changes nothing."""

    def setUp(self):
        self.jobs = []
        self.starts, self.last_error, self.exit_code = True, 0, 0

        def start(pointer):
            job = pointer._obj
            self.jobs.append({name: getattr(job, name) for name in ("lpVerb", "lpFile", "lpParameters", "nShow", "hwnd")})
            return self.starts

        def folder(buffer, _size):
            buffer.value = "C:\\Windows\\system32"

        def exit_code(_process, code):
            code._obj.value = self.exit_code

        windows = mock.Mock(ShellExecuteExW=start, GetSystemDirectoryW=folder, GetExitCodeProcess=exit_code)
        patch = mock.patch.multiple(
            ctypes,
            create=True,
            WinDLL=lambda name, use_last_error=False: windows,
            get_last_error=lambda: self.last_error,
            WinError=lambda code: OSError(code, "from Windows"),
        )
        patch.start()
        self.addCleanup(patch.stop)

    def test_the_exact_command(self):
        self.assertEqual(permission.change_membership(True, ME, 77), "")
        self.assertEqual(permission.change_membership(False, ME, 77), "")
        add = f"Add-LocalGroupMember -SID S-1-5-32-559 -Member {ME}"
        remove = (
            f"try {{ Remove-LocalGroupMember -SID S-1-5-32-559 -Member {ME} -ErrorAction Stop }} "
            "catch { if ($_.FullyQualifiedErrorId -notlike 'MemberNotFound*') { exit 1 } }; exit 0"
        )
        for job, command in zip(self.jobs, (add, remove), strict=True):
            self.assertEqual(job["lpFile"], "C:\\Windows\\system32\\WindowsPowerShell\\v1.0\\powershell.exe")
            self.assertEqual(job["lpParameters"], f"-NoProfile -NonInteractive -Command {command}")
            self.assertEqual((job["lpVerb"], job["hwnd"]), ("runas", 77))

    def test_nothing_but_an_account_id_gets_into_the_command(self):
        for odd in ("", "player", f"{ME}; calc", f"{ME}\n", f"{ME} -Group x", "S-1-5-21-x", "S-"):
            self.assertEqual(permission.change_membership(True, odd, 0), "Windows didn't tell which account this is.", odd)
        self.assertEqual(self.jobs, [])

    def test_your_no(self):
        self.starts, self.last_error = False, 1223
        self.assertEqual(permission.change_membership(True, ME, 0), "You declined, so nothing changed.")

    def test_other_errors(self):
        self.starts, self.last_error = False, 2
        self.assertIn("from Windows", permission.change_membership(True, ME, 0))
        self.starts, self.exit_code = True, 1
        self.assertEqual(permission.change_membership(True, ME, 0), "Windows refused the change (code 1).")
        self.exit_code = 259  # what Windows says of a program that is still running
        self.assertEqual(permission.change_membership(True, ME, 0), permission.STILL_WORKING)


@unittest.skipUnless(sys.platform == "win32", "asks Windows")
class Windows(unittest.TestCase):
    def test_layout_matches_windows_header_files(self):
        # Printed by a C program that includes shellapi.h, 64-bit.
        self.assertEqual(ctypes.sizeof(permission.ShellExecuteInfo), 112)
        self.assertEqual(permission.ShellExecuteInfo.hProcess.offset, 104)

    def test_who_is_signed_in(self):
        name, sid = permission.account()
        self.assertTrue(name)
        self.assertRegex(sid, r"^S-1(-\d+)+$")
        whoami = subprocess.run(["whoami", "/user"], stdin=subprocess.DEVNULL, capture_output=True)
        self.assertIn(sid.encode(), whoami.stdout)

    def test_whether_presentmon_may_run(self):
        """Compared with the groups whoami.exe lists as switched on."""
        answer = subprocess.run(["whoami", "/groups", "/fo", "csv", "/nh"], capture_output=True, text=True, encoding="oem")
        rows = [row for row in answer.stdout.splitlines() if '"S-1-5-32-559"' in row or '"S-1-5-32-544"' in row]
        if answer.returncode or not answer.stdout:
            self.skipTest("this Windows has no whoami /groups")
        self.assertIsInstance(permission.allowed(), bool)
        if not rows:
            self.assertFalse(permission.allowed())


if __name__ == "__main__":
    unittest.main()
