"""The stream at a glance: headline, four numbers and the diagnosis. Both windows show it."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget

from stream_doctor.app.look import restyle
from stream_doctor.core import wording

# item: (caption, column width). Fixed widths, so nothing shifts when a number changes.
ITEMS = {
    "codec": ("Codec", 100),
    "resolution": ("Resolution", 120),
    "fps": ("Average fps", 78),
    "latency": ("Encode latency", 90),
}
DIAGNOSIS_LINES = 2


class StreamView(QWidget):
    def __init__(self):
        super().__init__()
        self.dot = QLabel("●", objectName="dot")
        self.headline = QLabel(objectName="headline")
        self.headline.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.fake = QLabel("FAKE DATA", objectName="fake")
        policy = QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        policy.setRetainSizeWhenHidden(True)
        self.fake.setSizePolicy(policy)
        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(self.dot)
        top.addWidget(self.headline, 1)
        top.addWidget(self.fake)

        # Below that: the numbers and the diagnosis or, without a stream, a message in the same space.
        self.numbers = QWidget()
        grid = QGridLayout(self.numbers)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)
        self.values, self.notes = {}, {}
        for column, (item, (caption, width)) in enumerate(ITEMS.items()):
            self.values[item], self.notes[item] = QLabel(), QLabel()
            labels = {"caption": QLabel(caption), "value": self.values[item], "note": self.notes[item]}
            for row, (role, label) in enumerate(labels.items()):
                label.setProperty("role", role)
                label.setFixedWidth(width)
                grid.addWidget(label, row, column)
        self.diagnosis = QLabel(objectName="diagnosis", wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        self.diagnosis.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.diagnosis.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.diagnosis.setContentsMargins(0, 3, 0, 0)
        grid.addWidget(self.diagnosis, len(labels), 0, 1, len(ITEMS) + 1)
        grid.setColumnStretch(len(ITEMS), 1)  # an empty column takes what the numbers don't need
        self.message = QLabel(objectName="message", wordWrap=True, textFormat=Qt.TextFormat.PlainText)
        self.message.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.message.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.numbers)
        self.pages.addWidget(self.message)

        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(5)
        column.addLayout(top)
        column.addWidget(self.pages)

    def settle_size(self):
        """Call this once the window has its style. Sample text gives the view its full size before the first numbers."""
        for label in self.numbers.findChildren(QLabel):
            label.ensurePolished()
            label.setText(label.text() or "0")
        self.diagnosis.setText("\n".join("0" * DIAGNOSIS_LINES))
        self.diagnosis.setFixedHeight(self.diagnosis.sizeHint().height())

    def show_snapshot(self, snapshot):
        state = wording.state(snapshot)
        restyle(self.dot, "state", state)
        self.headline.setText(wording.headline(snapshot))
        self.fake.setVisible(bool(snapshot and snapshot.fake))
        if state == wording.NO_DATA:
            self.message.setText(wording.message(snapshot))
            self.pages.setCurrentWidget(self.message)
            return
        for item, text in wording.values(snapshot.stream).items():
            self.values[item].setText(text)
            restyle(self.values[item], "dropped", item in snapshot.drops)
            self.notes[item].setText(snapshot.drops.get(item, ""))
        self.diagnosis.setText(snapshot.diagnosis)
        self.pages.setCurrentWidget(self.numbers)
