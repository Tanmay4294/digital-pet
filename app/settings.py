from datetime import datetime
from typing import Any, Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSpinBox,
    QSlider,
    QVBoxLayout,
    QColorDialog,
)
from app.colors import normalize_override_color


class SettingsDialog(QDialog):
    """
    User settings dialog with live size/speed sliders, DND toggle,
    opt-in Windows startup checkbox, reminder toggles, and deadlines editor.
    """
    def __init__(self, window, settings: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.window = window
        self.settings = dict(settings)
        self.settings['reminders'] = dict(settings.get('reminders', {}))
        self.settings['deadlines'] = list(settings.get('deadlines', []))
        self.selected_color = normalize_override_color(self.settings.get('override_color'))

        self.setWindowTitle("Digital Cube Pet — Settings")
        self.setMinimumWidth(340)
        self.setStyleSheet("""
            QDialog { background-color: #101010; color: #f2f2f2; }
            QLabel, QCheckBox { color: #f2f2f2; }
            QLineEdit, QListWidget {
                background-color: #1b1b1b; color: #f2f2f2;
                border: 1px solid #555; selection-background-color: #315d68;
                padding: 4px;
            }
            QSpinBox {
                background-color: #1b1b1b; color: #f2f2f2;
                border: 1px solid #555; padding: 4px;
            }
            QLineEdit::placeholder { color: #aaa; }
            QPushButton {
                background-color: #292929; color: #f2f2f2;
                border: 1px solid #555; border-radius: 3px; padding: 5px 12px;
            }
            QPushButton:hover { background-color: #3a3a3a; }
            QSlider::groove:horizontal { height: 4px; background: #555; }
            QSlider::handle:horizontal {
                background: #20d6c7; border: 1px solid #8ff9e9;
                width: 12px; margin: -5px 0; border-radius: 6px;
            }
        """)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        # Pet Size Slider (bounded 2..14)
        self.size_slider = QSlider(Qt.Horizontal)
        self.size_slider.setRange(2, 14)
        self.size_slider.setValue(int(self.settings.get('pet_size', 9)))
        self.size_label = QLabel(f"{self.size_slider.value()} px")
        size_row = QHBoxLayout()
        size_row.addWidget(self.size_slider)
        size_row.addWidget(self.size_label)
        form.addRow("Pet Size:", size_row)
        self.size_slider.valueChanged.connect(self._on_size_changed)

        # Walk Speed Slider (bounded 16..96)
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(16, 96)
        self.speed_slider.setValue(int(self.settings.get('speed', 48)))
        self.speed_label = QLabel(f"{self.speed_slider.value()} px/s")
        speed_row = QHBoxLayout()
        speed_row.addWidget(self.speed_slider)
        speed_row.addWidget(self.speed_label)
        form.addRow("Walk Speed:", speed_row)
        self.speed_slider.valueChanged.connect(self._on_speed_changed)

        self.timer_minutes = QSpinBox()
        self.timer_minutes.setRange(1, 180)
        self.timer_minutes.setSuffix(" min")
        self.timer_minutes.setValue(max(1, min(180, int(self.settings.get('focus_timer_minutes', 25)))))
        form.addRow("Timer duration:", self.timer_minutes)

        layout.addLayout(form)

        # DND & Autostart checkboxes
        self.chk_dnd = QCheckBox("Do Not Disturb (gray compact, no interruptions)")
        self.chk_dnd.setChecked(bool(self.settings.get('dnd', False)))
        self.chk_dnd.toggled.connect(self._on_dnd_toggled)
        layout.addWidget(self.chk_dnd)

        self.chk_autostart = QCheckBox("Start with Windows (per-user registry)")
        self.chk_autostart.setChecked(bool(self.settings.get('autostart', False)))
        layout.addWidget(self.chk_autostart)

        self.chk_keep_still = QCheckBox("Keep pet still (disable automatic walking)")
        self.chk_keep_still.setChecked(bool(self.settings.get('keep_still', False)))
        self.chk_keep_still.toggled.connect(self._on_keep_still_toggled)
        layout.addWidget(self.chk_keep_still)

        self.chk_typing = QCheckBox("Typing cadence (counts key rate only; never logs keys)")
        self.chk_typing.setChecked(bool(self.settings.get('typing_monitoring', True)))
        layout.addWidget(self.chk_typing)

        self.chk_music = QCheckBox("Music reaction (system output level; not saved)")
        self.chk_music.setChecked(bool(self.settings.get('music_monitoring', True)))
        layout.addWidget(self.chk_music)

        self.chk_edge_anchor = QCheckBox("Sit above active window (edge anchor)")
        self.chk_edge_anchor.setChecked(bool(self.settings.get('edge_anchor_enabled', False)))
        layout.addWidget(self.chk_edge_anchor)

        self.chk_override_color = QCheckBox("Override Color")
        self.chk_override_color.setChecked(bool(self.settings.get('override_color_enabled', False)))
        layout.addWidget(self.chk_override_color)
        self.color_button = QPushButton()
        self.color_button.clicked.connect(self._choose_color)
        layout.addWidget(self.color_button)
        self.chk_override_color.toggled.connect(self._on_override_toggled)
        self._refresh_color_button()
        self.color_button.setVisible(self.chk_override_color.isChecked())

        # Reminders options
        rem_row = QHBoxLayout()
        rem_opts = self.settings.get('reminders', {})
        self.chk_break = QCheckBox("Break")
        self.chk_break.setChecked(bool(rem_opts.get('break', True)))
        self.chk_water = QCheckBox("Water")
        self.chk_water.setChecked(bool(rem_opts.get('water', True)))
        self.chk_eyes = QCheckBox("Eyes")
        self.chk_eyes.setChecked(bool(rem_opts.get('eyes', True)))
        rem_row.addWidget(QLabel("Reminders:"))
        rem_row.addWidget(self.chk_break)
        rem_row.addWidget(self.chk_water)
        rem_row.addWidget(self.chk_eyes)
        layout.addLayout(rem_row)

        # Deadlines editor
        layout.addWidget(QLabel("Deadlines (YYYY-MM-DD):"))
        self.deadline_list = QListWidget()
        for d in self.settings['deadlines']:
            self.deadline_list.addItem(d)
        layout.addWidget(self.deadline_list)

        dl_row = QHBoxLayout()
        self.deadline_input = QLineEdit()
        self.deadline_input.setPlaceholderText("2026-12-31")
        btn_add = QPushButton("Add")
        btn_add.clicked.connect(self._add_deadline)
        btn_remove = QPushButton("Remove")
        btn_remove.clicked.connect(self._remove_deadline)
        dl_row.addWidget(self.deadline_input)
        dl_row.addWidget(btn_add)
        dl_row.addWidget(btn_remove)
        layout.addLayout(dl_row)

        # Save / Close buttons
        btn_row = QHBoxLayout()
        btn_save = QPushButton("Save")
        btn_save.clicked.connect(self.accept)
        btn_cancel = QPushButton("Cancel")
        btn_cancel.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)
        layout.addLayout(btn_row)

    def _on_size_changed(self, value: int):
        self.size_label.setText(f"{value} px")
        if self.window:
            self.window.set_pet_size(value)

    def _on_speed_changed(self, value: int):
        self.speed_label.setText(f"{value} px/s")
        if self.window:
            self.window.set_pet_speed(float(value))

    def _on_dnd_toggled(self, checked: bool):
        if self.window:
            self.window.set_dnd(checked)

    def _on_keep_still_toggled(self, checked: bool):
        if self.window:
            self.window.set_keep_still(checked)

    def _refresh_color_button(self):
        self.color_button.setText(f"Choose Color: {self.selected_color.upper()}")
        text = '#111111' if QColor(self.selected_color).lightness() > 150 else '#ffffff'
        self.color_button.setStyleSheet(
            f"background-color: {self.selected_color}; color: {text}; "
            "border: 2px solid #888; padding: 8px; border-radius: 5px;"
        )

    def _choose_color(self):
        previous = self.selected_color
        picker = QColorDialog(QColor(previous), self)
        picker.setWindowTitle("Choose Pet Color")
        picker.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog, True)

        def preview(color):
            if color.isValid():
                self.selected_color = color.name().lower()
                self._refresh_color_button()
                self._apply_color_preview()

        picker.currentColorChanged.connect(preview)
        if picker.exec() == QColorDialog.DialogCode.Accepted:
            preview(picker.selectedColor())
        else:
            preview(QColor(previous))

    def _on_override_toggled(self, enabled):
        self.color_button.setVisible(enabled)
        self._apply_color_preview()

    def _apply_color_preview(self):
        if self.window:
            self.window.set_color_override(self.chk_override_color.isChecked(), self.selected_color)

    def _add_deadline(self):
        text = self.deadline_input.text().strip()
        if not text:
            return
        try:
            datetime.fromisoformat(text)
        except ValueError:
            return
        self.deadline_list.addItem(text)
        self.deadline_input.clear()

    def _remove_deadline(self):
        row = self.deadline_list.currentRow()
        if row >= 0:
            self.deadline_list.takeItem(row)

    def collect_settings(self) -> Dict[str, Any]:
        deadlines = [self.deadline_list.item(i).text() for i in range(self.deadline_list.count())]
        return {
            'pet_size': int(self.size_slider.value()),
            'speed': float(self.speed_slider.value()),
            'focus_timer_minutes': int(self.timer_minutes.value()),
            'dnd': bool(self.chk_dnd.isChecked()),
            'autostart': bool(self.chk_autostart.isChecked()),
            'keep_still': bool(self.chk_keep_still.isChecked()),
            'typing_monitoring': bool(self.chk_typing.isChecked()),
            'music_monitoring': bool(self.chk_music.isChecked()),
            'edge_anchor_enabled': bool(self.chk_edge_anchor.isChecked()),
            'override_color_enabled': bool(self.chk_override_color.isChecked()),
            'override_color': self.selected_color,
            'deadlines': deadlines,
            'reminders': {
                'break': bool(self.chk_break.isChecked()),
                'water': bool(self.chk_water.isChecked()),
                'eyes': bool(self.chk_eyes.isChecked()),
            },
        }
