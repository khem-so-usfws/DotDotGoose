"""Pane-local display adjustments and counting-workspace feedback."""

from __future__ import annotations

import json
import os
from datetime import datetime
from time import monotonic
from pathlib import Path
from typing import TYPE_CHECKING

from PyQt6 import QtCore, QtGui, QtWidgets

from .canvas import Canvas
from .central_graphics_view import CentralGraphicsView, InteractionMode
from .compare_pane import ComparePane, unfinished_notice

if TYPE_CHECKING:
    from .central_widget import CentralWidget
    from .workspace_controls import WorkspaceControls


class EnhancePanel(QtWidgets.QWidget):
    """Live brightness and contrast for the photo in one view.

    Values apply as the sliders move (coalesced to one redraw per pause), so
    there is no Apply step.  Each view's Enhance button owns a panel bound to
    that view; a panel without a bound view follows the active view.
    """

    def __init__(
        self,
        owner: WorkspaceFeedback,
        parent: QtWidgets.QWidget,
        pane: ComparePane | None = None,
    ) -> None:
        """Build the sliders, Show Original, and Reset.

        Args:
            owner: Workspace coordinator that performs the redraw.
            parent: Owner widget, usually the view's Enhance popup menu.
            pane: View the panel adjusts, or None to follow the active view.
        """
        super().__init__(parent)
        self.owner: WorkspaceFeedback = owner
        self.pane: ComparePane | None = pane
        layout: QtWidgets.QFormLayout = QtWidgets.QFormLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        self.target: QtWidgets.QLabel = QtWidgets.QLabel(self)
        layout.addRow(self.target)
        self.brightness: QtWidgets.QSlider = self._slider(-100, 128)
        self.contrast: QtWidgets.QSlider = self._slider(-100, 100)
        layout.addRow("Brightness", self.brightness)
        layout.addRow("Contrast", self.contrast)
        self.original: QtWidgets.QCheckBox = QtWidgets.QCheckBox("Show Original", self)
        reset: QtWidgets.QPushButton = QtWidgets.QPushButton("Reset", self)
        reset.setAutoDefault(False)
        row: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        row.addWidget(self.original)
        row.addStretch(1)
        row.addWidget(reset)
        layout.addRow(row)
        # Large photos redraw slowly; apply once the slider pauses.
        self.timer: QtCore.QTimer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(120)
        self.timer.timeout.connect(self.apply)
        self.brightness.valueChanged.connect(lambda _value: self.timer.start())
        self.contrast.valueChanged.connect(lambda _value: self.timer.start())
        self.original.toggled.connect(lambda _checked: self.preview())
        reset.clicked.connect(self.reset)

    def _slider(self, minimum: int, maximum: int) -> QtWidgets.QSlider:
        """Create one adjustment slider.

        Args:
            minimum: Lowest value.
            maximum: Highest value.

        Returns:
            Horizontal slider with a neutral value of 0.
        """
        slider: QtWidgets.QSlider = QtWidgets.QSlider(
            QtCore.Qt.Orientation.Horizontal, self
        )
        slider.setRange(minimum, maximum)
        slider.setMinimumWidth(180)
        return slider

    def active(self) -> tuple[ComparePane, Canvas] | None:
        """Return the panel's view and scene when that view shows a photo."""
        view: CentralGraphicsView = (
            self.pane.graphics_view
            if self.pane is not None
            else self.owner.widget._active_annotation_context()[1]
        )
        for pane, canvas in self.owner.panes:
            if pane.graphics_view is view and canvas.current_image_name:
                return pane, canvas
        return None

    @staticmethod
    def photo_key(canvas: Canvas) -> str:
        """Return the enhancement-memory key of a scene's displayed photo.

        Args:
            canvas: Scene showing the photo.

        Returns:
            Normalized photo path.
        """
        return canvas.enhancement_key(str(canvas.image_cache["file_name"]))

    def sync(self) -> None:
        """Show the active view's stored values without redrawing."""
        target: tuple[ComparePane, Canvas] | None = self.active()
        self.setEnabled(target is not None)
        values: tuple[int, int] = (0, 0)
        if target is not None:
            pane, canvas = target
            values = canvas.enhancements.get(self.photo_key(canvas), (0, 0))
            self.target.setText(f"{pane.label.text()} · {canvas.current_image_name}")
        else:
            self.target.setText("No image in the active view")
        for slider, value in ((self.brightness, values[0]), (self.contrast, values[1])):
            blocker: QtCore.QSignalBlocker = QtCore.QSignalBlocker(slider)
            slider.setValue(value)
            del blocker
        blocker = QtCore.QSignalBlocker(self.original)
        self.original.setChecked(False)
        del blocker

    def apply(self) -> None:
        """Store and draw the slider values on the active view's photo."""
        target: tuple[ComparePane, Canvas] | None = self.active()
        if target is None:
            return
        pane, canvas = target
        path: str = self.photo_key(canvas)
        values: tuple[int, int] = (self.brightness.value(), self.contrast.value())
        if (
            canvas.enhancements.get(path, (0, 0)) == values
            and not self.original.isChecked()
        ):
            return
        canvas.enhancements[path] = values
        blocker: QtCore.QSignalBlocker = QtCore.QSignalBlocker(self.original)
        self.original.setChecked(False)
        del blocker
        self.owner.adjust_image(pane, canvas, values)

    def reset(self) -> None:
        """Return the active view's photo to its original pixels."""
        for slider in (self.brightness, self.contrast):
            slider.setValue(0)
        self.timer.stop()
        self.apply()

    def preview(self) -> None:
        """Temporarily show original pixels while Show Original is checked."""
        target: tuple[ComparePane, Canvas] | None = self.active()
        if target is None:
            return
        pane, canvas = target
        values: tuple[int, int] = (
            (0, 0)
            if self.original.isChecked()
            else canvas.enhancements.get(self.photo_key(canvas), (0, 0))
        )
        self.owner.adjust_image(pane, canvas, values)


class WorkspaceFeedback(QtCore.QObject):
    """Coordinate view memory, explicit pane feedback, and recovery snapshots."""

    def __init__(self, widget: CentralWidget) -> None:
        """Attach feedback to the existing workspace without owning project data.

        Args:
            widget: Fully initialized counting workspace.
        """
        super().__init__(widget)
        self.widget: CentralWidget = widget
        self.controls: WorkspaceControls | None = None
        self.transfer_mode: InteractionMode | None = None
        self.last_tool_view: CentralGraphicsView | None = None
        self.notice: str = ""
        self.notice_timer: QtCore.QTimer = QtCore.QTimer(self)
        self.notice_timer.setSingleShot(True)
        self.last_save: str = ""
        self.save_notice_until: float = 0.0
        self.save_error: bool = False
        self.recovery_text: str = "Recovery snapshots every 2 minutes"
        self.states: dict[
            tuple[int, str], tuple[QtGui.QTransform, QtCore.QPointF, int]
        ] = {}
        self.paths: dict[int, str] = {}
        self.panes: tuple[tuple[ComparePane, Canvas], ...] = tuple(
            widget.image_panes.values()
        )
        # Each view has its own Enhance button with live sliders.
        widget.point_widget.groupBox.hide()
        self.enhance_panels: dict[ComparePane, EnhancePanel] = {}
        for pane, _canvas in self.panes:
            self.add_enhance_button(pane)
        for pane, canvas in self.panes:
            view: CentralGraphicsView = pane.graphics_view
            canvas.image_about_to_change.connect(lambda v=view: self.remember(v))
            canvas.image_loaded.connect(
                lambda directory, name, v=view: self.restore(v, directory, name)
            )
            view.annotation_mode_changed.connect(
                lambda mode, v=view: self.tool_changed(v, mode)
            )
            view.annotation_cancel_requested.connect(self.cancel_transfer)
        self.save_label: QtWidgets.QLabel = QtWidgets.QLabel(widget)
        self.save_label.setWordWrap(False)
        self.save_label.hide()
        self.recover_button: QtWidgets.QPushButton = QtWidgets.QPushButton(
            widget.point_widget
        )
        self.recover_button.setText("Recover…")
        self.recover_button.setIcon(QtGui.QIcon("icons:recover.svg"))
        self.recover_button.setIconSize(widget.point_widget.pushButtonSave.iconSize())
        self.recover_button.setStyleSheet("text-align: left;")
        recovery_menu: QtWidgets.QMenu = QtWidgets.QMenu(self.recover_button)
        recovery_menu.addAction("Open Recovery Snapshot…", self.recover)
        recovery_menu.addAction("Open Recovery Directory", self.open_recovery_folder)
        recovery_menu.aboutToShow.connect(self.update_recovery_menu)
        self.recover_button.setMenu(recovery_menu)
        widget.point_widget.gridLayout_4.addWidget(self.recover_button, 7, 1)
        widget.canvas.save_finished.connect(self.saved)
        widget.canvas.points_loaded.connect(self.project_loaded)
        self.feedback_timer: QtCore.QTimer = QtCore.QTimer(self)
        self.feedback_timer.timeout.connect(self.refresh)
        self.feedback_timer.start(250)
        self.recovery_timer: QtCore.QTimer = QtCore.QTimer(self)
        self.recovery_timer.timeout.connect(self.write_recovery)
        self.recovery_timer.start(120000)
        self.refresh()

    def adjust_image(
        self, pane: ComparePane, canvas: Canvas, values: tuple[int, int]
    ) -> None:
        """Redraw enhanced pixels while preserving the view and dot selection.

        Args:
            pane: Target pane.
            canvas: Target scene.
            values: Brightness and contrast values.
        """
        view: CentralGraphicsView = pane.graphics_view
        if view.has_annotation_draft():
            self.notice = "Finish (Enter) or cancel (Esc) the shape before enhancing."
            self.refresh()
            return
        self.remember(view)
        navigator: QtGui.QImage = QtGui.QImage(view.navigator_image)
        navigator_size: QtCore.QSize = QtCore.QSize(view.navigator_source_size)
        selected: list[tuple[str, QtCore.QPointF]] = list(canvas.selection)
        canvas.generate_lookup_table(*values)
        canvas.redraw_image()
        canvas.selection = selected
        canvas.display_points()
        self.restore(view, canvas.directory, canvas.current_image_name or "")
        view.navigator_path = str(canvas.image_cache["file_name"])
        view.navigator_image = navigator
        view.navigator_source_size = navigator_size
        view.viewport().update()

    def remember(self, view: CentralGraphicsView) -> None:
        """Capture the displayed image's transform and source-space center.

        Args:
            view: View about to change images or redraw.
        """
        key: int = id(view)
        path: str = self.paths.get(key, "")
        if path and view.scene() is not None:
            self.states[(key, path)] = (
                QtGui.QTransform(view.transform()),
                view.mapToScene(view.viewport().rect().center()),
                view.rotation_degrees,
            )

    def restore(self, view: CentralGraphicsView, directory: str, name: str) -> None:
        """Restore a previously visited image in this pane during this session.

        Args:
            view: Target image view.
            directory: Source directory.
            name: Source basename.
        """
        self.cancel_transfer()
        if self.controls is not None:
            self.controls.restore_tool(view)
        key: int = id(view)
        path: str = os.path.join(directory, name) if name else ""
        self.paths[key] = path
        state: tuple[QtGui.QTransform, QtCore.QPointF, int] | None = self.states.get(
            (key, path)
        )
        if state is not None:
            view.rotation_degrees = state[2]
            view.setTransform(state[0])
            view.centerOn(state[1])
            # Scrollbar visibility settles after the image-load signal returns.
            QtCore.QTimer.singleShot(
                0, lambda v=view, p=path, saved=state: self.settle_view(v, p, saved)
            )
        self.refresh()

    def settle_view(
        self,
        view: CentralGraphicsView,
        path: str,
        state: tuple[QtGui.QTransform, QtCore.QPointF, int],
    ) -> None:
        """Center a restored image after pending scrollbar layout changes.

        Args:
            view: Target view.
            path: Image whose restore was queued.
            state: Saved transform, center, and rotation.
        """
        if self.paths.get(id(view)) == path and view.transform() == state[0]:
            view.centerOn(state[1])

    def tool_changed(self, view: CentralGraphicsView, mode: str) -> None:
        """Remember the last drawing tool for a direct handoff between panes.

        Args:
            view: Tool owner.
            mode: New interaction mode.
        """
        if self.controls is not None:
            self.controls.refresh()
            return
        if mode in {"point", "line", "polygon"}:
            self.transfer_mode = InteractionMode(mode)
            self.last_tool_view = view
        elif mode == "select":
            self.cancel_transfer()
        self.refresh()

    def cancel_transfer(self) -> None:
        """Return subsequent pane clicks to ordinary counting after Escape."""
        self.transfer_mode = None
        self.last_tool_view = None
        self.notice = ""

    def transfer_tool(self, target: CentralGraphicsView) -> None:
        """Start the last drawing tool on a different pane's first click.

        Args:
            target: Pane receiving a drawing click.
        """
        if self.controls is not None:
            self.controls.claim(target)
            return
        source: CentralGraphicsView | None = self.last_tool_view
        if source is None or source is target or self.transfer_mode is None:
            return
        if source.line_points or source.polygon_points:
            target.annotation_target_blocked = True
            label: str = next(
                (
                    pane.label.text()
                    for pane, _c in self.panes
                    if pane.graphics_view is source
                ),
                "another view",
            )
            self.notice = unfinished_notice(label)
            self.refresh()
            return
        mode: InteractionMode = self.transfer_mode
        self.notice = ""
        self.widget._handoff_annotation_tool(target)
        self.widget._start_annotation_mode_on_view(target, mode)

    def add_enhance_button(self, pane: ComparePane) -> None:
        """Give a view an Enhance button whose popup adjusts that view.

        Args:
            pane: View receiving the button.
        """
        menu: QtWidgets.QMenu = QtWidgets.QMenu(pane)
        panel: EnhancePanel = EnhancePanel(self, menu, pane)
        holder: QtWidgets.QWidgetAction = QtWidgets.QWidgetAction(menu)
        holder.setDefaultWidget(panel)
        menu.addAction(holder)
        menu.aboutToShow.connect(pane.graphics_view.view_activated.emit)
        menu.aboutToShow.connect(panel.sync)
        action: QtGui.QAction = QtGui.QAction(self.tr("Enhance"), pane)
        pane.enhance_action = action
        pane.enhance_button = pane.add_control(action, menu)
        self.enhance_panels[pane] = panel

    def flash(self, message: str, duration: int = 6000) -> None:
        """Show a short notice in the status bar, then clear it.

        Args:
            message: Notice text.
            duration: Milliseconds before the notice clears.
        """
        self.notice = message
        self.refresh()
        # An owned timer dies with the workspace, unlike a bare singleShot.
        self.notice_timer.stop()
        try:
            self.notice_timer.timeout.disconnect()
        except TypeError:
            pass
        self.notice_timer.timeout.connect(lambda: self.clear_notice(message))
        self.notice_timer.start(duration)

    def clear_notice(self, message: str) -> None:
        """Clear a flashed notice unless a newer one replaced it.

        Args:
            message: Notice that was flashed.
        """
        if self.notice == message:
            self.notice = ""
            self.refresh()

    @staticmethod
    def clear_selection(canvas: Canvas) -> None:
        """Clear count-dot selection without altering project data.

        Args:
            canvas: Selected-dot owner.
        """
        canvas.selection = []
        canvas.display_points()

    def saved(self, path: str, success: bool) -> None:
        """Show a confirmed save result rather than only a saving animation.

        Args:
            path: Requested destination.
            success: Whether the atomic save committed.
        """
        self.save_error = not success
        if success:
            self.last_save = f"{Path(path).name} at {datetime.now():%H:%M:%S}"
            self.save_notice_until = monotonic() + 5.0
            for _pane, canvas in self.panes:
                canvas.dirty = False
        self.refresh()

    def refresh(self) -> None:
        """Update lightweight feedback without redrawing image scenes."""
        if self.controls is not None:
            self.controls.refresh()
            return
        # Without shared controls (standalone widget), only mark the active view.
        for index, (pane, _canvas) in enumerate(self.panes):
            active: bool = (index == 1) == (
                self.widget._last_active_view_name == "reference"
            )
            color: str = "#438ac7" if active else "palette(mid)"
            style: str = f"QFrame#{pane.objectName()} {{ border: 2px solid {color}; }}"
            if pane.styleSheet() != style:
                pane.setStyleSheet(style)
        dirty: bool = self.widget.canvas.dirty
        state: str = "Unsaved changes" if dirty else "No unsaved point/field changes"
        if self.save_error:
            state = "Save failed — changes remain unsaved"
        elif self.last_save:
            state += " · Last saved " + self.last_save
        self.save_label.setText(
            " · ".join(
                part for part in (state, self.recovery_text, self.notice) if part
            )
        )

    def write_recovery(self) -> None:
        """Atomically snapshot unsaved points/fields beside the source images."""
        canvas: Canvas = self.widget.canvas
        if not canvas.dirty or not canvas.directory:
            return
        stem: str = (
            Path(canvas.previous_file_name).stem + "."
            if canvas.previous_file_name
            else ""
        )
        path: Path = Path(canvas.directory) / f".{stem}ddg-recovery.pnt"
        # Keep the preceding snapshot too, so a later mistake does not replace
        # the only recovery copy. Ordinary saves never remove recovery files.
        previous: Path = path.with_name(path.stem + "-previous.pnt")
        try:
            package, _count = canvas.package_points()
            payload: bytes = json.dumps(package, indent=2).encode("utf-8")
            if path.exists():
                old: bytes = path.read_bytes()
                self.atomic_snapshot(previous, old)
            self.atomic_snapshot(path, payload)
            self.recovery_text = (
                f"Recovery snapshot {datetime.now():%H:%M:%S} ({path.name})"
            )
        except (OSError, ValueError, TypeError) as error:
            self.recovery_text = f"Recovery failed: {error}"
        self.refresh()

    def project_loaded(self, survey_id: str) -> None:
        """Clear feedback belonging to the preceding project.

        Args:
            survey_id: Newly loaded survey identifier.
        """
        del survey_id
        self.last_save = ""
        self.save_notice_until = 0.0
        self.save_error = False
        self.cancel_transfer()
        self.states.clear()
        self.paths.clear()
        self.recovery_text = "Recovery snapshots every 2 minutes"
        self.refresh()

    def open_recovery_folder(self) -> None:
        """Open the current image folder, where recovery snapshots are stored."""
        directory: str = self.widget.canvas.directory
        if directory and not QtGui.QDesktopServices.openUrl(
            QtCore.QUrl.fromLocalFile(directory)
        ):
            self.notice = "Could not open the recovery directory."
            self.refresh()

    def update_recovery_menu(self) -> None:
        """Show existing snapshot details without adding permanent layout space."""
        directory: str = self.widget.canvas.directory
        snapshots: list[Path] = (
            list(Path(directory).glob(".*ddg-recovery*.pnt")) if directory else []
        )
        latest: Path | None = (
            max(snapshots, key=lambda path: path.stat().st_mtime) if snapshots else None
        )
        description: str = (
            "Latest snapshot: "
            + datetime.fromtimestamp(latest.stat().st_mtime).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            if latest
            else "No recovery snapshot in the current image directory"
        )
        menu: QtWidgets.QMenu = self.recover_button.menu()
        menu.setToolTipsVisible(True)
        menu.actions()[0].setText(
            "Open Recovery Snapshot…"
            + (
                " ("
                + datetime.fromtimestamp(latest.stat().st_mtime).strftime("%H:%M")
                + ")"
                if latest
                else ""
            )
        )
        menu.actions()[0].setToolTip(
            description + ("\n" + str(latest) if latest else "")
        )
        menu.actions()[0].setEnabled(bool(directory))
        menu.actions()[1].setEnabled(bool(directory))

    def recover(self) -> None:
        """Open a snapshot through the normal point-file loader after save checks."""
        canvas: Canvas = self.widget.canvas
        workspace = self.widget.image_workspace
        if workspace is not None and not workspace.can_switch():
            return
        if not canvas.directory or not canvas.dirty_data_check():
            return
        path: str
        path, _filter = QtWidgets.QFileDialog.getOpenFileName(
            self.widget,
            "Recover snapshot",
            canvas.directory,
            "Recovery point files (*ddg-recovery*.pnt);;Point files (*.pnt)",
        )
        if not path:
            return
        try:
            # Validate the payload before the legacy loader resets the project.
            payload: object = json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(payload, dict) or not {
                "points",
                "classes",
                "colors",
                "metadata",
            }.issubset(payload):
                raise ValueError("Not a complete point-file snapshot")
            canvas.load_points(path)
            canvas.previous_file_name = None
            canvas.dirty = True
            self.notice = "Recovery loaded. Save As to choose your project file."
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.notice = f"Recovery could not be opened: {error}"
        self.refresh()

    @staticmethod
    def atomic_snapshot(path: Path, payload: bytes) -> None:
        """Commit a complete recovery file without changing save/dirty state.

        Args:
            path: Destination path.
            payload: Serialized project bytes.

        Raises:
            OSError: If the snapshot could not be committed.
        """
        output: QtCore.QSaveFile = QtCore.QSaveFile(str(path))
        if not output.open(QtCore.QIODevice.OpenModeFlag.WriteOnly):
            raise OSError(output.errorString())
        if output.write(payload) != len(payload):
            output.cancelWriting()
            raise OSError("Incomplete recovery write")
        if not output.commit():
            raise OSError(output.errorString())
