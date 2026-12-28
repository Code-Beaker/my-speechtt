from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QFrame,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from my_speechtt.core import AppConfig, ModelSpec


class DictionaryView(QWidget):
    save_requested = Signal(str, str, dict)

    def __init__(self, config: AppConfig, parent: QWidget | None = None):
        super().__init__(parent)
        self._loading = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 16, 0, 0)
        outer.setSpacing(12)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 4, 8)
        layout.setSpacing(16)

        # Hotwords
        hw_group = QVBoxLayout()
        hw_group.setSpacing(6)
        hw_label = QLabel("Hotwords")
        hw_label.setObjectName("fieldLabel")
        self.hw_hint = QLabel(
            "Comma-separated names, places, or jargon to bias Whisper recognition."
        )
        self.hw_hint.setObjectName("helperText")
        self.hotwords_edit = QPlainTextEdit()
        self.hotwords_edit.setFixedHeight(74)
        self.hotwords_edit.textChanged.connect(self._mark_dirty)
        hw_group.addWidget(hw_label)
        hw_group.addWidget(self.hw_hint)
        hw_group.addWidget(self.hotwords_edit)
        layout.addLayout(hw_group)

        # Context prompt
        prompt_group = QVBoxLayout()
        prompt_group.setSpacing(6)
        prompt_label = QLabel("Context prompt")
        prompt_label.setObjectName("fieldLabel")
        self.prompt_hint = QLabel(
            "A short sentence describing your typical vocabulary or domain."
        )
        self.prompt_hint.setObjectName("helperText")
        self.prompt_edit = QPlainTextEdit()
        self.prompt_edit.setFixedHeight(68)
        self.prompt_edit.textChanged.connect(self._mark_dirty)
        prompt_group.addWidget(prompt_label)
        prompt_group.addWidget(self.prompt_hint)
        prompt_group.addWidget(self.prompt_edit)
        layout.addLayout(prompt_group)

        # Replacements table
        rep_group = QVBoxLayout()
        rep_group.setSpacing(8)
        rep_header = QHBoxLayout()
        rep_title_box = QVBoxLayout()
        rep_title_box.setSpacing(2)
        rep_label = QLabel("Replacements")
        rep_label.setObjectName("fieldLabel")
        rep_hint = QLabel(
            "Case-insensitive whole-word replacements applied after transcription (works with all models)."
        )
        rep_hint.setObjectName("helperText")
        rep_title_box.addWidget(rep_label)
        rep_title_box.addWidget(rep_hint)
        rep_header.addLayout(rep_title_box)
        rep_header.addStretch()

        self.add_row_btn = QPushButton("Add")
        self.add_row_btn.setObjectName("secondaryButton")
        self.add_row_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_row_btn.clicked.connect(self._add_row)
        rep_header.addWidget(self.add_row_btn)

        self.remove_row_btn = QPushButton("Remove")
        self.remove_row_btn.setObjectName("secondaryButton")
        self.remove_row_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_row_btn.clicked.connect(self._remove_selected_row)
        rep_header.addWidget(self.remove_row_btn)
        rep_group.addLayout(rep_header)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Heard", "Replace with"])
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(False)
        self.table.setMinimumHeight(180)
        self.table.itemChanged.connect(self._mark_dirty)
        rep_group.addWidget(self.table)
        layout.addLayout(rep_group)

        layout.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll, stretch=1)

        # Save bar
        hairline = QFrame()
        hairline.setObjectName("hairline")
        outer.addWidget(hairline)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 4, 0, 2)
        self.dirty_label = QLabel("All changes saved")
        self.dirty_label.setObjectName("helperText")
        footer.addWidget(self.dirty_label)
        footer.addStretch()

        self.save_button = QPushButton("Save changes")
        self.save_button.setObjectName("primaryButton")
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self._emit_save)
        footer.addWidget(self.save_button)
        outer.addLayout(footer)

        self.load_from_config(config)

    def set_active_model(self, spec: ModelSpec | None) -> None:
        supports_hw = spec.supports_hotwords if spec is not None else True
        supports_prompt = spec.supports_prompt if spec is not None else True
        name = spec.display_name if spec is not None else "current model"

        self.hotwords_edit.setEnabled(supports_hw)
        self.prompt_edit.setEnabled(supports_prompt)

        if supports_hw:
            self.hw_hint.setText(
                f"Comma-separated names, places, or jargon to bias {name}."
            )
        else:
            self.hw_hint.setText(
                f"Whisper only · not used by {name}. Use Replacements below instead."
            )

        if supports_prompt:
            self.prompt_hint.setText(
                f"A short sentence describing your vocabulary to guide {name}."
            )
        else:
            self.prompt_hint.setText(
                f"Whisper only · not used by {name}."
            )

    def load_from_config(self, config: AppConfig) -> None:
        self._loading = True
        self.hotwords_edit.setPlainText(config.hotwords)
        self.prompt_edit.setPlainText(config.initial_prompt)
        self.table.setRowCount(0)
        for wrong, right in config.replacements.items():
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(wrong))
            self.table.setItem(row, 1, QTableWidgetItem(right))
        self._loading = False
        self.mark_saved()

    def _add_row(self) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(""))
        self.table.setItem(row, 1, QTableWidgetItem(""))
        self.table.editItem(self.table.item(row, 0))
        self._mark_dirty()

    def _remove_selected_row(self) -> None:
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)
            self._mark_dirty()

    def _mark_dirty(self) -> None:
        if self._loading:
            return
        self.dirty_label.setText("Unsaved changes")
        self.save_button.setEnabled(True)

    def mark_saved(self) -> None:
        self.dirty_label.setText("Saved · applies on next transcription")
        self.save_button.setEnabled(False)

    def _emit_save(self) -> None:
        hotwords = self.hotwords_edit.toPlainText().strip()
        prompt = self.prompt_edit.toPlainText().strip()
        replacements: dict[str, str] = {}
        for row in range(self.table.rowCount()):
            wrong_item = self.table.item(row, 0)
            right_item = self.table.item(row, 1)
            wrong = wrong_item.text().strip() if wrong_item else ""
            right = right_item.text().strip() if right_item else ""
            if wrong:
                replacements[wrong] = right
        self.save_requested.emit(hotwords, prompt, replacements)
        self.mark_saved()
