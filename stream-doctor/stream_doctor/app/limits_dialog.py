"""Where you set the limits, your upload speed and the games you play in a window."""

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
)

from stream_doctor.core.limits import DEFAULT_LIMITS
from stream_doctor.core.wording import ITEM_NAMES

FASTEST = 10_000  # Mbit/s


class LimitsDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Stream Doctor: limits")

        grid = QGridLayout()
        for column, colour in enumerate(("Yellow", "Red"), 1):
            grid.addWidget(QLabel(colour), 0, column)
        self.boxes = {}  # item: (yellow, red)
        for row, (item, name) in enumerate(ITEM_NAMES.items(), 1):
            grid.addWidget(QLabel(f"{name} (of your speed)" if item == "upload" else name), row, 0)
            self.boxes[item] = pair = _LimitBox(item), _LimitBox(item)
            for column, (box, colour) in enumerate(zip(pair, ("yellow", "red")), 1):
                box.setAccessibleName(f"{name}, {colour}")
                grid.addWidget(box, row, column)
            smaller, larger = pair if _rises(item) else reversed(pair)
            smaller.valueChanged.connect(lambda value, larger=larger: larger.setMinimum(value + 1))
            larger.valueChanged.connect(lambda value, smaller=smaller: smaller.setMaximum(value - 1))

        self.upload_speed = QSpinBox(suffix=" Mbit/s", specialValueText="not set", maximum=FASTEST)
        self.windowed_games = QLineEdit(placeholderText="for example minecraft.exe")
        form = QFormLayout()
        form.addRow("Your upload speed", self.upload_speed)
        form.addRow("Games you play in a window", self.windowed_games)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.defaults = buttons.addButton("Default limits", QDialogButtonBox.ButtonRole.ResetRole)
        self.defaults.clicked.connect(lambda: self._show_limits(DEFAULT_LIMITS))

        column = QVBoxLayout(self)
        column.setSpacing(12)
        column.addWidget(QLabel("A colour changes after three readings in a row past its limit."))
        column.addLayout(grid)
        column.addLayout(form)
        column.addWidget(buttons)

    def load(self, settings):
        self._show_limits(settings.limits)
        self.upload_speed.setValue(settings.upload_speed or 0)
        self.windowed_games.setText(", ".join(settings.windowed_games))

    def store(self, settings):
        settings.limits = {item: (yellow.value(), red.value()) for item, (yellow, red) in self.boxes.items()}
        settings.upload_speed = self.upload_speed.value() or None
        settings.windowed_games = exe_names(self.windowed_games.text())

    def _show_limits(self, limits):
        for item, pair in self.boxes.items():
            for box in pair:
                box.setRange(1, box.highest)  # let go of the old limits first
            for box, limit in sorted(zip(pair, limits[item]), key=lambda each: each[1]):
                box.setValue(limit)
            smaller, larger = sorted(limits[item])
            low, high = pair if _rises(item) else reversed(pair)
            low.setMaximum(larger - 1)
            high.setMinimum(smaller + 1)


class _LimitBox(QSpinBox):
    def __init__(self, item):
        super().__init__(prefix="from " if _rises(item) else "below ", suffix=" fps" if item == "game_fps" else " %")
        self.highest = 1000 if item == "game_fps" else 100
        self.setRange(1, self.highest)
        self.setKeyboardTracking(False)  # no half-typed numbers


def _rises(item):
    """Whether higher is worse."""
    yellow, red = DEFAULT_LIMITS[item]
    return yellow < red


def exe_names(text):
    """For example, "Minecraft, osu!.exe" becomes ("minecraft.exe", "osu!.exe")."""
    names = [name.strip().lower().removesuffix(".exe") for name in text.split(",")]
    return tuple(f"{name}.exe" for name in names if name)
