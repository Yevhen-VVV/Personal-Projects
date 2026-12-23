import ctypes
import sys
import unittest
from unittest import mock

from stream_doctor.sources import windows_settings


@unittest.skipUnless(sys.platform == "win32", "asks Windows")
class WindowsSettings(unittest.TestCase):
    """On your real PC these leave the power plan and Game Mode as they are."""

    def test_power_plans(self):
        plans = windows_settings.power_plans()
        plan = windows_settings.power_plan()
        self.assertRegex(plan, "^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")
        self.assertTrue(plans[plan])
        windows_settings.use_power_plan(plan)  # the same one again
        self.assertEqual(windows_settings.power_plan(), plan)

    def test_a_plan_that_is_gone_is_an_error(self):
        powrprof = mock.Mock(PowerSetActiveScheme=mock.Mock(return_value=2))  # Windows' code for "not found"
        with mock.patch.object(ctypes, "WinDLL", lambda _: powrprof), self.assertRaises(FileNotFoundError):
            windows_settings.use_power_plan("99999999-0000-0000-0000-000000000000")

    def test_game_mode_comes_back_as_it_was(self):
        import winreg

        own = r"Software\StreamDoctorTest"
        self.addCleanup(winreg.DeleteKey, winreg.HKEY_CURRENT_USER, own)
        with mock.patch.object(windows_settings, "GAME_BAR", own):
            self.assertIsNone(windows_settings.game_mode())
            for value in (1, 0, 1, None):
                windows_settings.store_game_mode(value)
                self.assertEqual(windows_settings.game_mode(), value)

    def test_nobody_is_signing_out(self):
        self.assertFalse(windows_settings.signing_out())


if __name__ == "__main__":
    unittest.main()
