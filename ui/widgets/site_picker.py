"""
SitePicker: pick a Site by first choosing a Locality, then searching
within that locality's sites by name.

Composes SearchableRecordPicker (debounced, filtered site list) with a
QComboBox of localities. The fetch function handed to the picker closes
over the currently-selected locality, so switching localities re-filters
the list automatically.

Only locality-anchored sites are listed -- matching
LocationRepository.get_all_sites_in_locality. Fork/path-tiled sites are
deliberately out of scope (they aren't "in" a locality).
"""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QComboBox, QVBoxLayout, QWidget

from db.models.location import Site
from db.repository.location import LocationRepository
from ui.widgets.searchable_record_picker import (
    SearchableRecordPicker,
)


def _site_label(site: Site) -> str:
    return f"{site.name} (#{site.id})"


class _NoWheelComboBox(QComboBox):
    def wheelEvent(self, event):
        event.ignore()


class SitePicker(QWidget):
    """Pick one Site from a chosen Locality.

    Emits site_selected(Site) when a site is chosen, and
    site_selected(None) when a previously-chosen site is cleared (e.g.
    because the locality changed).
    """

    site_selected = pyqtSignal(object)  # Site | None

    def __init__(
        self,
        location_repository: LocationRepository,
        placeholder: str = "Search sites...",
        debounce_ms: int = 200,
        max_list_height: int = 140,
        parent=None,
    ):
        super().__init__(parent)
        self._location_repository = location_repository
        self._selected_site = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Populate BEFORE building the site picker: its __init__ calls
        # _run_search() immediately, and that fetch_fn needs a real
        # locality in currentData() to return anything.
        self.locality_combo = _NoWheelComboBox()
        self._populate_localities()
        layout.addWidget(self.locality_combo)

        self.site_picker = SearchableRecordPicker(
            fetch_fn=self._fetch_sites,
            label_fn=_site_label,
            placeholder=placeholder,
            debounce_ms=debounce_ms,
            max_list_height=max_list_height,
        )
        layout.addWidget(self.site_picker)
        self.site_picker.record_selected.connect(
            self._on_site_selected
        )

        self.locality_combo.currentIndexChanged.connect(
            self._on_locality_changed
        )

    # ------------------------------------------------------------------

    def _populate_localities(self):
        self.locality_combo.blockSignals(True)
        self.locality_combo.clear()
        for (
            locality
        ) in self._location_repository.get_all_localities():
            self.locality_combo.addItem(
                locality.name, locality.id
            )
        self.locality_combo.blockSignals(False)

    def _fetch_sites(self, search_text: str | None):
        locality_id = self.locality_combo.currentData()
        if locality_id is None:
            return []
        sites = self._location_repository.get_all_sites_in_locality(
            locality_id
        )
        if search_text:
            needle = search_text.lower()
            sites = [
                site
                for site in sites
                if needle in site.name.lower()
            ]
        return sites

    def _on_locality_changed(self, _index: int):
        # The previously-picked site almost certainly isn't in the new
        # locality, so drop the selection before refreshing the list.
        self._clear_selection()
        self.site_picker.refresh()

    def _clear_selection(self):
        had_selection = self._selected_site is not None
        self._selected_site = None
        self.site_picker.clear_selection()
        if had_selection:
            self.site_selected.emit(None)

    def _on_site_selected(self, site):
        self._selected_site = site
        self.site_selected.emit(site)

    # ------------------------------------------------------------------

    def selected(self):
        """The currently-picked Site, or None."""
        return self._selected_site

    def selected_site_id(self) -> int | None:
        return (
            self._selected_site.id
            if self._selected_site is not None
            else None
        )

    def set_locality(self, locality_id: int):
        """Programmatically select a locality by id. No-op if the id
        isn't in the combo or is already selected."""
        index = self.locality_combo.findData(locality_id)
        if (
            index >= 0
            and index != self.locality_combo.currentIndex()
        ):
            self.locality_combo.setCurrentIndex(index)
