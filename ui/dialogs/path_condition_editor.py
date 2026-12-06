from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from db.models.location import (
    Path,
    PointCondition,
    SegmentCondition,
)
from systems.location_service.classes import (
    PATH_COND_PARAM_SPECS,
    POINT_COND_KINDS,
    SEGM_COND_KINDS,
)


class ConditionEditorDialog(QDialog):
    """Data-collector dialog for a single path condition (point OR
    segment). Persistence is the caller's job.

    Scope is fixed once the dialog is opened in edit mode. In create
    mode, the user picks point vs segment, and the Kind list rebuilds
    from POINT_COND_KINDS / SEGM_COND_KINDS accordingly.
    """

    SCOPE_POINT = "point"
    SCOPE_SEGMENT = "segment"

    def __init__(
        self,
        path: Path,
        condition: PointCondition | SegmentCondition = None,
        parent=None,
    ):
        super().__init__(parent)
        self.path = path
        self.condition = condition
        self.param_widgets: dict[str, QWidget] = {}

        self.setWindowTitle(
            "Edit Condition"
            if condition
            else "Add Condition"
        )
        self.setModal(True)
        self.resize(440, 540)

        layout = QVBoxLayout(self)

        scope_row = QHBoxLayout()
        scope_row.addWidget(QLabel("Scope:"))
        self.scope_combo = QComboBox()
        self.scope_combo.addItem("Point", self.SCOPE_POINT)
        self.scope_combo.addItem(
            "Segment", self.SCOPE_SEGMENT
        )
        scope_row.addWidget(self.scope_combo, 1)
        layout.addLayout(scope_row)

        kind_row = QHBoxLayout()
        kind_row.addWidget(QLabel("Kind:"))
        self.kind_combo = QComboBox()
        kind_row.addWidget(self.kind_combo, 1)
        layout.addLayout(kind_row)

        self.position_container = QWidget()
        self.position_form = QFormLayout(
            self.position_container
        )
        self.position_form.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.position_container)

        self.param_container = QWidget()
        self.param_form = QFormLayout(self.param_container)
        self.param_form.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.param_container)

        layout.addWidget(QLabel("Description:"))
        self.desc_edit = QLineEdit()
        layout.addWidget(self.desc_edit)

        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton("Save")
        self.cancel_btn = QPushButton("Cancel")
        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)
        self.save_btn.clicked.connect(
            self._validate_and_accept
        )
        self.cancel_btn.clicked.connect(self.reject)

        self.scope_combo.currentIndexChanged.connect(
            self._on_scope_changed
        )
        self.kind_combo.currentTextChanged.connect(
            self._rebuild_param_section
        )

        if condition is not None:
            self._populate_from_condition(condition)
        else:
            self._on_scope_changed()

    # ------------------------------------------------------------------
    # Mode helpers
    # ------------------------------------------------------------------

    def is_segment(self) -> bool:
        return (
            self.scope_combo.currentData()
            == self.SCOPE_SEGMENT
        )

    # ------------------------------------------------------------------
    # Dynamic form rebuilds
    # ------------------------------------------------------------------

    def _on_scope_changed(self):
        current_kind = self.kind_combo.currentText()
        kinds = (
            SEGM_COND_KINDS
            if self.is_segment()
            else POINT_COND_KINDS
        )
        self.kind_combo.blockSignals(True)
        self.kind_combo.clear()
        for kind in kinds:
            self.kind_combo.addItem(kind)
        if current_kind in kinds:
            self.kind_combo.setCurrentText(current_kind)
        self.kind_combo.blockSignals(False)

        self._rebuild_position_section()
        self._rebuild_param_section()

    def _clear_form(self, form: QFormLayout):
        while form.rowCount():
            form.removeRow(0)

    def _rebuild_position_section(self):
        self._clear_form(self.position_form)
        if self.is_segment():
            self.start_spin = QSpinBox()
            self.start_spin.setRange(0, self.path.length_m)
            self.end_spin = QSpinBox()
            self.end_spin.setRange(0, self.path.length_m)
            self.end_spin.setValue(self.path.length_m)
            self.position_form.addRow(
                "Start (m):", self.start_spin
            )
            self.position_form.addRow(
                "End (m):", self.end_spin
            )
        else:
            self.position_spin = QSpinBox()
            self.position_spin.setRange(
                0, self.path.length_m
            )
            self.position_form.addRow(
                "Position (m):", self.position_spin
            )

    def _rebuild_param_section(self):
        self._clear_form(self.param_form)
        self.param_widgets.clear()

        kind = self.kind_combo.currentText()
        kinds = (
            SEGM_COND_KINDS
            if self.is_segment()
            else POINT_COND_KINDS
        )
        param_names = kinds.get(kind, [])

        for name in param_names:
            spec = PATH_COND_PARAM_SPECS.get(name)
            if spec is None:
                # e.g. 'thickness' referenced by fibrous_overgrowth
                # but not yet in PATH_COND_PARAM_SPECS.
                self.param_form.addRow(
                    name.capitalize() + ":",
                    QLabel(
                        "(no spec — see PATH_COND_PARAM_SPECS)"
                    ),
                )
                continue
            widget = self._make_param_widget(spec)
            self.param_widgets[name] = widget
            self.param_form.addRow(
                name.capitalize() + ":", widget
            )

    # ------------------------------------------------------------------
    # Param widget factory
    # ------------------------------------------------------------------

    def _make_param_widget(self, spec: dict) -> QWidget:
        ptype = spec["type"]

        if ptype is bool:
            w = QCheckBox()
            w.setChecked(bool(spec.get("default", False)))
            return w

        if ptype == "enum_int":
            w = QComboBox()
            for value, label in spec["choices"].items():
                w.addItem(label, int(value))
            idx = w.findData(spec["default"])
            if idx >= 0:
                w.setCurrentIndex(idx)
            return w

        if ptype is int:
            w = QSpinBox()
            w.setRange(
                int(spec.get("min", -2_000_000_000)),
                int(spec.get("max", 2_000_000_000)),
            )
            w.setValue(int(spec["default"]))
            if spec.get("unit"):
                w.setSuffix(f" {spec['unit']}")
            return w

        if ptype is float:
            w = QDoubleSpinBox()
            w.setRange(
                float(spec.get("min", -1e9)),
                float(spec.get("max", 1e9)),
            )
            w.setDecimals(2)
            w.setValue(float(spec["default"]))
            if spec.get("unit"):
                w.setSuffix(f" {spec['unit']}")
            return w

        # str
        choices = spec.get("choices")
        if choices:
            w = QComboBox()
            w.addItems(list(choices))
            idx = w.findText(spec.get("default", ""))
            if idx >= 0:
                w.setCurrentIndex(idx)
            return w
        w = QLineEdit()
        w.setText(spec.get("default", ""))
        return w

    def _read_param(self, spec: dict, widget: QWidget):
        ptype = spec["type"]
        if ptype is bool:
            return widget.isChecked()
        if ptype == "enum_int":
            return widget.currentData()
        if ptype is int:
            return widget.value()
        if ptype is float:
            return widget.value()
        if isinstance(widget, QComboBox):
            return widget.currentText()
        return widget.text().strip()

    def _write_param(self, widget: QWidget, value):
        if isinstance(widget, QCheckBox):
            widget.setChecked(bool(value))
        elif isinstance(widget, QComboBox):
            idx = widget.findData(value)
            if idx < 0:
                idx = widget.findText(str(value))
            if idx >= 0:
                widget.setCurrentIndex(idx)
        elif isinstance(widget, QSpinBox):
            widget.setValue(int(value))
        elif isinstance(widget, QDoubleSpinBox):
            widget.setValue(float(value))
        elif isinstance(widget, QLineEdit):
            widget.setText(str(value))

    # ------------------------------------------------------------------
    # Edit-mode population
    # ------------------------------------------------------------------

    def _populate_from_condition(self, condition):
        is_seg = isinstance(condition, SegmentCondition)

        self.scope_combo.blockSignals(True)
        self.scope_combo.setCurrentIndex(1 if is_seg else 0)
        self.scope_combo.blockSignals(False)
        self.scope_combo.setEnabled(False)

        kinds = (
            SEGM_COND_KINDS if is_seg else POINT_COND_KINDS
        )
        self.kind_combo.blockSignals(True)
        self.kind_combo.clear()
        for kind in kinds:
            self.kind_combo.addItem(kind)
        if condition.kind in kinds:
            self.kind_combo.setCurrentText(condition.kind)
        self.kind_combo.blockSignals(False)

        self._rebuild_position_section()
        if is_seg:
            self.start_spin.setValue(condition.start)
            self.end_spin.setValue(condition.end)
        else:
            self.position_spin.setValue(condition.position)

        self._rebuild_param_section()
        data = condition.data or {}
        for name, widget in self.param_widgets.items():
            if name not in data:
                continue
            spec = PATH_COND_PARAM_SPECS.get(name)
            if spec is None:
                continue
            self._write_param(widget, data[name])

        self.desc_edit.setText(condition.description or "")

    # ------------------------------------------------------------------
    # Validation / return
    # ------------------------------------------------------------------

    def _validate_and_accept(self):
        if self.is_segment() and (
            self.start_spin.value() > self.end_spin.value()
        ):
            QMessageBox.warning(
                self,
                "Invalid Range",
                "Start must be <= End.",
            )
            return
        self.accept()

    def get_data(self) -> dict:
        param_data = {}
        for name, widget in self.param_widgets.items():
            spec = PATH_COND_PARAM_SPECS.get(name)
            if spec is None:
                continue
            param_data[name] = self._read_param(
                spec, widget
            )

        result = {
            "path_id": self.path.id,
            "kind": self.kind_combo.currentText(),
            "data": param_data,
            "description": self.desc_edit.text().strip()
            or None,
        }
        if self.is_segment():
            result["start"] = self.start_spin.value()
            result["end"] = self.end_spin.value()
        else:
            result["position"] = self.position_spin.value()
        return result
