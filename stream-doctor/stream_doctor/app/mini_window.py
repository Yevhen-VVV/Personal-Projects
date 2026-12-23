"""The small always-on-top window."""

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QVBoxLayout, QWidget

from stream_doctor.app.look import STYLE, restyle
from stream_doctor.app.stream_view import StreamView
from stream_doctor.core import wording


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

        self.view = StreamView()
        self.card = QFrame(objectName="card")
        inside = QVBoxLayout(self.card)
        inside.setContentsMargins(12, 9, 12, 9)
        inside.addWidget(self.view)
        outside = QVBoxLayout(self)
        outside.setContentsMargins(0, 0, 0, 0)
        outside.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)
        outside.addWidget(self.card)
        self.view.settle_size()

        self._settled = QTimer(self, singleShot=True, interval=400)  # save once a drag has ended
        self._settled.timeout.connect(lambda: self.moved.emit(self.pos()))
        self.show_snapshot(None)

    def show_snapshot(self, snapshot):
        restyle(self.card, "state", wording.state(snapshot))
        self.view.show_snapshot(snapshot)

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
