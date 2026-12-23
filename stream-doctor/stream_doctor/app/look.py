"""Colours and the tray icon."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

from stream_doctor.core.wording import DROP, NO_DATA, OK

STATE_COLOUR = {OK: "#3fb950", DROP: "#ff9f43", NO_DATA: "#8b949e"}
PULSE = [(2.5, 8.5), (5, 8.5), (6.8, 4), (9.2, 12), (11, 8.5), (13.5, 8.5)]  # on a 16 x 16 grid


def pulse_icon(colour):
    icon = QIcon()
    for size in (16, 20, 24, 32, 48, 256):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(size / 16, size / 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colour))
        painter.drawRoundedRect(QRectF(0.5, 0.5, 15, 15), 3.5, 3.5)
        painter.setPen(QPen(QColor("white"), 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPolyline([QPointF(x, y) for x, y in PULSE])
        painter.end()
        icon.addPixmap(pixmap)
    return icon
