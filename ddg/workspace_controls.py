"""Shared toolbar tools, view commands, and compact status feedback."""

from __future__ import annotations

import os
from time import monotonic
from typing import TYPE_CHECKING

from PyQt6 import QtCore, QtGui, QtWidgets

from . import __version__
from .annotations import Annotation, AnnotationShape
from .canvas import Canvas
from .central_graphics_view import CentralGraphicsView, InteractionMode
from .compare_pane import ComparePane, unfinished_notice
from .workspace_feedback import WorkspaceFeedback
from .selection_editor import SelectionEditor
from .shape_editor import ShapeEditor, ShapeTool

if TYPE_CHECKING:
    from .main_window import MainWindow
    from .central_widget import CentralWidget


TOOL_NAMES: dict[InteractionMode, str] = {
    InteractionMode.COUNT: "Count Points",
    InteractionMode.POINT: "Landmark",
    InteractionMode.TEXT_LABEL: "Text Label",
    InteractionMode.LINE: "Line",
    InteractionMode.POLYGON: "Polygon",
    InteractionMode.SELECT: "Select",
}


def tooltip_with_shortcut(action: QtGui.QAction, name: str) -> str:
    """Return a command name with its shortcut, e.g. ``Line (Ctrl+Shift+L)``.

    Args:
        action: Action whose primary shortcut is shown.
        name: Command name.

    Returns:
        Tooltip text with no usage instructions.
    """
    shortcut: str = action.shortcut().toString(
        QtGui.QKeySequence.SequenceFormat.NativeText
    )
    return f"{name} ({shortcut})" if shortcut else name


class WorkspaceControls(QtCore.QObject):
    """Keep toolbar, menu, view interactions, and status feedback synchronized."""

    def __init__(
        self,
        window: MainWindow,
        panels: QtWidgets.QToolBar,
        annotation_actions: dict[InteractionMode, QtGui.QAction],
        navigator_action: QtGui.QAction,
    ) -> None:
        """Attach shared controls to the existing main window.

        Args:
            window: Owning application window.
            panels: Layout toolbar holding Left Panes, Right Panes, and Views.
            annotation_actions: Existing tool actions and shortcuts to reuse.
            navigator_action: Existing shared navigator action.
        """
        super().__init__(window)
        self.window: MainWindow = window
        self.feedback: WorkspaceFeedback = window.centralWidget().workspace_feedback
        self.widget: CentralWidget = self.feedback.widget
        self.mode: InteractionMode = InteractionMode.COUNT
        self.switching: bool = False
        self.feedback.controls = self
        self.panels: QtWidgets.QToolBar = panels
        self.tools_toolbar: QtWidgets.QToolBar = self.toolbar("Tools", "toolsToolbar")
        self.tool_group: QtGui.QActionGroup = QtGui.QActionGroup(self)
        self.tool_group.setExclusive(True)
        self.actions: dict[InteractionMode, QtGui.QAction] = {}
        for mode, label in TOOL_NAMES.items():
            action: QtGui.QAction = annotation_actions.get(mode) or QtGui.QAction(
                label, window
            )
            if mode not in annotation_actions:
                action.triggered.connect(
                    lambda _checked=False, m=mode: self.select_tool(m)
                )
            action.setText(label)
            action.setCheckable(True)
            action.setIconText(label)
            action.setToolTip(tooltip_with_shortcut(action, label))
            action.setIcon(QtGui.QIcon(f"icons:tool_{mode.value}.svg"))
            self.tool_group.addAction(action)
            self.tools_toolbar.addAction(action)
            self.actions[mode] = action
        self.class_combo: QtWidgets.QComboBox = QtWidgets.QComboBox(window)
        self.class_combo.setObjectName("classPicker")
        self.class_combo.setToolTip("Class for new points (1–0)")
        self.class_combo.setSizeAdjustPolicy(
            QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToContents
        )
        self.class_combo.setMinimumContentsLength(10)
        self.class_combo.setFocusPolicy(QtCore.Qt.FocusPolicy.ClickFocus)
        self.class_combo.activated.connect(self.choose_class)
        self.last_shape_tool: ShapeTool = ShapeTool.RESHAPE
        self.shape_default: QtGui.QAction = QtGui.QAction("Edit Shape", window)
        self.shape_default.setCheckable(True)
        self.shape_default.triggered.connect(self.resume_shape_tool)
        self.shape_button: QtWidgets.QToolButton = QtWidgets.QToolButton(
            self.tools_toolbar
        )
        self.shape_button.setObjectName("editShapeButton")
        self.shape_button.setDefaultAction(self.shape_default)
        self.shape_button.setPopupMode(
            QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup
        )
        self.shape_button.setToolButtonStyle(
            QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly
        )
        self.shape_button.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        self.shape_menu: QtWidgets.QMenu = QtWidgets.QMenu(
            "Edit Shape", self.shape_button
        )
        self.shape_button.setMenu(self.shape_menu)
        self.shape_actions: dict[ShapeTool, QtGui.QAction] = {}
        for tool in ShapeTool:
            shape_action: QtGui.QAction = self.shape_menu.addAction(tool.value)
            shape_action.setCheckable(True)
            shape_action.triggered.connect(
                lambda _checked=False, selected=tool: self.start_shape_tool(selected)
            )
            self.shape_actions[tool] = shape_action
        self.snap_action: QtGui.QAction = QtGui.QAction("Snap", window)
        self.snap_action.setCheckable(True)
        self.snap_action.setToolTip("Snap")
        self.snap_action.triggered.connect(self.resume_image_focus)
        self.trace_action: QtGui.QAction = QtGui.QAction("Trace", window)
        self.trace_action.setCheckable(True)
        self.trace_action.setToolTip("Trace")
        self.trace_action.triggered.connect(self.trace)
        self.tools_toolbar.addSeparator()
        self.display_toolbar: QtWidgets.QToolBar = self.toolbar(
            "Display", "displayToolbar"
        )
        self.display_actions: dict[str, QtGui.QAction] = {}
        for name, checkbox, key in (
            ("Points", self.widget.point_widget.checkBoxDisplayPoints, "D"),
            ("Grid", self.widget.point_widget.checkBoxDisplayGrid, "G"),
        ):
            display_action: QtGui.QAction = self.display_toolbar.addAction(name)
            display_action.setCheckable(True)
            display_action.setChecked(checkbox.isChecked())
            display_action.setToolTip(f"{name} ({key})")
            display_action.toggled.connect(checkbox.setChecked)
            checkbox.toggled.connect(display_action.setChecked)
            checkbox.hide()
            self.display_actions[name] = display_action
        self.grid_menu: QtWidgets.QMenu = self.build_grid_menu()
        navigator_action.setText("Navigator")
        navigator_action.setIconText("Navigator")
        navigator_action.setToolTip("Navigator")
        self.display_toolbar.addAction(navigator_action)
        self.display_actions["Navigator"] = navigator_action
        annotations_action: QtGui.QAction = self.display_toolbar.addAction(
            "Annotations"
        )
        annotations_action.setCheckable(True)
        annotations_action.setChecked(True)
        annotations_action.setToolTip("Annotations")
        annotations_action.toggled.connect(self.set_annotations_visible)
        self.display_actions["Annotations"] = annotations_action
        self.editors: dict[CentralGraphicsView, SelectionEditor] = {}
        self.shape_editors: dict[CentralGraphicsView, ShapeEditor] = {}
        for pane, canvas in self.feedback.panes:
            view: CentralGraphicsView = pane.graphics_view
            view.persistent_mode = self.mode
            canvas.image_change_allowed = lambda p=pane, c=canvas: self.can_leave_image(
                p.graphics_view, c
            )
            view.annotation_cancel_requested.connect(
                lambda c=canvas: self.feedback.clear_selection(c)
            )
            self.editors[view] = SelectionEditor(self, view, canvas)
            canvas.show_external_annotation_handles = False
            self.shape_editors[view] = ShapeEditor(self, view, canvas)
            # Middle-button pan must run before the editors' filters.
            view.middle_pan.raise_filter()
        self.save_indicator: QtWidgets.QLabel = self.feedback.save_label
        self.save_indicator.setFixedWidth(
            self.save_indicator.fontMetrics().horizontalAdvance("Unsaved changes") + 24
        )
        self.save_indicator.setMaximumHeight(
            self.window.statusBar().sizeHint().height()
        )
        self.window.statusBar().addPermanentWidget(self.save_indicator)
        self.save_indicator.show()
        self.select_tool(InteractionMode.COUNT)
        self.widget.workspace_layout.attach_window(window, self, panels)

    def build_grid_menu(self) -> QtWidgets.QMenu:
        """Move Grid Size and grid color into the Grid button's dropdown.

        Returns:
            Menu holding the grid settings row.
        """
        point_widget = self.widget.point_widget
        menu: QtWidgets.QMenu = QtWidgets.QMenu("Grid", self.window)
        row: QtWidgets.QWidget = QtWidgets.QWidget(menu)
        layout: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout(row)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.addWidget(QtWidgets.QLabel("Grid Size", row))
        for widget in (point_widget.spinBoxGrid, point_widget.labelGridColor):
            widget.setParent(row)
            layout.addWidget(widget)
        point_widget.label_3.hide()
        point_widget.labelGridColor.setToolTip("Grid color")
        point_widget.labelGridColor.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        action: QtWidgets.QWidgetAction = QtWidgets.QWidgetAction(menu)
        action.setDefaultWidget(row)
        menu.addAction(action)
        self.display_actions["Grid"].setMenu(menu)
        return menu

    def choose_class(self, index: int) -> None:
        """Select the counting class picked in the toolbar.

        Args:
            index: Row in the class list.
        """
        self.widget.point_widget.set_active_class(index)
        self.resume_image_focus()

    def sync_class_combo(self) -> None:
        """Mirror the project's classes and the active class in the toolbar."""
        canvas: Canvas = self.widget.canvas
        items: list[str] = [
            self.class_combo.itemText(index)
            for index in range(self.class_combo.count())
        ]
        blocker: QtCore.QSignalBlocker = QtCore.QSignalBlocker(self.class_combo)
        if items != canvas.classes:
            self.class_combo.clear()
            for row, name in enumerate(canvas.classes):
                key: str = str((row + 1) % 10) if row < 10 else ""
                self.class_combo.addItem(name)
                self.class_combo.setItemData(
                    row,
                    f"{name} ({key})" if key else name,
                    QtCore.Qt.ItemDataRole.ToolTipRole,
                )
        current: str | None = canvas.current_class_name
        index: int = canvas.classes.index(current) if current in canvas.classes else -1
        if self.class_combo.currentIndex() != index:
            self.class_combo.setCurrentIndex(index)
        self.class_combo.setPlaceholderText("Choose a class")
        self.class_combo.setEnabled(bool(canvas.classes))
        del blocker

    def active_pane(self) -> ComparePane | None:
        """Return the active view's pane when it shows a photo."""
        _canvas, view = self.widget._active_annotation_context()
        for pane, canvas in self.feedback.panes:
            if pane.graphics_view is view and canvas.current_image_name:
                return pane
        return None

    def toolbar(self, title: str, name: str) -> QtWidgets.QToolBar:
        """Create a named toolbar on the existing row with native overflow.

        Args:
            title: Accessible toolbar/group title.
            name: Stable Qt object name.

        Returns:
            Newly attached toolbar.
        """
        bar: QtWidgets.QToolBar = QtWidgets.QToolBar(title, self.window)
        bar.setObjectName(name)
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        bar.setIconSize(QtCore.QSize(18, 18))
        self.window.addToolBar(bar)
        return bar

    def set_annotations_visible(self, visible: bool) -> None:
        """Update annotation visibility in Current and Reference.

        Args:
            visible: Whether annotation graphics should be shown.
        """
        for pane, canvas in self.feedback.panes:
            self.editors[pane.graphics_view].cancel_gesture()
            canvas.set_annotations_visible(visible)
        self.refresh()

    def active_shape_editor(self) -> ShapeEditor:
        """Resolve the last clicked pane even when a toolbar menu has focus."""
        return self.shape_editors[self.widget._active_annotation_context()[1]]

    def resume_image_focus(self) -> None:
        """Send sketch keystrokes back to the pane owning the edit."""
        view: CentralGraphicsView = self.active_shape_editor().view
        view.window().activateWindow()
        view.setFocus(QtCore.Qt.FocusReason.OtherFocusReason)

    def resume_shape_tool(self) -> None:
        """Start the last eligible tool or show options for a new sketch."""
        editor: ShapeEditor = self.active_shape_editor()
        target: tuple[int, Annotation] | None = editor.target()
        if target is None:
            self.refresh()
            self.shape_button.showMenu()
            return
        tool: ShapeTool = self.last_shape_tool
        if (
            tool is ShapeTool.LINE_END
            and target[1].shape_type is not AnnotationShape.LINE
        ):
            tool = ShapeTool.RESHAPE
        self.start_shape_tool(tool)

    def start_shape_tool(self, tool: ShapeTool) -> None:
        """Start a shape tool on the selected geometry in the active pane."""
        editor: ShapeEditor = self.active_shape_editor()
        target: tuple[int, Annotation] | None = editor.target()
        if target is None or self.mode is not InteractionMode.SELECT:
            self.refresh()
            return
        if (
            tool is ShapeTool.LINE_END
            and target[1].shape_type is not AnnotationShape.LINE
        ):
            self.refresh()
            return
        if editor.has_draft():
            editor.notice(
                "Press Enter to apply or Esc to cancel before changing shape tools."
            )
            self.resume_image_focus()
            return
        self.last_shape_tool = tool
        self.editors[editor.view].cancel_gesture()
        editor.start(tool)
        editor.notice()
        self.resume_image_focus()

    def trace(self) -> None:
        """Arm or cancel tracing in the pane that owns the polygon sketch."""
        self.active_shape_editor().start_trace()
        self.refresh()
        self.resume_image_focus()

    def refresh_shape_controls(self) -> str:
        """Synchronize enabled, pressed, and labeled shape controls."""
        editor: ShapeEditor = self.active_shape_editor()
        target: tuple[int, Annotation] | None = editor.target()
        drawing: bool = self.mode in {InteractionMode.LINE, InteractionMode.POLYGON}
        eligible: bool = self.mode is InteractionMode.SELECT and target is not None
        self.shape_default.setEnabled(eligible or drawing)
        self.shape_menu.menuAction().setEnabled(eligible or drawing)
        tool: ShapeTool | None = editor.tool if eligible else None
        label: str = tool.value if tool is not None else "Edit Shape"
        if self.shape_default.text() != label:
            self.shape_default.setText(label)
            self.widget.workspace_layout.schedule()
        self.shape_default.setChecked(tool is not None)
        self.actions[self.mode].setChecked(tool is None)
        for candidate, action in self.shape_actions.items():
            action.setEnabled(
                eligible
                and (
                    candidate is not ShapeTool.LINE_END
                    or (
                        target is not None
                        and target[1].shape_type is AnnotationShape.LINE
                    )
                )
            )
            action.setChecked(candidate is tool)
        self.snap_action.setEnabled(drawing or tool is not None)
        self.trace_action.setEnabled(editor.can_trace() or editor.tracing)
        self.trace_action.setChecked(editor.tracing)
        return editor.instructions()

    def select_tool(self, mode: InteractionMode) -> bool:
        """Select one workspace tool without discarding unfinished geometry.

        Args:
            mode: Requested tool for all panes.

        Returns:
            Whether the requested tool became active.
        """
        shape_editor: ShapeEditor = self.active_shape_editor()
        if mode is self.mode and shape_editor.tool is None:
            self.actions[mode].setChecked(True)
            self.refresh()
            return True
        for pane, _canvas in self.feedback.panes:
            if pane.graphics_view.has_annotation_draft():
                self.feedback.notice = unfinished_notice(pane.label.text())
                self.refresh()
                return False
        shape_editor.stop()
        self.feedback.notice = ""
        if mode is self.mode:
            self.refresh()
            return True
        self.switching = True
        self.mode = mode
        self.feedback.cancel_transfer()
        self.widget._pending_compare_annotation_mode = None
        try:
            for pane, canvas in self.feedback.panes:
                view: CentralGraphicsView = pane.graphics_view
                view.persistent_mode = mode
                view.cancel_annotation()
                canvas.clear_external_annotation_selection()
                active_view: CentralGraphicsView = (
                    self.widget._active_annotation_context()[1]
                )
                if mode is not InteractionMode.SELECT or view is not active_view:
                    canvas.selection = []
                canvas.display_points()
                self.restore_tool(view)
            self.actions[mode].setChecked(True)
        finally:
            self.switching = False
        self.refresh()
        return True

    def restore_tool(self, view: CentralGraphicsView) -> None:
        """Restore the selected tool after image loads or enhancement redraws.

        Args:
            view: Pane whose transient state was reset.
        """
        view.persistent_mode = self.mode
        view.interaction_mode = self.mode
        view.annotation_mode_changed.emit(self.mode.value)

    def activate(self, view: CentralGraphicsView) -> None:
        """Keep annotation selection in only the pane explicitly clicked.

        Args:
            view: Newly clicked pane.
        """
        if (
            self.widget.image_workspace is not None
            and view is not self.widget._active_annotation_context()[1]
        ):
            return
        if self.mode is InteractionMode.SELECT:
            for pane, canvas in self.feedback.panes:
                if pane.graphics_view is not view:
                    self.shape_editors[pane.graphics_view].stop()
                    canvas.clear_external_annotation_selection()
                    canvas.selection = []
                    canvas.display_points()
        self.refresh()

    def claim(self, target: CentralGraphicsView) -> None:
        """Protect an unfinished drawing when the user clicks another pane.

        Args:
            target: Pane receiving an ordinary drawing click.
        """
        for pane, _canvas in self.feedback.panes:
            view: CentralGraphicsView = pane.graphics_view
            if view is not target and view.has_annotation_draft():
                target.annotation_target_blocked = True
                self.feedback.notice = unfinished_notice(pane.label.text())
                self.refresh()
                return
        self.feedback.notice = ""

    def can_leave_image(self, view: CentralGraphicsView, canvas: Canvas) -> bool:
        """Prevent image navigation from discarding an unfinished annotation.

        Args:
            view: View whose image would change.
            canvas: Current image owner.

        Returns:
            Whether navigation can proceed safely.
        """
        workspace = self.widget.image_workspace
        if workspace is not None:
            allowed: bool = workspace.can_switch()
        else:
            allowed = not view.has_annotation_draft()
        if allowed:
            return True
        if workspace is None:
            self.feedback.notice = "Unfinished shape · Enter finish · Esc cancel"
            self.refresh()
        for pane, owner in self.feedback.panes:
            if owner is canvas and canvas.current_image_name:
                # Picker handlers may select a new name after load_image returns.
                QtCore.QTimer.singleShot(
                    0,
                    lambda p=pane, name=canvas.current_image_name: p.select_image(name),
                )
        return False

    def cancel_current(self) -> None:
        """Cancel a draft or clear selections while retaining the selected tool."""
        canvas: Canvas
        view: CentralGraphicsView
        canvas, view = self.widget._active_annotation_context()
        self.shape_editors[view].stop()
        view.cancel_annotation()
        canvas.clear_external_annotation_selection()
        canvas.selection = []
        canvas.display_points()
        self.restore_tool(view)
        self.feedback.notice = ""
        self.refresh()

    def selection_text(self, canvas: Canvas) -> str:
        """Describe the selected points and annotations in one short phrase.

        Args:
            canvas: Scene whose selection is described.

        Returns:
            For example ``3 points selected`` or ``2 points, 1 annotation selected``.
        """
        parts: list[str] = []
        dots: int = len(canvas.selection)
        annotations: int = len(canvas.selected_annotation_indices)
        if dots:
            parts.append("1 point" if dots == 1 else f"{dots} points")
        if annotations:
            parts.append(
                "1 annotation" if annotations == 1 else f"{annotations} annotations"
            )
        return ", ".join(parts) + " selected" if parts else ""

    def update_window_title(self) -> None:
        """Name the project file in the title, with * while changes are unsaved."""
        canvas: Canvas = self.widget.canvas
        product: str = f"DotDotGoose {__version__}"
        if canvas.previous_file_name:
            name: str = os.path.basename(canvas.previous_file_name)
        elif canvas.directory:
            name = "Untitled"
        else:
            name = ""
        # Qt draws "[*]" as "*" (or the macOS close-button dot) when modified.
        title: str = f"{name}[*] — {product}" if name else product
        if self.window.windowTitle() != title:
            self.window.setWindowTitle(title)
        self.window.setWindowModified(bool(name) and canvas.dirty)

    def refresh(self) -> None:
        """Update status, the class picker, and view borders without redrawing."""
        if self.switching or not hasattr(self, "save_indicator"):
            return
        active_canvas, active_view = self.widget._active_annotation_context()
        for pane, _canvas in self.feedback.panes:
            active: bool = pane.graphics_view is active_view
            color: str = "#438ac7" if active else "palette(mid)"
            style: str = f"QFrame#{pane.objectName()} {{ border: 2px solid {color}; }}"
            if pane.styleSheet() != style:
                pane.setStyleSheet(style)
        self.sync_class_combo()
        # Each view's display controls need a photo in that view.
        for pane, canvas in self.feedback.panes:
            for button in pane.control_buttons:
                button.defaultAction().setEnabled(bool(canvas.current_image_name))
        failure: str = (
            self.feedback.recovery_text
            if self.feedback.recovery_text.startswith("Recovery failed")
            else ""
        )
        if self.feedback.save_error:
            self.save_indicator.setText("Save failed")
        elif failure:
            self.save_indicator.setText("Recovery failed")
        elif self.widget.canvas.dirty:
            self.save_indicator.setText("Unsaved changes")
        else:
            self.save_indicator.setText(
                "Saved" if monotonic() < self.feedback.save_notice_until else ""
            )
        self.update_window_title()
        self.save_indicator.setToolTip(
            "\n".join(
                part
                for part in (
                    (
                        "Unsaved changes · click to save"
                        if self.widget.canvas.dirty
                        else "No unsaved changes"
                    ),
                    (
                        "Last saved: " + self.feedback.last_save
                        if self.feedback.last_save
                        else ""
                    ),
                    self.feedback.recovery_text,
                    (
                        "Recovery directory: " + self.widget.canvas.directory
                        if self.widget.canvas.directory
                        else ""
                    ),
                )
                if part
            )
        )
        shape_instructions: str = self.refresh_shape_controls()
        if self.feedback.notice.startswith("Unfinished shape in ") and not any(
            pane.graphics_view.has_annotation_draft()
            for pane, _canvas in self.feedback.panes
        ):
            self.feedback.notice = ""
        # State only: the tool, live drafting facts, the selection, or a notice.
        parts: list[str] = [TOOL_NAMES[self.mode]]
        if self.mode is InteractionMode.COUNT:
            parts.append(self.widget.canvas.current_class_name or "choose a class")
        for pane, _canvas in self.feedback.panes:
            vertices: int = len(pane.graphics_view.line_points) + len(
                pane.graphics_view.polygon_points
            )
            if vertices:
                parts += [
                    pane.label.text(),
                    "1 vertex" if vertices == 1 else f"{vertices} vertices",
                    "Enter finish",
                    "Esc cancel",
                ]
                break
        selected: str = self.selection_text(active_canvas)
        if selected:
            parts.append(selected)
        message: str = self.feedback.notice or shape_instructions or " · ".join(parts)
        if failure:
            message = failure
        elif self.feedback.save_error:
            message = "Save failed · changes are still unsaved"
        if self.window.statusBar().currentMessage() != message:
            self.window.statusBar().showMessage(message)
        self.widget.workspace_layout.sync_status()
