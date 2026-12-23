import unittest
from unittest import mock

from PySide6.QtWidgets import QDialogButtonBox

from stream_doctor.app import fps_permission
from stream_doctor.app.health_panel import NOTE, NUMBER, WORD
from stream_doctor.app.limits_dialog import exe_names
from stream_doctor.core.limits import DEFAULT_LIMITS
from stream_doctor.core.reading import NEEDS_PERMISSION
from stream_doctor.core.settings import Settings
from stream_doctor.sources.fake import GOOD, OVERLAY, scene
from tests.test_app import AppTest, colour


class HealthPanel(AppTest):
    def row(self, item):
        labels = self.doctor.panel.cells[item]
        return tuple(labels[column].text() for column in (NUMBER, WORD, NOTE))

    def play(self, *sessions, **health):
        """Three readings like that, so that every level has settled."""
        reader = mock.Mock(read=mock.Mock(return_value=scene(*sessions, **health)))
        self.doctor.sampler.reader = reader
        self.seconds(3)

    def test_shows_every_number_with_its_level_and_what_belongs_to_it(self):
        self.open()
        self.play(GOOD, OVERLAY, gpu=99, encoder=80, game_fps=20, game_note="eldenring")
        self.assertEqual(
            {item: self.row(item) for item in self.doctor.panel.cells},
            {
                "gpu": ("99%", "too high", ""),
                "encoder": ("80%", "high", "Discord, NVIDIA Overlay"),
                "vram": ("7.9 GB", "ok", "of 12.0 GB"),
                "cpu": ("36%", "ok", ""),
                "game_fps": ("20", "too low", "eldenring"),
                "upload": ("6.2 Mbit/s", "ok", "of 10 Mbit/s"),
            },
        )

    def test_colours(self):
        self.open().panel.show()
        self.play(GOOD, gpu=99, cpu=85, game_fps=None)
        got = {item: colour(self.doctor.panel.cells[item][WORD]) for item in ("gpu", "cpu", "vram", "game_fps")}
        self.assertEqual(got, {"gpu": "#f85149", "cpu": "#e3b341", "vram": "#3fb950", "game_fps": "#8b949e"})

    def test_starts_without_numbers(self):
        self.open()
        self.assertEqual({self.row(item) for item in self.doctor.panel.cells}, {("–", "", "")})
        self.assertEqual(self.doctor.panel.view.headline.text(), "Starting…")

    def test_shows_the_same_stream_as_the_mini_window(self):
        doctor = self.open("Encoder is overloaded")
        self.seconds(12)
        for part in ("headline", "diagnosis"):
            texts = [getattr(window.view, part).text() for window in (doctor.window, doctor.panel)]
            self.assertEqual(texts[0], texts[1])
            self.assertTrue(texts[0])

    def test_a_long_note_is_cut_and_complete_in_its_tooltip(self):
        self.open()
        name = "A game with a remarkably long file name-Win64-Shipping"
        self.play(GOOD, game_note=name)
        self.assertRegex(self.row("game_fps")[2], "^A game with .*…$")
        self.assertEqual(self.doctor.panel.cells["game_fps"][NOTE].toolTip(), name)

    def test_opens_from_the_menu_even_when_minimised(self):
        panel = self.open().panel
        self.assertFalse(panel.isVisible())
        self.choose("Open the health panel")
        self.assertTrue(panel.isVisible())
        panel.showMinimized()
        self.choose("Open the health panel")
        self.assertFalse(panel.isMinimized())


class LimitsDialog(AppTest):
    def open(self):
        super().open()
        self.choose("Limits…")
        self.dialog = self.doctor.limits

    def values(self):
        return {item: (yellow.value(), red.value()) for item, (yellow, red) in self.dialog.boxes.items()}

    def press(self, button):
        self.dialog.findChild(QDialogButtonBox).button(button).click()

    def test_new_limits_count_at_once_and_are_saved(self):
        self.open()
        self.assertEqual(self.values(), DEFAULT_LIMITS)
        self.dialog.boxes["gpu"][0].setValue(60)
        self.dialog.boxes["gpu"][1].setValue(70)
        self.dialog.upload_speed.setValue(40)
        self.dialog.windowed_games.setText("Minecraft, osu!.exe")
        self.press(QDialogButtonBox.StandardButton.Save)
        wanted = DEFAULT_LIMITS | {"gpu": (60, 70)}
        saved = Settings(limits=wanted, upload_speed=40, windowed_games=("minecraft.exe", "osu!.exe"))
        self.assertEqual(Settings.load(self.file), saved)
        self.assertFalse(self.dialog.isVisible())
        self.seconds(3)
        self.assertEqual(self.doctor.panel.cells["gpu"][WORD].text(), "too high")  # 72% of the graphics card

    def test_cancel_changes_nothing(self):
        self.open()
        self.dialog.boxes["gpu"][0].setValue(60)
        self.dialog.upload_speed.setValue(40)
        self.press(QDialogButtonBox.StandardButton.Cancel)
        self.assertFalse(self.file.exists())
        self.assertEqual(self.doctor.settings, Settings())
        self.choose("Limits…")
        self.assertEqual((self.values(), self.dialog.upload_speed.value()), (DEFAULT_LIMITS, 0))

    def test_red_always_stays_beyond_yellow(self):
        self.open()
        self.choose("Limits…")  # again, with the same numbers
        for item, (yellow, red) in self.dialog.boxes.items():
            rises = DEFAULT_LIMITS[item][0] < DEFAULT_LIMITS[item][1]
            smaller, larger = (yellow, red) if rises else (red, yellow)
            before = larger.value()
            smaller.setValue(1000)
            self.assertEqual((smaller.value(), larger.value()), (before - 1, before), item)
            larger.setValue(1)
            self.assertEqual(larger.value(), smaller.value() + 1, item)
            larger.setValue(1000)
            smaller.setValue(1000)
            highest = 1000 if item == "game_fps" else 100
            self.assertEqual((smaller.value(), larger.value()), (highest - 1, highest), item)

    def test_shows_any_saved_limits(self):
        self.open()
        for low, high in ((1, 2), (99, 100), (50, 60), (1, 100)):
            limits = dict.fromkeys(DEFAULT_LIMITS, (low, high)) | {"game_fps": (high * 10, low)}
            self.dialog.load(Settings(limits=limits))
            self.assertEqual(self.values(), limits)
            self.dialog.defaults.click()
            self.assertEqual(self.values(), DEFAULT_LIMITS)

    def test_opens_from_the_health_panel_too(self):
        self.open()
        self.dialog.close()
        self.doctor.panel.limits.click()
        self.assertTrue(self.dialog.isVisible())

    def test_a_speed_that_is_not_set_stays_that_way(self):
        self.open()
        self.assertEqual(self.dialog.upload_speed.text(), "not set")
        self.press(QDialogButtonBox.StandardButton.Save)
        self.assertEqual(Settings.load(self.file), Settings())

    def test_names_of_games(self):
        self.assertEqual(exe_names(" Minecraft.exe,osu!, ,.exe,"), ("minecraft.exe", "osu!.exe"))
        self.assertEqual(exe_names(""), ())


class FpsPermission(AppTest):
    """The question before Windows is changed, and the way back. Nothing is really changed here."""

    def setUp(self):
        super().setUp()
        self.answer = "Add me to the group"
        self.asked, self.told = [], []
        self.change = mock.Mock(return_value="")

        def answer(box):
            self.assertEqual(box.defaultButton().text().replace("&", ""), "Cancel")
            self.asked.append(f"{box.text()} {box.informativeText()}")
            next(button for button in box.buttons() if button.text().replace("&", "") == self.answer).click()

        def tell(_parent, _title, text):
            self.told.append(text)

        for patch in (
            mock.patch.object(fps_permission.permission, "account", lambda: ("player", "S-1-5-21-1-2-3-1001")),
            mock.patch.object(fps_permission.permission, "change_membership", self.change),
            mock.patch.multiple(fps_permission.QMessageBox, exec=answer, information=tell, warning=tell),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.open()

    def undo_is_offered(self):
        return self.doctor.undo_fps.isVisible()

    def test_button_is_only_there_when_it_is_needed(self):
        button = self.doctor.panel.allow_fps
        for note, needed in ((NEEDS_PERMISSION, True), ("no full-screen game", False), ("game", False)):
            self.doctor.sampler.reader = mock.Mock(read=lambda note=note: scene(GOOD, game_fps=None, game_note=note))
            self.seconds(1)
            self.assertEqual(not button.isHidden(), needed, note)

    def test_asks_first_and_then_remembers_what_it_did(self):
        self.assertFalse(self.undo_is_offered())
        self.doctor.panel.allow_fps.click()
        self.assertIn("PowerShell adds player to that group", self.asked[0])
        self.assertIn("take it back at any time", self.asked[0])
        self.change.assert_called_once_with(True, "S-1-5-21-1-2-3-1001", mock.ANY)
        self.assertIn("Sign out of Windows and in again", self.told[0])
        self.assertTrue(Settings.load(self.file).fps_permission_added)
        self.assertTrue(self.undo_is_offered())

    def test_a_no_changes_nothing(self):
        self.answer = "Cancel"
        self.doctor.panel.allow_fps.click()
        self.assertEqual(len(self.asked), 1)
        self.change.assert_not_called()
        self.assertFalse(self.file.exists())
        self.assertFalse(self.undo_is_offered())

    def test_a_no_to_windows_changes_nothing_either(self):
        self.change.return_value = "You declined, so nothing changed."
        self.doctor.panel.allow_fps.click()
        self.assertIn("You declined, so nothing changed.", self.told[0])
        self.assertEqual(Settings.load(self.file), Settings())
        self.assertFalse(self.undo_is_offered())

    def test_the_way_back_is_saved_before_anything_changes(self):
        """The app, or Windows, may end at any point after that."""
        saved = []
        self.change.side_effect = lambda *_: saved.append(Settings.load(self.file).fps_permission_added) or ""
        self.doctor.panel.allow_fps.click()
        self.assertEqual(saved, [True])

    def test_the_way_back_is_offered_when_the_outcome_is_unknown(self):
        self.change.return_value = fps_permission.permission.STILL_WORKING
        self.doctor.panel.allow_fps.click()
        self.assertTrue(Settings.load(self.file).fps_permission_added)
        self.assertTrue(self.undo_is_offered())

    def test_one_click_takes_it_back(self):
        self.doctor.panel.allow_fps.click()
        self.choose("Take back the game fps permission")
        self.assertEqual(self.change.call_args.args[:2], (False, "S-1-5-21-1-2-3-1001"))
        self.assertTrue(self.doctor.panel.isVisible())
        self.assertFalse(Settings.load(self.file).fps_permission_added)
        self.assertFalse(self.undo_is_offered())

    def test_the_way_back_stays_until_it_worked(self):
        self.doctor.panel.allow_fps.click()
        self.change.return_value = "Windows refused the change (code 1)."
        self.choose("Take back the game fps permission")
        self.assertEqual(self.told[-1], "Windows refused the change (code 1).")
        self.assertTrue(Settings.load(self.file).fps_permission_added)
        self.assertTrue(self.undo_is_offered())


if __name__ == "__main__":
    unittest.main()
