import unittest

from stream_doctor.core.game import NOT_GAMES, GameFinder, Window

GAME = Window(10, "eldenring.exe", True)
RUNNING = {10: "eldenring.exe", 20: "chrome.exe", 30: "Minecraft.exe"}


class Finding(unittest.TestCase):
    def setUp(self):
        self.finder = GameFinder()

    def find(self, window, names=RUNNING, windowed=()):
        game = self.finder.update(window, names, windowed)
        return game and game.app

    def test_a_full_screen_program_is_the_game(self):
        self.assertEqual(self.find(GAME), "eldenring.exe")

    def test_other_windows_are_not(self):
        self.assertIsNone(self.find(None))
        self.assertIsNone(self.find(Window(30, "Minecraft.exe", False)))
        self.assertIsNone(self.find(Window(20, "Chrome.exe", True)))

    def test_a_windowed_game_counts_once_you_list_it(self):
        self.assertEqual(self.find(Window(30, "Minecraft.exe", False), windowed=("minecraft.exe",)), "Minecraft.exe")

    def test_it_stays_the_game_while_you_look_at_something_else(self):
        self.find(GAME)
        self.assertEqual(self.find(Window(20, "chrome.exe", True)), "eldenring.exe")
        self.assertEqual(self.find(None), "eldenring.exe")

    def test_until_it_is_closed(self):
        self.find(GAME)
        self.assertIsNone(self.find(None, names={20: "chrome.exe"}))

    def test_or_its_number_went_to_another_program(self):
        self.find(GAME)
        self.assertIsNone(self.find(None, names={10: "Discord.exe"}))

    def test_or_you_start_another_one(self):
        self.find(GAME)
        self.assertEqual(self.find(Window(40, "hades2.exe", True)), "hades2.exe")

    def test_the_list_is_in_lower_case(self):
        self.assertEqual([name for name in NOT_GAMES if name != name.lower() or not name.endswith(".exe")], [])


if __name__ == "__main__":
    unittest.main()
