"""Shows what stream mode would change right now, and asks before it does."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from stream_doctor.core.stream_mode import Refused, check_name, exe_name, short

TITLE = "Stream Doctor: stream mode"
PRETEND = "FAKE DATA: this is a pretend PC. Nothing on yours changes."
CLOSING = "They are only asked to close. One with unsaved work may ask you first, or stay open."
WAY_BACK = """\
Everything goes back when you turn stream mode off, quit Stream Doctor or sign out of Windows. \
After a crash, it goes back the next time you start Stream Doctor."""
ASK_NAME = "Name of its exe file, for example spotify.exe.\nTask Manager shows it on the Details page."
LIST_HEIGHT = 130  # four programs in the style of Windows 11
EXE = Qt.ItemDataRole.UserRole
TICKED, NOT_TICKED = Qt.CheckState.Checked, Qt.CheckState.Unchecked


class StreamModeDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(TITLE)
        self._mode = None  # the StreamMode it asks for

        self.pretend = QLabel(PRETEND)
        self.high_performance = QCheckBox()
        self.game_mode = QCheckBox()
        self.programs = QListWidget(wordWrap=True)
        self.programs.setAccessibleName("Programs to close")
        self.programs.setFixedHeight(LIST_HEIGHT)
        self.add = QPushButton("Add")
        self.add.setMenu(QMenu(self.add))
        self.add.menu().aboutToShow.connect(self._list_programs)
        self.remove = QPushButton("Remove")
        self.remove.clicked.connect(lambda: self.programs.takeItem(self.programs.currentRow()))
        self.programs.currentRowChanged.connect(lambda row: self.remove.setEnabled(row >= 0))
        beside = QVBoxLayout()
        for button in (self.add, self.remove):
            button.setAutoDefault(False)  # so that Enter always means Turn on
            beside.addWidget(button)
        beside.addStretch()
        middle = QHBoxLayout()
        middle.addWidget(self.programs)
        middle.addLayout(beside)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.turn_on = buttons.addButton("Turn on", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        column = QVBoxLayout(self)
        column.setSpacing(10)
        column.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)
        for part in (self.pretend, QLabel("Turn these on while you stream:"), self.high_performance, self.game_mode):
            column.addWidget(part)
        column.addWidget(QLabel("Close these programs, and open them again afterwards:"))
        column.addLayout(middle)
        for text in (CLOSING, WAY_BACK):
            column.addWidget(QLabel(text, wordWrap=True))
        column.addWidget(buttons)

    def load(self, settings, mode, pretend):
        self._mode = mode
        self.pretend.setVisible(pretend)
        possible, note = mode.look_at_power_plan()
        self.high_performance.setText(f"High performance power plan ({note})")
        self.high_performance.setEnabled(possible)
        self.high_performance.setChecked(possible and settings.high_performance)
        self.game_mode.setText(f"Game Mode ({mode.look_at_game_mode()})")
        self.game_mode.setChecked(settings.game_mode)
        self.programs.clear()
        for name, ticked in settings.close_programs.items():
            self._add_row(name, ticked)
        self.remove.setEnabled(False)
        self.turn_on.setFocus()

    def store(self, settings):
        settings.high_performance = self.high_performance.isChecked()
        settings.game_mode = self.game_mode.isChecked()
        settings.close_programs = {row.data(EXE): row.checkState() == TICKED for row in self._rows()}

    def _rows(self):
        return [self.programs.item(number) for number in range(self.programs.count())]

    def _add_row(self, name, ticked):
        row = QListWidgetItem(f"{short(name)} ({self._mode.look_at_program(name)})")
        row.setData(EXE, name)
        row.setCheckState(TICKED if ticked else NOT_TICKED)
        self.programs.addItem(row)
        return row

    def _list_programs(self):
        menu = self.add.menu()
        menu.clear()
        listed = {row.data(EXE).lower() for row in self._rows()}
        for name in self._mode.programs_with_windows():
            if name.lower() not in listed:
                menu.addAction(short(name), lambda name=name: self.add_program(name))
        menu.addSeparator()
        menu.addAction("Another program…", self._ask_for_name)

    def _ask_for_name(self):
        text, agreed = QInputDialog.getText(self, TITLE, ASK_NAME)
        if agreed and exe_name(text):
            self.add_program(exe_name(text))

    def add_program(self, name):
        try:
            check_name(name)
        except Refused as why:
            QMessageBox.information(self, TITLE, f"{short(name)} stays open: {why}.")
            return
        row = next((row for row in self._rows() if row.data(EXE).lower() == name.lower()), None) or self._add_row(name, True)
        row.setCheckState(TICKED)
        self.programs.setCurrentItem(row)
