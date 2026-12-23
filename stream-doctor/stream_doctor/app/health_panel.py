"""The window with everything the app measures."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from stream_doctor.app.look import STYLE, restyle
from stream_doctor.app.stream_view import StreamView
from stream_doctor.core import wording
from stream_doctor.core.limits import Level
from stream_doctor.core.reading import NEEDS_PERMISSION
from stream_doctor.core.sampler import Snapshot

NAME, NUMBER, DOT, WORD, NOTE = range(5)  # columns
WIDTHS = {NAME: 110, NUMBER: 84, DOT: 14, WORD: 62, NOTE: 200}


class HealthPanel(QWidget):
    limits_wanted = Signal()
    fps_wanted = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stream Doctor")
        self.setStyleSheet(STYLE)

        rows = QGridLayout()
        rows.setHorizontalSpacing(6)
        rows.setVerticalSpacing(5)
        self.cells = {}  # item: its labels
        for row, (item, name) in enumerate(wording.ITEM_NAMES.items()):
            self.cells[item] = labels = [
                QLabel(text, textFormat=Qt.TextFormat.PlainText) for text in (name, "", "●", "", "")
            ]
            for column, label in enumerate(labels):
                label.setFixedWidth(WIDTHS[column])
                rows.addWidget(label, row, column)
            labels[NUMBER].setProperty("role", "number")
            labels[NOTE].setProperty("role", "caption")

        self.allow_fps = QPushButton("Allow game fps…")
        self.allow_fps.clicked.connect(self.fps_wanted)
        self.limits = QPushButton("Limits…")
        self.limits.clicked.connect(self.limits_wanted)
        buttons = QHBoxLayout()
        buttons.addWidget(self.allow_fps)
        buttons.addStretch()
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

    def show_snapshot(self, snapshot):
        restyle(self.card, "state", wording.state(snapshot))
        self.view.show_snapshot(snapshot)
        snapshot = snapshot or Snapshot(0)
        numbers, notes = wording.health_values(snapshot.health), wording.health_notes(snapshot)
        for item, labels in self.cells.items():
            level = snapshot.levels.get(item, Level.NO_DATA)
            note = notes.get(item, "")
            labels[NUMBER].setText(numbers[item])
            labels[WORD].setText(wording.level_word(item, level))
            labels[NOTE].setText(labels[NOTE].fontMetrics().elidedText(note, Qt.TextElideMode.ElideRight, WIDTHS[NOTE]))
            labels[NOTE].setToolTip(note)
            for column in (DOT, WORD):
                restyle(labels[column], "level", level.name)
        self.allow_fps.setVisible(snapshot.health.game_note == NEEDS_PERMISSION)
