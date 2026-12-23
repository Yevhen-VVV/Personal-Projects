"""Colours, the style of the two windows, and the tray icon."""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

from stream_doctor.core.limits import Level
from stream_doctor.core.wording import DROP, NO_DATA, OK

STATE_COLOUR = {OK: "#3fb950", DROP: "#ff9f43", NO_DATA: "#8b949e"}
LEVEL_COLOUR = {Level.GREEN: "#3fb950", Level.YELLOW: "#e3b341", Level.RED: "#f85149", Level.NO_DATA: "#8b949e"}
PULSE = [(2.5, 8.5), (5, 8.5), (6.8, 4), (9.2, 12), (11, 8.5), (13.5, 8.5)]  # on a 16 x 16 grid

# Everything sits in a frame named "card", so dialogs keep the normal Windows look.
STYLE = f"""
QFrame#card {{ background: #1b1f24; border: 1px solid #3a4048; }}
QFrame#card[state="{DROP}"] {{ border-color: {STATE_COLOUR[DROP]}; }}
QFrame#line {{ background: #3a4048; border: none; }}
#card QLabel {{ color: #e6edf3; }}
#card QLabel#headline {{ font-weight: 600; }}
#card QLabel#fake {{ background: #6e40c9; color: white; border-radius: 3px; padding: 1px 6px; font-weight: 600; }}
#card QLabel[role="caption"], #card QLabel#message {{ color: #9aa4af; }}
#card QLabel[role="value"] {{ font-size: 15pt; font-weight: 600; }}
#card QLabel[role="number"] {{ font-weight: 600; }}
#card QLabel[role="note"], #card QLabel[dropped="true"] {{ color: {STATE_COLOUR[DROP]}; }}
#card QPushButton {{ background: #2d333b; color: #e6edf3; border: 1px solid #57606a; border-radius: 4px; }}
#card QPushButton {{ padding: 4px 12px; }}
#card QPushButton:hover {{ background: #3a414b; }}
#card QPushButton:focus {{ border-color: #6cb6ff; }}
#card QPushButton:disabled {{ color: #6e7681; border-color: #3a4048; }}
"""
STYLE += "".join(f'#card QLabel#dot[state="{state}"] {{ color: {colour}; }}\n' for state, colour in STATE_COLOUR.items())
STYLE += "".join(f'#card QLabel[level="{level.name}"] {{ color: {colour}; }}\n' for level, colour in LEVEL_COLOUR.items())


def restyle(widget, name, value):
    """Set a property that STYLE refers to. Qt only looks at it again when told to."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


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
