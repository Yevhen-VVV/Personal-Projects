"""The window with everything the app measures."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from stream_doctor.app.look import STYLE, restyle
from stream_doctor.app.stream_view import StreamView
from stream_doctor.core import wording
from stream_doctor.core.limits import Level
from stream_doctor.core.reading import NEEDS_PERMISSION
from stream_doctor.core.sampler import Snapshot
from stream_doctor.core.stream_mode import BUSY, Status

NAME, NUMBER, DOT, WORD, NOTE = range(5)  # columns
WIDTHS = {NAME: 110, NUMBER: 84, DOT: 14, WORD: 62, NOTE: 200}


class HealthPanel(QWidget):
    limits_wanted = Signal()
    fps_wanted = Signal()
    stream_mode_wanted = Signal()  # on or off

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stream Doctor")
        self.setStyleSheet(STYLE)

        rows = QGridLayout()
        rows.setHorizontalSpacing(6)
        rows.setVerticalSpacing(5)
        self.cells = {item: _add_row(rows, name) for item, name in wording.ITEM_NAMES.items()}  # item: its labels
        self.stream_mode = _add_row(rows, "Stream mode")

        self.allow_fps = QPushButton("Allow game fps…")
        self.allow_fps.clicked.connect(self.fps_wanted)
        self.switch = QPushButton()
        self.switch.clicked.connect(self.stream_mode_wanted)
        self.limits = QPushButton("Limits…")
        self.limits.clicked.connect(self.limits_wanted)
        buttons = QHBoxLayout()
        buttons.addWidget(self.allow_fps)
        buttons.addStretch()
        buttons.addWidget(self.switch)
        buttons.addWidget(self.limits)

        self.view = StreamView()
        line = QFrame(objectName="line")
        line.setFixedHeight(1)
        self.card = QFrame(objectName="card")
        inside = QVBoxLayout(self.card)
        inside.setContentsMargins(16, 12, 16, 12)
        inside.setSpacing(10)
        inside.addWidget(self.view)
        inside.addWidget(line)
        inside.addLayout(rows)
        inside.addLayout(buttons)
        outside = QVBoxLayout(self)
        outside.setContentsMargins(0, 0, 0, 0)
        outside.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)
        outside.addWidget(self.card)
        self.view.settle_size()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFocus()  # else the first button opens with a focus ring
        self.show_snapshot(None)
        self.show_stream_mode(Status())

    def show_snapshot(self, snapshot):
        restyle(self.card, "state", wording.state(snapshot))
        self.view.show_snapshot(snapshot)
        snapshot = snapshot or Snapshot(0)
        numbers, notes = wording.health_values(snapshot.health), wording.health_notes(snapshot)
        for item, labels in self.cells.items():
            level = snapshot.levels.get(item, Level.NO_DATA)
            labels[NUMBER].setText(numbers[item])
            _fill_row(labels, wording.level_word(item, level), level, notes.get(item, ""))
        self.allow_fps.setVisible(snapshot.health.game_note == NEEDS_PERMISSION)

    def show_stream_mode(self, status):
        _fill_row(self.stream_mode, *wording.stream_mode_row(status))
        self.switch.setText(wording.stream_mode_switch(status))
        self.switch.setEnabled(status.state != BUSY)


def _add_row(grid, name):
    labels = [QLabel(text, textFormat=Qt.TextFormat.PlainText) for text in (name, "", "●", "", "")]
    row = grid.rowCount()
    for column, label in enumerate(labels):
        label.setFixedWidth(WIDTHS[column])
        grid.addWidget(label, row, column)
    labels[NUMBER].setProperty("role", "number")
    labels[NOTE].setProperty("role", "caption")
    return labels


def _fill_row(labels, word, level, note):
    labels[WORD].setText(word)
    labels[NOTE].setText(labels[NOTE].fontMetrics().elidedText(note, Qt.TextElideMode.ElideRight, WIDTHS[NOTE]))
    labels[NOTE].setToolTip(note)
    for column in (DOT, WORD):
        restyle(labels[column], "level", level.name)
