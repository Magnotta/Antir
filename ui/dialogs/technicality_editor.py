from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QLabel,
    QPlainTextEdit,
    QSpinBox,
    QDialogButtonBox,
    QMessageBox,
)
from systems.task_service.classes import (
    Technicality,
    TriggerPolicy,
)
from systems.problem_machine.technicalities import (
    list_handles,
    scope_of,
)


class TechnicalityFormDialog(QDialog):
    """Small popup form for creating or editing a single Technicality.

    A Technicality is (key, explanation, trigger_handle, trigger_policy,
    trigger_time). The handle is picked from the trigger registry
    (technicalities.list_handles()), read each time the dialog opens; the
    trigger function itself isn't built here. trigger_time is an int: the percent (0-100) of task progress at
    which a "once" trigger is checked. It only applies to that policy, so
    the field is disabled for the others.
    """

    def __init__(
        self,
        parent=None,
        existing: Technicality | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle(
            "Edit Technicality"
            if existing
            else "New Technicality"
        )

        form = QFormLayout(self)

        self.key_edit = QLineEdit()
        form.addRow("Key", self.key_edit)

        self.explanation_edit = QPlainTextEdit()
        self.explanation_edit.setMaximumHeight(60)
        form.addRow("Explanation", self.explanation_edit)

        # Handles come from the trigger registry, read fresh on every open.
        self._registered = list_handles()
        self.trigger_combo = QComboBox()
        for handle in self._registered:
            self.trigger_combo.addItem(handle, handle)
        # A handle saved earlier that is no longer registered stays visible
        # (and blocks Accept) instead of being silently swapped for another.
        if (
            existing is not None
            and existing.trigger_handle
            not in self._registered
        ):
            self.trigger_combo.addItem(
                f"{existing.trigger_handle} (not registered)",
                existing.trigger_handle,
            )
        if self.trigger_combo.count() == 0:
            self.trigger_combo.addItem(
                "(no triggers registered)", None
            )
            self.trigger_combo.setEnabled(False)
        form.addRow("Trigger handle", self.trigger_combo)

        self.trigger_scope_label = QLabel()
        self.trigger_scope_label.setWordWrap(True)
        form.addRow("", self.trigger_scope_label)
        self.trigger_combo.currentIndexChanged.connect(
            self._update_trigger_hint
        )

        self.trigger_policy_combo = QComboBox()
        for option in TriggerPolicy:
            self.trigger_policy_combo.addItem(
                option.value, option.value
            )
        form.addRow(
            "Trigger policy", self.trigger_policy_combo
        )

        self.trigger_time_spin = QSpinBox()
        self.trigger_time_spin.setRange(0, 100)
        self.trigger_time_spin.setSingleStep(5)
        self.trigger_time_spin.setSuffix(" %")
        self.trigger_time_spin.setValue(100)
        self.trigger_time_spin.setToolTip(
            "Percent of task progress at which a 'once' trigger is "
            "checked (100 = on completion)."
        )
        form.addRow(
            "Trigger at (progress)", self.trigger_time_spin
        )

        self.trigger_policy_combo.currentIndexChanged.connect(
            self._sync_trigger_time_enabled
        )

        if existing is not None:
            self.key_edit.setText(existing.key)
            self.explanation_edit.setPlainText(
                existing.explanation
            )
            self.trigger_combo.setCurrentIndex(
                self.trigger_combo.findData(
                    existing.trigger_handle
                )
            )
            self.trigger_policy_combo.setCurrentIndex(
                self.trigger_policy_combo.findData(
                    existing.trigger_policy.value
                )
            )
            self.trigger_time_spin.setValue(
                existing.trigger_time
            )
        self._sync_trigger_time_enabled()
        self._update_trigger_hint()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _selected_policy(self) -> TriggerPolicy:
        return TriggerPolicy(
            self.trigger_policy_combo.currentData()
        )

    def _update_trigger_hint(self):
        handle = self.trigger_combo.currentData()
        if handle is None:
            text = ""
        elif handle not in self._registered:
            text = "Not registered -- pick another trigger."
        else:
            scope = scope_of(handle)
            text = f"Scope: {scope}"
        self.trigger_scope_label.setText(text)

    def _sync_trigger_time_enabled(self):
        self.trigger_time_spin.setEnabled(
            self._selected_policy() is TriggerPolicy.ONCE
        )

    def _on_accept(self):
        if not self.key_edit.text().strip():
            QMessageBox.warning(
                self,
                "Key required",
                "Give the technicality a key.",
            )
            return
        handle = self.trigger_combo.currentData()
        if handle is None:
            QMessageBox.warning(
                self,
                "No triggers registered",
                "Register a trigger with @trigger(...) in technicalities.py "
                "first -- a technicality without a trigger can never fire.",
            )
            return
        if handle not in self._registered:
            QMessageBox.warning(
                self,
                "Trigger not registered",
                f"'{handle}' is not a registered trigger. Pick one from "
                "the list.",
            )
            return
        self.accept()

    def build_technicality(self) -> Technicality:
        return Technicality(
            key=self.key_edit.text().strip(),
            explanation=self.explanation_edit.toPlainText(),
            trigger_handle=self.trigger_combo.currentData(),
            trigger_policy=self._selected_policy(),
            trigger_time=self.trigger_time_spin.value(),
        )

    @classmethod
    def get_technicality(cls, parent=None, existing=None):
        dialog = cls(parent, existing=existing)
        if dialog.exec():
            return dialog.build_technicality()
        return None
