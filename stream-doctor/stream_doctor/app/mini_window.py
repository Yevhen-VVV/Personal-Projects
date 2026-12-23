"""The small always-on-top window."""

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from stream_doctor.app.look import STATE_COLOUR
from stream_doctor.core import wording

# item: (caption, column width). Fixed widths, so nothing shifts when a number changes.
ITEMS = {
    "codec": ("Codec", 100),
    "resolution": ("Resolution", 120),
    "fps": ("Average fps", 78),
    "latency": ("Encode latency", 90),
}
STYLE = f"""
QFrame#panel {{ background: #1b1f24; border: 1px solid #3a4048; }}
QFrame#panel[state="{wording.DROP}"] {{ border-color: {STATE_COLOUR[wording.DROP]}; }}
QLabel {{ color: #e6edf3; }}
QLabel#headline {{ font-weight: 600; }}
QLabel#fake {{ background: #6e40c9; color: white; border-radius: 3px; padding: 1px 6px; font-weight: 600; }}
QLabel[role="caption"], QLabel#footer, QLabel#message {{ color: #9aa4af; }}
QLabel[role="value"] {{ font-size: 15pt; font-weight: 600; }}
QLabel[role="note"], QLabel[dropped="true"] {{ color: {STATE_COLOUR[wording.DROP]}; }}
""" + "".join(f'QLabel#dot[state="{state}"] {{ color: {colour}; }}\n' for state, colour in STATE_COLOUR.items())


def restyle(widget, name, value):
    """Set a property that STYLE refers to. Qt only looks at it again when told to."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


class MiniWindow(QWidget):
    moved = Signal(QPoint)

    def __init__(self, menu):
        super().__init__(
            None,
            Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint,
        )
        self._menu = menu
        self.setWindowTitle("Stream Doctor")
        self.setToolTip("Drag to move. Right-click for options.")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)  # never take focus from a game
        self.setStyleSheet(STYLE)

        self.dot = QLabel("●", objectName="dot")
        self.headline = QLabel(objectName="headline")
        self.fake = QLabel("FAKE DATA", objectName="fake")
        policy = QSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        policy.setRetainSizeWhenHidden(True)
        self.fake.setSizePolicy(policy)
        top = QHBoxLayout()
        top.setSpacing(6)
        top.addWidget(self.dot)
        top.addWidget(self.headline, 1)
        top.addWidget(self.fake)

        # Below that: the numbers or, without a stream, a message in the same space.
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
        self.footer = QLabel(objectName="footer")  # shares its row with the notes
        self.footer.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        grid.addWidget(self.footer, 2, 0, 1, len(ITEMS))
        self.message = QLabel(objectName="message", wordWrap=True)
        self.message.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.message.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.pages = QStackedWidget()
        self.pages.addWidget(self.numbers)
        self.pages.addWidget(self.message)

        self.panel = QFrame(objectName="panel")
        inside = QVBoxLayout(self.panel)
        inside.setContentsMargins(12, 9, 12, 9)
        inside.setSpacing(5)
        inside.addLayout(top)
        inside.addWidget(self.pages)
        outside = QVBoxLayout(self)
        outside.setContentsMargins(0, 0, 0, 0)
        outside.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)
        outside.addWidget(self.panel)
        # Sample text in its final font, so the window has its full size before the first numbers.
        for label in self.numbers.findChildren(QLabel):
            label.ensurePolished()
            label.setText(label.text() or "0")

        self._settled = QTimer(self, singleShot=True, interval=400)  # save once a drag has ended
        self._settled.timeout.connect(lambda: self.moved.emit(self.pos()))
        self.show_snapshot(None)

    def show_snapshot(self, snapshot):
        state = wording.state(snapshot)
        restyle(self.dot, "state", state)
        restyle(self.panel, "state", state)
        self.headline.setText(wording.headline(snapshot))
        self.fake.setVisible(bool(snapshot and snapshot.fake))
        detail = wording.detail(snapshot)
        if state == wording.NO_DATA:
            self.message.setText(detail)
            self.pages.setCurrentWidget(self.message)
            return
        for item, text in wording.values(snapshot.stream).items():
            self.values[item].setText(text)
            restyle(self.values[item], "dropped", item in snapshot.drops)
            self.notes[item].setText(snapshot.drops.get(item, ""))
        width = sum(width for _caption, width in ITEMS.values())
        self.footer.setText(self.footer.fontMetrics().elidedText(detail, Qt.TextElideMode.ElideRight, width))
        self.footer.setVisible(not snapshot.drops)
        self.pages.setCurrentWidget(self.numbers)

    def place(self, x, y):
        """Back where it was left, unless that screen is gone. Else the main screen's lower right corner."""
        size = self.sizeHint()
        if x is not None and y is not None:
            if QGuiApplication.screenAt(QPoint(x + size.width() // 2, y + size.height() // 2)):
                self.move(x, y)
                return
        free = QGuiApplication.primaryScreen().availableGeometry()
        self.move(free.right() - size.width() - 16, free.bottom() - size.height() - 16)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.windowHandle().startSystemMove()

    def moveEvent(self, event):
        if self.isVisible():
            self._settled.start()

    def contextMenuEvent(self, event):
        self._menu.popup(event.globalPos())
