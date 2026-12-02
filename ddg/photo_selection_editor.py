"""Dockable editor for the project's working photo selection.

The editor lists every project photo, including photos the companion excluded,
and applies each change through ``CentralWidget.apply_photo_selection`` so
navigation, pane pickers, the sidebar, and exports stay in step.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from PyQt6 import QtCore, QtGui, QtWidgets

from . import __version__
from .photo_selection import (
    EDITED_DESCRIPTION,
    PhotoSelection,
    check_save_target,
    default_save_path,
    edited_selection,
    write_photo_selection,
)

if TYPE_CHECKING:
    from .canvas import Canvas
    from .central_widget import CentralWidget

# Column positions in the photo list.
PHOTO_COLUMN: int = 0
DOTS_COLUMN: int = 1
CHANGE_COLUMN: int = 2
# Longest preview edge in device-independent pixels; keeps decoding cheap.
PREVIEW_EDGE: int = 640


class PhotoSelectionEditor(QtWidgets.QDockWidget):
    """Include or exclude any project photo and save the result as new JSON."""

    def __init__(
        self, widget: CentralWidget, parent: QtWidgets.QWidget | None = None
    ) -> None:
        """Build the pane and follow the shared photo selection.

        Args:
            widget: Central widget that owns the canvas and the photo filter.
            parent: Main window hosting the dock.
        """
        super().__init__("Photo Selection", parent)
        self.setObjectName("photoSelectionEditor")
        self.setFeatures(
            self.DockWidgetFeature.DockWidgetClosable
            | self.DockWidgetFeature.DockWidgetMovable
            | self.DockWidgetFeature.DockWidgetFloatable
        )
        self.widget: CentralWidget = widget
        self.canvas: Canvas = widget.canvas
        # Guards against reacting to check-state changes made by refresh().
        self._populating: bool = False
        self._preview_name: str = ""
        self._preview_image: QtGui.QImage | None = None

        body: QtWidgets.QWidget = QtWidgets.QWidget(self)
        layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(body)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        self.filter_edit: QtWidgets.QLineEdit = QtWidgets.QLineEdit(body)
        self.filter_edit.setPlaceholderText(self.tr("Filter by filename"))
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self.apply_filter)
        layout.addWidget(self.filter_edit)

        self.stats_label: QtWidgets.QLabel = QtWidgets.QLabel(body)
        self.stats_label.setObjectName("photoSelectionStats")
        self.stats_label.setWordWrap(True)
        layout.addWidget(self.stats_label)

        self.photo_list: QtWidgets.QTreeWidget = QtWidgets.QTreeWidget(body)
        self.photo_list.setObjectName("photoSelectionList")
        self.photo_list.setRootIsDecorated(False)
        self.photo_list.setUniformRowHeights(True)
        self.photo_list.setHeaderLabels(
            [self.tr("Photo"), self.tr("Dots"), self.tr("Change")]
        )
        header: QtWidgets.QHeaderView = self.photo_list.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(
            PHOTO_COLUMN, QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        for column in (DOTS_COLUMN, CHANGE_COLUMN):
            header.setSectionResizeMode(
                column, QtWidgets.QHeaderView.ResizeMode.ResizeToContents
            )
        self.photo_list.setTextElideMode(QtCore.Qt.TextElideMode.ElideMiddle)
        self.photo_list.itemChanged.connect(self._item_changed)
        self.photo_list.currentItemChanged.connect(self._current_changed)
        self.photo_list.itemActivated.connect(self._open_in_pane)

        self.preview: QtWidgets.QLabel = QtWidgets.QLabel(body)
        self.preview.setObjectName("photoSelectionPreview")
        self.preview.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(120)
        self.preview.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored,
            QtWidgets.QSizePolicy.Policy.Ignored,
        )
        splitter: QtWidgets.QSplitter = QtWidgets.QSplitter(
            QtCore.Qt.Orientation.Vertical, body
        )
        splitter.addWidget(self.photo_list)
        splitter.addWidget(self.preview)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter, 1)

        bulk: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.include_button: QtWidgets.QPushButton = self._button(
            self.tr("Include filtered"), lambda: self.set_filtered(True), bulk
        )
        self.exclude_button: QtWidgets.QPushButton = self._button(
            self.tr("Exclude filtered"), lambda: self.set_filtered(False), bulk
        )
        self.invert_button: QtWidgets.QPushButton = self._button(
            self.tr("Invert filtered"), lambda: self.set_filtered(None), bulk
        )
        layout.addLayout(bulk)

        footer: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.restore_button: QtWidgets.QPushButton = self._button(
            self.tr("Restore Original"), self.restore_original, footer
        )
        footer.addStretch(1)
        self.save_button: QtWidgets.QPushButton = self._button(
            self.tr("Save As…"), self.save_as, footer
        )
        layout.addLayout(footer)
        self.setWidget(body)

        self.canvas.photo_selection_changed.connect(self.refresh)
        self.canvas.update_point_count.connect(self._update_dots)
        self.canvas.image_loaded.connect(lambda *_: self._mark_current())
        self.visibilityChanged.connect(lambda visible: visible and self.refresh())
        self.refresh()

    def _button(
        self,
        text: str,
        handler: Callable[[], object],
        row: QtWidgets.QHBoxLayout,
    ) -> QtWidgets.QPushButton:
        """Add a compact push button to a row.

        Args:
            text: Button label.
            handler: Slot run when the button is clicked.
            row: Layout receiving the button.

        Returns:
            The new button.
        """
        button: QtWidgets.QPushButton = QtWidgets.QPushButton(text, self)
        button.clicked.connect(lambda _checked=False: handler())
        row.addWidget(button)
        return button

    # ----------------------------------------------------------------- state

    def project_names(self) -> list[str]:
        """Return every project photo in filename order."""
        return self.canvas.project_image_names(all_photos=True)

    def original_names(self) -> set[str]:
        """Return the photos in the original selection, or all photos."""
        selection: PhotoSelection | None = self.canvas.photo_selection
        original: PhotoSelection | None = selection.original if selection else None
        return set(original.names) if original else set(self.project_names())

    def included_names(self) -> set[str]:
        """Return the photos currently in scope."""
        selection: PhotoSelection | None = self.canvas.photo_selection
        return set(selection.names) if selection else set(self.project_names())

    def is_edited(self) -> bool:
        """Return whether the working selection differs from its original."""
        selection: PhotoSelection | None = self.canvas.photo_selection
        return selection is not None and selection.description == EDITED_DESCRIPTION

    def _exists(self, name: str) -> bool:
        """Return whether a project photo is present in the working folder."""
        return os.path.isfile(os.path.join(self.canvas.directory, name))

    def _dot_total(self, name: str) -> int:
        """Return the number of count dots on one photo."""
        return sum(len(points) for points in self.canvas.points.get(name, {}).values())

    # --------------------------------------------------------------- display

    def refresh(self) -> None:
        """Rebuild the list from the project and the active selection."""
        if not self.isVisible() and self.photo_list.topLevelItemCount():
            # Rebuilt when shown; keeps large projects cheap while hidden.
            self._update_actions()
            return
        included: set[str] = self.included_names()
        names: list[str] = self.project_names()
        existing: list[str] = [
            self.photo_list.topLevelItem(index).text(PHOTO_COLUMN)
            for index in range(self.photo_list.topLevelItemCount())
        ]
        if existing == names:
            # Same photos: update rows in place. Rebuilding here would delete
            # the row whose checkbox signal is still being delivered.
            self._populating = True
            try:
                for index in range(self.photo_list.topLevelItemCount()):
                    item: QtWidgets.QTreeWidgetItem = self.photo_list.topLevelItem(
                        index
                    )
                    item.setCheckState(
                        PHOTO_COLUMN,
                        (
                            QtCore.Qt.CheckState.Checked
                            if item.text(PHOTO_COLUMN) in included
                            else QtCore.Qt.CheckState.Unchecked
                        ),
                    )
                    self._style_item(item)
            finally:
                self._populating = False
            self._mark_current()
            self._update_stats()
            self._update_actions()
            return
        current: QtWidgets.QTreeWidgetItem | None = self.photo_list.currentItem()
        current_name: str = current.text(PHOTO_COLUMN) if current else ""
        scroll: int = self.photo_list.verticalScrollBar().value()
        self._populating = True
        try:
            self.photo_list.clear()
            for name in names:
                item = QtWidgets.QTreeWidgetItem([name, "", ""])
                item.setToolTip(PHOTO_COLUMN, name)
                flags: QtCore.Qt.ItemFlag = (
                    QtCore.Qt.ItemFlag.ItemIsEnabled
                    | QtCore.Qt.ItemFlag.ItemIsSelectable
                )
                if self._exists(name):
                    flags |= QtCore.Qt.ItemFlag.ItemIsUserCheckable
                else:
                    item.setToolTip(PHOTO_COLUMN, self.tr("{} is missing").format(name))
                item.setFlags(flags)
                item.setCheckState(
                    PHOTO_COLUMN,
                    (
                        QtCore.Qt.CheckState.Checked
                        if name in included
                        else QtCore.Qt.CheckState.Unchecked
                    ),
                )
                self.photo_list.addTopLevelItem(item)
                self._style_item(item)
        finally:
            self._populating = False
        self.apply_filter(self.filter_edit.text())
        if current_name:
            matches: list[QtWidgets.QTreeWidgetItem] = self.photo_list.findItems(
                current_name, QtCore.Qt.MatchFlag.MatchExactly, PHOTO_COLUMN
            )
            if matches:
                self.photo_list.setCurrentItem(matches[0])
        self.photo_list.verticalScrollBar().setValue(scroll)
        self._mark_current()
        self._update_stats()
        self._update_actions()

    def _style_item(self, item: QtWidgets.QTreeWidgetItem) -> None:
        """Show inclusion, change markers, and dots on excluded photos.

        Args:
            item: Row to style from its check state.
        """
        name: str = item.text(PHOTO_COLUMN)
        included: bool = item.checkState(PHOTO_COLUMN) == QtCore.Qt.CheckState.Checked
        original: bool = name in self.original_names()
        dots: int = self._dot_total(name)
        palette: QtGui.QPalette = self.photo_list.palette()
        text: QtGui.QBrush = palette.text()
        dim: QtGui.QBrush = palette.brush(
            QtGui.QPalette.ColorGroup.Disabled, QtGui.QPalette.ColorRole.Text
        )
        for column in range(3):
            item.setForeground(column, text if included else dim)
        item.setText(DOTS_COLUMN, str(dots))
        item.setToolTip(DOTS_COLUMN, "")
        if not included and dots:
            # Subtle warning: these dots leave the selected-photo exports.
            item.setForeground(DOTS_COLUMN, QtGui.QBrush(QtGui.QColor(214, 140, 0)))
            item.setToolTip(
                DOTS_COLUMN,
                self.tr(
                    "Excluded photo with {} dots. They stay in the project but "
                    "are left out of selected-photo exports."
                ).format(dots),
            )
        change: str = ""
        if included and not original:
            change = "+"
        elif original and not included:
            change = "−"
        item.setText(CHANGE_COLUMN, change)
        item.setTextAlignment(DOTS_COLUMN, QtCore.Qt.AlignmentFlag.AlignRight)
        item.setTextAlignment(CHANGE_COLUMN, QtCore.Qt.AlignmentFlag.AlignCenter)

    def _mark_current(self) -> None:
        """Bold the photo shown in the main pane."""
        current: str = self.canvas.current_image_name or ""
        # Font changes emit itemChanged; they are not selection edits.
        populating: bool = self._populating
        self._populating = True
        try:
            for index in range(self.photo_list.topLevelItemCount()):
                item: QtWidgets.QTreeWidgetItem = self.photo_list.topLevelItem(index)
                font: QtGui.QFont = item.font(PHOTO_COLUMN)
                font.setBold(item.text(PHOTO_COLUMN) == current)
                item.setFont(PHOTO_COLUMN, font)
        finally:
            self._populating = populating

    def _update_dots(self, image_name: str, _class_name: str, _count: int) -> None:
        """Refresh one row's dot total after a count edit.

        Args:
            image_name: Photo whose dots changed.
            _class_name: Unused class name from the canvas signal.
            _count: Unused class count from the canvas signal.
        """
        matches: list[QtWidgets.QTreeWidgetItem] = self.photo_list.findItems(
            image_name, QtCore.Qt.MatchFlag.MatchExactly, PHOTO_COLUMN
        )
        if matches:
            self._populating = True
            try:
                self._style_item(matches[0])
            finally:
                self._populating = False

    def _update_stats(self) -> None:
        """Summarize the working selection against its original."""
        total: int = len(self.project_names())
        included: set[str] = self.included_names()
        original: set[str] = self.original_names()
        selection: PhotoSelection | None = self.canvas.photo_selection
        has_original: bool = selection is not None and selection.original is not None
        added: int = len(included - original)
        removed: int = len(original - included)
        parts: list[str] = [
            self.tr("Included {}").format(len(included)),
            self.tr("Excluded {}").format(total - len(included)),
            self.tr("Total {}").format(total),
            (
                self.tr("Imported {}").format(len(original))
                if has_original
                else self.tr("Original: all photos")
            ),
            self.tr("Changes {} (+{} −{})").format(added + removed, added, removed),
        ]
        self.stats_label.setText(" · ".join(parts))

    def _update_actions(self) -> None:
        """Enable the buttons that apply to the current state."""
        has_photos: bool = bool(self.canvas.points)
        for button in (self.include_button, self.exclude_button, self.invert_button):
            button.setEnabled(has_photos)
        self.restore_button.setEnabled(self.is_edited())
        self.save_button.setEnabled(self.is_edited())

    def apply_filter(self, text: str) -> None:
        """Hide rows whose filename does not contain the filter text.

        Args:
            text: Case-insensitive filename fragment.
        """
        needle: str = text.strip().casefold()
        for index in range(self.photo_list.topLevelItemCount()):
            item: QtWidgets.QTreeWidgetItem = self.photo_list.topLevelItem(index)
            item.setHidden(bool(needle) and needle not in item.text(0).casefold())

    # --------------------------------------------------------------- editing

    def _checked_names(self) -> set[str]:
        """Return the photos checked in the list."""
        return {
            item.text(PHOTO_COLUMN)
            for item in (
                self.photo_list.topLevelItem(index)
                for index in range(self.photo_list.topLevelItemCount())
            )
            if item.checkState(PHOTO_COLUMN) == QtCore.Qt.CheckState.Checked
        }

    def _item_changed(self, item: QtWidgets.QTreeWidgetItem, column: int) -> None:
        """Apply a single checkbox change immediately.

        Args:
            item: Row whose state changed.
            column: Changed column; only the photo column carries a checkbox.
        """
        if self._populating or column != PHOTO_COLUMN:
            return
        checked: set[str] = self._checked_names()
        # Only a changed checkbox is an edit; other item changes are cosmetic.
        if checked != self.included_names():
            self.apply_names(checked)

    def set_filtered(self, include: bool | None) -> None:
        """Include, exclude, or invert every row the filter shows.

        Args:
            include: True to include, False to exclude, None to invert.
        """
        names: set[str] = self.included_names()
        for index in range(self.photo_list.topLevelItemCount()):
            item: QtWidgets.QTreeWidgetItem = self.photo_list.topLevelItem(index)
            name: str = item.text(PHOTO_COLUMN)
            if item.isHidden() or not self._exists(name):
                continue
            wanted: bool = (name not in names) if include is None else include
            if wanted:
                names.add(name)
            else:
                names.discard(name)
        self.apply_names(names)

    def apply_names(self, names: set[str]) -> bool:
        """Make the given photos the working selection.

        Args:
            names: Photos to include.

        Returns:
            Whether the selection was applied.
        """
        names = {name for name in names if self._exists(name)}
        if not names:
            self._notice(self.tr("Keep at least one photo in the selection."))
            self.refresh()
            return False
        current: PhotoSelection | None = self.canvas.photo_selection
        selection: PhotoSelection | None = edited_selection(names, current)
        if (current is None or current.original is None) and names == set(
            self.project_names()
        ):
            # Back to every photo with no imported original: no filter at all.
            selection = None
        try:
            applied: bool = self.widget.apply_photo_selection(selection)
        except ValueError as error:
            self._notice(str(error).splitlines()[0])
            applied = False
        if not applied:
            # A pending sketch or invalid photo keeps the previous scope.
            self.refresh()
        return applied

    def restore_original(self) -> bool:
        """Return to the imported selection, or to all photos.

        Returns:
            Whether the original scope is active.
        """
        selection: PhotoSelection | None = self.canvas.photo_selection
        if selection is None:
            return True
        return self.widget.apply_photo_selection(selection.original)

    def save_as(self) -> Path | None:
        """Save the working selection as a new JSON file.

        Returns:
            The written file, or None when cancelled or refused.
        """
        selection: PhotoSelection | None = self.canvas.photo_selection
        if selection is None:
            return None
        suggested: Path = default_save_path(selection, self.canvas.directory)
        file_name: str
        file_name, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            self.tr("Save Photo Selection"),
            str(suggested),
            self.tr("JSON files (*.json)"),
        )
        if not file_name:
            return None
        target: Path = Path(file_name)
        if target.suffix.casefold() != ".json":
            target = target.with_name(target.name + ".json")
        try:
            check_save_target(target, selection)
            saved: PhotoSelection = write_photo_selection(
                target, selection, self.project_names(), __version__
            )
        except (OSError, ValueError) as error:
            QtWidgets.QMessageBox.warning(self, self.tr("Photo Selection"), str(error))
            return None
        # The saved file becomes the working source; its original is kept.
        self.widget.apply_photo_selection(saved)
        self._notice(self.tr("Saved {}").format(target.name))
        return target

    # --------------------------------------------------------------- preview

    def _current_changed(
        self,
        current: QtWidgets.QTreeWidgetItem | None,
        _previous: QtWidgets.QTreeWidgetItem | None,
    ) -> None:
        """Preview the highlighted photo without loading it into a pane.

        Args:
            current: Highlighted row.
            _previous: Previously highlighted row.
        """
        name: str = current.text(PHOTO_COLUMN) if current else ""
        if name == self._preview_name:
            return
        self._preview_name = name
        self._preview_image = None
        self.preview.setPixmap(QtGui.QPixmap())
        self.preview.setText("")
        if not name:
            return
        reader: QtGui.QImageReader = QtGui.QImageReader(
            os.path.join(self.canvas.directory, name)
        )
        # Match DDG's canvas, which shows photos in stored pixel orientation.
        reader.setAutoTransform(False)
        size: QtCore.QSize = reader.size()
        if size.isValid():
            # Decode at reduced size; full survey frames are 20+ megapixels.
            reader.setScaledSize(
                size.scaled(
                    PREVIEW_EDGE,
                    PREVIEW_EDGE,
                    QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                )
            )
        image: QtGui.QImage = reader.read()
        if image.isNull():
            self.preview.setText(self.tr("No preview"))
            return
        self._preview_image = image
        self._fit_preview()

    def _fit_preview(self) -> None:
        """Scale the decoded preview to the label."""
        image: QtGui.QImage | None = self._preview_image
        if image is None or not self._preview_name:
            return
        self.preview.setPixmap(
            QtGui.QPixmap.fromImage(image).scaled(
                self.preview.size(),
                QtCore.Qt.AspectRatioMode.KeepAspectRatio,
                QtCore.Qt.TransformationMode.SmoothTransformation,
            )
        )

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        """Keep the preview fitted when the pane changes size.

        Args:
            event: Qt resize event.
        """
        super().resizeEvent(event)
        self._fit_preview()

    def _open_in_pane(self, item: QtWidgets.QTreeWidgetItem, _column: int) -> None:
        """Open an included photo in the active pane on double-click or Enter.

        Args:
            item: Activated row.
            _column: Activated column.
        """
        name: str = item.text(PHOTO_COLUMN)
        if self.canvas.photo_in_scope(name) and self._exists(name):
            self.widget.load_active_image(name)
        else:
            self._notice(self.tr("Include {} to open it in a pane.").format(name))

    def _notice(self, message: str) -> None:
        """Show a short status-bar message through the canvas.

        Args:
            message: Text to show.
        """
        self.canvas.status_message.emit(message)
