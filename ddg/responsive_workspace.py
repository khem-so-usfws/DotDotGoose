"""Active-image metadata bindings and responsive desktop workspace layout."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from PyQt6 import QtCore, QtGui, QtWidgets, sip

from .canvas import Canvas
from .compare_pane import ComparePane
from .fields import BoxText, LineText
from .central_graphics_view import InteractionMode

if TYPE_CHECKING:
    from .central_widget import CentralWidget
    from .main_window import MainWindow
    from .workspace_controls import WorkspaceControls
    from .point_widget import PointWidget


class FolderPathLabel(QtWidgets.QLabel):
    """Display a real folder path with bounded width and full-path copying."""

    def __init__(self, parent: QtWidgets.QWidget) -> None:
        """Create a selectable path label.

        Args:
            parent: Folder-row owner.
        """
        super().__init__(parent)
        self.full_path: str = ""
        self.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        self.setMinimumWidth(0)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred
        )
        self.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )

    def setText(self, text: str) -> None:
        """Retain the full path separately from its elided presentation.

        Args:
            text: Complete working-directory path.
        """
        if self.full_path != text:
            self.full_path = text
            self.setToolTip(text)
            self.render_path()

    def render_path(self) -> None:
        """Render the actual path in the width allocated by the folder row."""
        super().setText(
            self.fontMetrics().elidedText(
                self.full_path,
                QtCore.Qt.TextElideMode.ElideMiddle,
                max(0, self.contentsRect().width()),
            )
        )

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        """Update middle elision when available path width changes.

        Args:
            event: Qt resize event.
        """
        super().resizeEvent(event)
        self.render_path()

    def contextMenuEvent(self, event: QtGui.QContextMenuEvent) -> None:
        """Offer full-path copying even when only an abbreviated path fits.

        Args:
            event: Requested context-menu location.
        """
        menu: QtWidgets.QMenu = QtWidgets.QMenu(self)
        menu.addAction(
            "Copy full path",
            lambda: QtWidgets.QApplication.clipboard().setText(self.full_path),
        )
        menu.exec(event.globalPos())


class ToolbarGroup(QtWidgets.QWidget):
    """Present shared actions as buttons or an accessible compact menu."""

    def __init__(
        self,
        title: str,
        bar: QtWidgets.QToolBar,
        actions: list[QtGui.QAction],
        special: QtWidgets.QToolButton | None = None,
        subgroup_breaks: dict[QtGui.QAction, int] | None = None,
        special_before: QtGui.QAction | None = None,
        special_options: tuple[QtGui.QAction, ...] = (),
        keep_special_visible: bool = False,
        option_pipes: bool = True,
        split_selector: bool = False,
    ) -> None:
        """Build presentations without hiding shared menu/shortcut actions.

        Args:
            title: Group label and compact-menu text.
            bar: Target toolbar.
            actions: Existing application actions.
            special: Optional split button to preserve.
            subgroup_breaks: Extra space before selected tool actions.
            special_before: Action that follows the split button when inline.
            special_options: Actions that fit inline or move into the split menu.
            keep_special_visible: Keep the split button beside the compact selector.
            option_pipes: Set the split tool and its options apart with pipes.
            split_selector: Collapse to a split button that repeats the active or
                last-used tool, with the group's tools on its arrow.
        """
        super().__init__(bar)
        self.buttons: list[QtWidgets.QToolButton] = []
        self.option_buttons: list[QtWidgets.QToolButton] = []
        self.inline_pipes: list[QtWidgets.QLabel] = []
        self.special: QtWidgets.QToolButton | None = special
        self.always_visible_button: QtWidgets.QToolButton | None = (
            special if keep_special_visible else None
        )
        self.special_options: tuple[QtGui.QAction, ...] = special_options
        self.options_in_menu: bool = False
        self.option_separator: QtGui.QAction | None = None
        self.compact: bool = False
        self.class_label: QtWidgets.QWidget | None = None
        self.class_slot: int = 1
        self.option_pipes: bool = option_pipes
        self.split_selector: bool = split_selector
        # Tool actions the collapsed split button can repeat, in group order.
        self.tool_actions: list[QtGui.QAction] = list(actions) + (
            [special.defaultAction()] if special is not None else []
        )
        self.last_action: QtGui.QAction | None = (
            self.tool_actions[0] if split_selector else None
        )
        self.gaps: list[tuple[QtWidgets.QSpacerItem, int]] = []
        row: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        menu: QtWidgets.QMenu = QtWidgets.QMenu(self)
        for action in actions:
            if action is special_before and special is not None:
                self.attach_special(row, menu, special)
            if subgroup_breaks and action in subgroup_breaks:
                width: int = subgroup_breaks[action]
                gap: QtWidgets.QSpacerItem = QtWidgets.QSpacerItem(
                    width,
                    0,
                    QtWidgets.QSizePolicy.Policy.Fixed,
                    QtWidgets.QSizePolicy.Policy.Minimum,
                )
                row.addItem(gap)
                self.gaps.append((gap, width))
            button: QtWidgets.QToolButton = QtWidgets.QToolButton(self)
            button.setToolButtonStyle(
                QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon
            )
            button.setDefaultAction(action)
            row.addWidget(button)
            self.buttons.append(button)
            menu.addAction(action)
        if special is not None and special_before is None:
            self.attach_special(row, menu, special)
        self.selector: QtWidgets.QToolButton = QtWidgets.QToolButton(self)
        self.selector.setText(title)
        self.selector.setToolButtonStyle(
            QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        self.selector.setPopupMode(
            QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup
            if split_selector
            else QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup
        )
        self.selector.setToolTip(f"{title}: open all controls in this group")
        self.group_menu: QtWidgets.QMenu = menu
        self.selector.setMenu(menu)
        if self.last_action is not None:
            self.show_tool(self.last_action)
        if self.always_visible_button is None:
            row.addWidget(self.selector)
        else:
            row.insertWidget(row.indexOf(self.always_visible_button), self.selector)
        self.selector.hide()
        bar.addWidget(self)

    def attach_special(
        self,
        row: QtWidgets.QHBoxLayout,
        menu: QtWidgets.QMenu,
        special: QtWidgets.QToolButton,
    ) -> None:
        """Place a split tool and any options in the expanded group row."""
        if self.special_options and self.option_pipes:
            self.add_inline_pipe(row)
        row.addWidget(special)
        self.buttons.append(special)
        submenu: QtWidgets.QMenu = special.menu()
        if special is not self.always_visible_button:
            if not self.special_options:
                menu.addAction(special.defaultAction())
            menu.addMenu(submenu)
        if self.special_options:
            self.option_separator = submenu.addSeparator()
            self.option_separator.setVisible(False)
        for action in self.special_options:
            button: QtWidgets.QToolButton = QtWidgets.QToolButton(self)
            button.setDefaultAction(action)
            button.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly)
            button.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
            row.addWidget(button)
            self.option_buttons.append(button)
        if self.special_options and self.option_pipes:
            self.add_inline_pipe(row)

    def add_inline_pipe(self, row: QtWidgets.QHBoxLayout) -> None:
        """Visually separate geometry tools from selection and counting."""
        pipe: QtWidgets.QLabel = QtWidgets.QLabel("|", self)
        pipe.setMargin(2)
        pipe.setForegroundRole(QtGui.QPalette.ColorRole.Mid)
        pipe.setAccessibleName("Toolbar group separator")
        self.inline_pipes.append(pipe)
        row.addWidget(pipe)

    def show_tool(self, action: QtGui.QAction) -> None:
        """Make the collapsed split button repeat one of the group's tools.

        Args:
            action: Active or last-used tool in this group.
        """
        self.last_action = action
        if self.selector.defaultAction() is not action:
            self.selector.setDefaultAction(action)
            # setDefaultAction adopts the action's own menu; keep the group's.
            self.selector.setMenu(self.group_menu)
        self.selector.setToolTip(
            f"{action.toolTip() or action.text()} · arrow: other tools in this group"
        )

    def set_options_in_menu(self, in_menu: bool) -> None:
        """Move optional inline controls into the split tool's menu."""
        if in_menu == self.options_in_menu or self.special is None:
            return
        self.options_in_menu = in_menu
        submenu: QtWidgets.QMenu = self.special.menu()
        for button, action in zip(self.option_buttons, self.special_options):
            button.setVisible(not self.compact and not in_menu)
            if in_menu:
                submenu.addAction(action)
            else:
                submenu.removeAction(action)
        if self.option_separator is not None:
            self.option_separator.setVisible(in_menu)
        self.updateGeometry()

    def natural_width(self, inline_options: bool = True) -> int:
        """Return the width of the expanded group with optional inline tools."""
        buttons: list[QtWidgets.QToolButton] = self.buttons + (
            self.option_buttons if inline_options else []
        )
        return (
            sum(
                max(button.minimumWidth(), button.sizeHint().width())
                for button in buttons
            )
            + 2 * max(0, len(buttons) - 1)
            + 12
            + sum(width for _gap, width in self.gaps)
            + sum(pipe.sizeHint().width() + 2 for pipe in self.inline_pipes)
            + (self.class_label.width() + 2 if self.class_label is not None else 0)
        )

    def compact_width(self) -> int:
        """Return the compact selector width and any button kept beside it."""
        button: QtWidgets.QToolButton | None = self.always_visible_button
        button_width: int = (
            max(button.minimumWidth(), button.sizeHint().width()) + 2
            if button is not None
            else 0
        )
        return (
            self.selector.sizeHint().width()
            + button_width
            + 12
            + (self.class_label.width() + 2 if self.class_label is not None else 0)
        )

    def set_compact(self, compact: bool) -> None:
        """Switch presentation while preserving every action and checked state.

        Args:
            compact: Whether to show the menu instead of separate buttons.
        """
        if self.compact == compact:
            return
        self.compact = compact
        for button in self.buttons:
            button.setVisible(not compact or button is self.always_visible_button)
        for button in self.option_buttons:
            button.setVisible(not compact and not self.options_in_menu)
        for pipe in self.inline_pipes:
            pipe.setVisible(not compact)
        self.selector.setVisible(compact)
        if self.class_label is not None:
            row: QtWidgets.QHBoxLayout = cast(QtWidgets.QHBoxLayout, self.layout())
            row.removeWidget(self.class_label)
            if compact:
                row.addWidget(self.class_label)
            else:
                row.insertWidget(self.class_slot, self.class_label)
        for gap, width in self.gaps:
            gap.changeSize(
                0 if compact else width,
                0,
                QtWidgets.QSizePolicy.Policy.Fixed,
                QtWidgets.QSizePolicy.Policy.Minimum,
            )
        self.layout().invalidate()
        self.updateGeometry()


class ResponsiveWorkspace(QtCore.QObject):
    """Bind image fields safely and organize responsive workspace controls."""

    def __init__(self, widget: CentralWidget) -> None:
        """Prepare sidebars, metadata binding, and pane overflow.

        Args:
            widget: Initialized central workspace.
        """
        super().__init__(widget)
        self.widget: CentralWidget = widget
        self.header_targets: dict[QtCore.QObject, ComparePane] = {}
        self.bound_canvas: Canvas | None = None
        self.image_name: str = ""
        self.window: MainWindow | None = None
        self.controls: WorkspaceControls | None = None
        self.groups: list[ToolbarGroup] = []
        self.toolbar_pipes: list[QtWidgets.QLabel] = []
        self.sidebars_adjusted: bool = False
        self.queued: bool = False
        self.flushing: bool = False
        root: QtWidgets.QHBoxLayout = cast(QtWidgets.QHBoxLayout, widget.layout())
        self.splitter: QtWidgets.QSplitter = QtWidgets.QSplitter(
            QtCore.Qt.Orientation.Horizontal, widget
        )
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(6)
        self.splitter.splitterMoved.connect(self.sidebar_moved)
        for frame in (
            widget.framePointWidget,
            widget.frameCenter,
            widget.frameCustomField,
        ):
            root.removeWidget(frame)
            frame.setSizePolicy(
                QtWidgets.QSizePolicy.Policy.Preferred,
                QtWidgets.QSizePolicy.Policy.Expanding,
            )
            frame.setMinimumWidth(180 if frame is not widget.frameCenter else 220)
            self.splitter.addWidget(frame)
        root.addWidget(self.splitter)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        self.splitter.setSizes([425, 800, 230])
        self.compact_project_controls()
        # Existing tables and the custom-field area retain native scrolling.
        for row in (0, 1):
            spacer: QtWidgets.QLayoutItem | None = (
                widget.point_widget.gridLayout_3.itemAtPosition(row, 3)
            )
            if spacer is not None and spacer.spacerItem() is not None:
                spacer.spacerItem().changeSize(
                    0,
                    0,
                    QtWidgets.QSizePolicy.Policy.Expanding,
                    QtWidgets.QSizePolicy.Policy.Minimum,
                )
        for pane, _canvas in widget.workspace_feedback.panes:
            # A press on any header control activates that view first.
            for child in pane.header_widgets() + pane.control_widgets():
                self.header_targets[child] = pane
                child.installEventFilter(self)
            pane.image_combo.setMinimumWidth(
                pane.fontMetrics().horizontalAdvance("00000000") + 22
            )
        # Give the path explicit stretch rather than allowing the trailing
        # expanding spacer to take all its width.
        old_path: QtWidgets.QLabel = widget.labelWorkingDirectory
        path_label: FolderPathLabel = FolderPathLabel(widget.frameCenter)
        path_label.setObjectName("labelWorkingDirectory")
        directory_row: QtWidgets.QHBoxLayout = widget.horizontalLayout
        directory_row.replaceWidget(old_path, path_label)
        old_path.hide()
        old_path.deleteLater()
        widget.labelWorkingDirectory = path_label
        directory_row.setStretch(directory_row.indexOf(path_label), 1)
        self.tools_group: ToolbarGroup | None = None
        for _pane, canvas in widget.image_panes.values():
            canvas.image_about_to_change.connect(self.flush)
            canvas.image_loaded.connect(self.image_changed)
            canvas.flush_fields = self.flush
        widget.compare_enabled_changed.connect(self.bind_active)
        widget.compare_enabled_changed.connect(self.schedule)
        widget.compare_layout_changed.connect(self.schedule)
        widget.canvas.fields_updated.connect(self.load_fields)
        widget.lineEditSurveyId.setToolTip("Project survey ID")
        for label in widget.frameCustomField.findChildren(QtWidgets.QLabel):
            if label.text().strip() == "Survey Id":
                label.setText("Project survey ID")
        widget.pushButtonAddField.setToolTip("Add Field")
        widget.pushButtonDeleteField.setToolTip("Delete Field")
        self.bind_active()

    def compact_project_controls(self) -> None:
        """Replace export radio choices with a menu and a compact project grid."""
        point_widget: PointWidget = self.widget.point_widget
        grid: QtWidgets.QGridLayout = point_widget.gridLayout_4
        export_menu: QtWidgets.QMenu = QtWidgets.QMenu(point_widget.pushButtonExport)
        all_photos: QtWidgets.QMenu = QtWidgets.QMenu("All images", export_menu)
        bulk_actions: list[tuple[QtGui.QAction, str]] = []
        for label, radio in (
            ("Counts", point_widget.radioButtonCounts),
            ("Points", point_widget.radioButtonPoints),
            ("Chips", point_widget.radioButtonChips),
            ("Overlay", point_widget.radioButtonOverlay),
        ):
            radio.hide()
            action: QtGui.QAction = export_menu.addAction(
                f"{label}…", lambda r=radio: self.export(r)
            )
            if radio is point_widget.radioButtonOverlay:
                action.setToolTip("Active view's image with its points")
            else:
                bulk_actions.append((action, label))
                all_photos.addAction(
                    f"{label}…", lambda r=radio: self.export(r, all_photos=True)
                )

        def update_export_scope() -> None:
            """Label filtered exports and offer an explicit full-project export."""
            selected: bool = self.widget.canvas.photo_selection is not None
            for action, label in bulk_actions:
                action.setText(
                    f"{label} (selected images)…" if selected else f"{label}…"
                )
            if selected and all_photos.menuAction() not in export_menu.actions():
                export_menu.addMenu(all_photos)
            elif not selected:
                export_menu.removeAction(all_photos.menuAction())

        self.widget.canvas.photo_selection_changed.connect(update_export_scope)
        export_menu.setToolTipsVisible(True)
        point_widget.pushButtonExport.clicked.disconnect(point_widget.export)
        point_widget.pushButtonExport.setText("Export…")
        point_widget.pushButtonExport.setMenu(export_menu)
        project: QtWidgets.QFrame = QtWidgets.QFrame(point_widget)
        buttons: QtWidgets.QGridLayout = QtWidgets.QGridLayout(project)
        buttons.setContentsMargins(0, 0, 0, 0)
        recover: QtWidgets.QPushButton = self.widget.workspace_feedback.recover_button
        for index, button in enumerate(
            (
                point_widget.pushButtonLoadPoints,
                point_widget.pushButtonSave,
                point_widget.pushButtonImport,
                recover,
                point_widget.pushButtonReset,
                point_widget.pushButtonExport,
            )
        ):
            grid.removeWidget(button)
            button.setSizePolicy(
                QtWidgets.QSizePolicy.Policy.Expanding,
                QtWidgets.QSizePolicy.Policy.Fixed,
            )
            button.setStyleSheet("text-align: left;")
            button.setIconSize(point_widget.pushButtonSave.iconSize())
            button.setFixedHeight(point_widget.pushButtonSave.sizeHint().height())
            buttons.addWidget(button, index // 2, index % 2)
        spacer: QtWidgets.QLayoutItem | None = grid.itemAtPosition(6, 1)
        if spacer is not None:
            grid.removeItem(spacer)
        grid.addWidget(project, 5, 0, 3, 3)
        point_widget.pushButtonLoadPoints.setToolTip("Load Project")
        point_widget.pushButtonImport.setToolTip("Import Classes and Fields")
        point_widget.pushButtonSave.setToolTip("Save (Ctrl+S)")
        point_widget.pushButtonReset.setToolTip(
            "Reset: clear all points, classes, fields, and the Image Selection"
        )
        self.project_frame: QtWidgets.QFrame = project

    def export(
        self, radio: QtWidgets.QRadioButton, *, all_photos: bool = False
    ) -> None:
        """Run the existing exporter for an explicitly chosen output type.

        Args:
            radio: Hidden legacy selection backing the exporter.
            all_photos: Include all project photos in a bulk export.
        """
        self.flush()
        radio.setChecked(True)
        if all_photos:
            self.widget.point_widget.export(all_photos=True)
        else:
            self.widget.point_widget.export()

    def flush(self) -> None:
        """Commit pending text while the old image binding is still intact."""
        if self.flushing:
            return
        self.flushing = True
        try:
            for edit in self.widget.frameCustomField.findChildren((LineText, BoxText)):
                if edit.timer.isActive():
                    edit.fire()
        finally:
            self.flushing = False

    def bind_active(self) -> None:
        """Flush the previous target, then bind fields to the active image."""
        canvas: Canvas = self.widget._active_annotation_context()[0]
        name: str = canvas.current_image_name or ""
        master: Canvas = self.widget.canvas
        if not master.directory or (
            canvas is not master
            and (canvas.directory != master.directory or name not in master.points)
        ):
            canvas = master
            name = master.current_image_name or ""
        if self.widget.image_workspace is not None and not self.widget.image_workspace.opened:
            name = ""
        if canvas is self.bound_canvas and name == self.image_name:
            return
        self.flush()
        self.bound_canvas = canvas
        self.image_name = name
        self.refresh_metadata()

    def image_changed(self, directory: str, name: str) -> None:
        """Refresh image fields after either canvas changes its displayed image.

        Args:
            directory: Source image directory.
            name: Image basename.
        """
        del directory, name
        self.bind_active()
        self.sync_status()

    def refresh_metadata(self) -> None:
        """Show coordinates and fields under a "View N · image" heading."""
        target: str = next(
            (
                pane.label.text()
                for pane, canvas in self.widget.image_panes.values()
                if canvas is self.bound_canvas
            ),
            "View",
        )
        self.widget.groupBoxImageData.setTitle(
            f"{target} · {self.image_name}" if self.image_name else "No image"
        )
        self.widget.groupBoxImageData.setToolTip(self.image_name or "No image")
        self.widget.lineEditX.setEnabled(bool(self.image_name))
        self.widget.lineEditY.setEnabled(bool(self.image_name))
        self.widget.frameCustomFields.setEnabled(bool(self.image_name))
        values: dict[str, float | str] = self.widget.canvas.coordinates.get(
            self.image_name, {}
        )
        self.widget.lineEditX.setText(str(values.get("x", "")))
        self.widget.lineEditY.setText(str(values.get("y", "")))
        self.load_fields()

    def load_fields(self) -> None:
        """Load the bound image's values, clearing fields absent from that image."""
        self.flush()
        data: dict[str, str] = {
            field: values.get(self.image_name, "")
            for field, values in self.widget.canvas.custom_fields["data"].items()
        }
        self.widget.load_custom_data.emit(data)

    def save_field(self, field: str, text: str) -> None:
        """Write delayed text to the explicit bound image in shared project data.

        Args:
            field: Custom-field name.
            text: Editor text.
        """
        canvas: Canvas = self.widget.canvas
        definitions: set[str] = {name for name, _kind in canvas.custom_fields["fields"]}
        if self.image_name and field in definitions:
            values: dict[str, str] = canvas.custom_fields["data"].setdefault(field, {})
            if values.get(self.image_name, "") != text:
                values[self.image_name] = text
                canvas.dirty = True

    def save_coordinates(self) -> None:
        """Write coordinates to the bound image without changing pane activation."""
        if self.image_name:
            self.widget.canvas.coordinates[self.image_name] = {
                "x": self.widget.lineEditX.text(),
                "y": self.widget.lineEditY.text(),
            }
            self.widget.canvas.dirty = True

    def attach_window(
        self,
        window: MainWindow,
        controls: WorkspaceControls,
        panels: QtWidgets.QToolBar,
    ) -> None:
        """Lay out the toolbar groups: Layout, Display, Tools.

        Args:
            window: Owning application window.
            controls: Existing shared tool coordinator.
            panels: Layout toolbar (Left Panes, Right Panes, Views).
        """
        self.window = window
        self.controls = controls
        bars: tuple[QtWidgets.QToolBar, ...] = (
            panels,
            controls.display_toolbar,
            controls.tools_toolbar,
        )
        for bar in bars:
            for action in list(bar.actions()):
                bar.removeAction(action)
        layout_group: ToolbarGroup = ToolbarGroup(
            "Layout",
            panels,
            [window.left_panes_action, window.right_panes_action],
            window.views_button,
            keep_special_visible=True,
        )
        # Native checked appearance keeps button metrics stable in both states.
        for button in layout_group.buttons:
            button.setAutoRaise(False)
        display_group: ToolbarGroup = ToolbarGroup(
            "Display",
            controls.display_toolbar,
            list(controls.display_actions.values()),
        )
        for button in display_group.buttons:
            if button.defaultAction().menu() is not None:
                # Grid: the button toggles, its arrow opens the settings.
                button.setPopupMode(
                    QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup
                )
        shape_button: QtWidgets.QToolButton = controls.shape_button
        shape_button.setMinimumWidth(
            shape_button.sizeHint().width()
            + max(
                0,
                shape_button.fontMetrics().horizontalAdvance("Edit Vertices")
                - shape_button.fontMetrics().horizontalAdvance("Edit Shape"),
            )
        )
        # The tools read as in 1.9.4: Annotate | Edit | Count. Each group
        # collapses on its own into a split button for its active or last tool.
        annotate_group: ToolbarGroup = ToolbarGroup(
            "Annotate",
            controls.tools_toolbar,
            [
                controls.actions[mode]
                for mode in (
                    InteractionMode.POINT,
                    InteractionMode.TEXT_LABEL,
                    InteractionMode.LINE,
                    InteractionMode.POLYGON,
                )
            ],
            split_selector=True,
        )
        self.add_toolbar_pipe(controls.tools_toolbar)
        edit_group: ToolbarGroup = ToolbarGroup(
            "Edit",
            controls.tools_toolbar,
            [controls.actions[InteractionMode.SELECT]],
            special=shape_button,
            special_options=(controls.snap_action, controls.trace_action),
            option_pipes=False,
            split_selector=True,
        )
        self.add_toolbar_pipe(controls.tools_toolbar)
        count_group: ToolbarGroup = ToolbarGroup(
            "Count",
            controls.tools_toolbar,
            [controls.actions[InteractionMode.COUNT]],
        )
        # Re-add in reading order: Layout, Display, then the tool groups.
        for bar in bars:
            window.removeToolBar(bar)
            window.addToolBar(bar)
            bar.show()
        for bar in bars[:-1]:
            self.add_toolbar_pipe(bar)
        self.groups = [
            layout_group,
            display_group,
            annotate_group,
            edit_group,
            count_group,
        ]
        self.annotate_group: ToolbarGroup = annotate_group
        self.edit_group: ToolbarGroup = edit_group
        self.count_group: ToolbarGroup = count_group
        # Count Points and its class list never collapse: counting is the main job.
        self.tools_group = count_group
        # The class picker sits right after Count Points, which it serves.
        controls.class_combo.setParent(count_group)
        count_group.class_label = controls.class_combo
        count_row: QtWidgets.QHBoxLayout = cast(
            QtWidgets.QHBoxLayout, count_group.layout()
        )
        count_group.class_slot = count_row.indexOf(count_group.buttons[0]) + 1
        count_row.insertWidget(count_group.class_slot, controls.class_combo)
        controls.class_combo.show()
        window.setMinimumSize(900, 540)
        window.installEventFilter(self)
        self.sync_status()
        self.schedule()

    def add_toolbar_pipe(self, bar: QtWidgets.QToolBar) -> None:
        """Append a "|" divider between toolbar groups.

        Args:
            bar: Toolbar receiving the divider after its current widgets.
        """
        pipe: QtWidgets.QLabel = QtWidgets.QLabel("|", bar)
        pipe.setObjectName("toolbarGroupPipe")
        pipe.setMargin(5)
        pipe.setForegroundRole(QtGui.QPalette.ColorRole.Mid)
        pipe.setAccessibleName("Toolbar group separator")
        bar.addWidget(pipe)
        self.toolbar_pipes.append(pipe)

    def detach_sidebars(self) -> None:
        """Leave only the views in the central splitter; panes become docks."""
        for frame in (self.widget.framePointWidget, self.widget.frameCustomField):
            if frame.parentWidget() is self.splitter:
                frame.setParent(None)
        self.sidebars_adjusted = True

    def sidebar_moved(self, position: int, index: int) -> None:
        """Keep user-chosen sidebar sizes after a splitter handle is dragged.

        Args:
            position: New handle position.
            index: Splitter handle index.
        """
        del position, index
        self.sidebars_adjusted = True

    def copy_path(self) -> None:
        """Copy the full working-folder path to the clipboard."""
        QtWidgets.QApplication.clipboard().setText(self.widget.canvas.directory)

    def sync_status(self) -> None:
        """Keep the folder path and the collapsed tool buttons current."""
        directory: str = self.widget.canvas.directory
        if self.widget.labelWorkingDirectory.text() != directory:
            self.widget.labelWorkingDirectory.setText(directory)
        self.widget.labelWorkingDirectory.setToolTip(directory)
        if self.window is not None:
            self.widget.workspace_feedback.save_label.setMaximumHeight(
                self.window.statusBar().sizeHint().height()
            )
        if self.groups and self.controls is not None:
            action: QtGui.QAction = self.controls.actions[self.controls.mode]
            if self.controls.active_shape_editor().tool is not None:
                action = self.controls.shape_default
            # A collapsed group repeats its active tool, else its last-used one.
            for group in (self.annotate_group, self.edit_group):
                if action in group.tool_actions and group.last_action is not action:
                    group.show_tool(action)
                    self.schedule()

    def eventFilter(self, watched: QtCore.QObject, event: QtCore.QEvent) -> bool:
        """Activate a view from its header and adapt the toolbar on resize.

        Args:
            watched: Main window or a view header control.
            event: Qt event.

        Returns:
            Whether the event was consumed.
        """
        if watched in self.header_targets and event.type() in {
            QtCore.QEvent.Type.MouseButtonPress,
            QtCore.QEvent.Type.KeyPress,
        }:
            pane: ComparePane = self.header_targets[watched]
            pane.graphics_view.view_activated.emit()
            if (
                self.widget.image_workspace is not None
                and pane.graphics_view is not self.widget._active_annotation_context()[1]
            ):
                return True
        if event.type() in {
            QtCore.QEvent.Type.Resize,
            QtCore.QEvent.Type.Show,
            QtCore.QEvent.Type.FontChange,
        }:
            self.schedule()
        return False

    def schedule(self) -> None:
        """Coalesce window resize notifications."""
        if not self.queued:
            self.queued = True
            QtCore.QTimer.singleShot(0, self.adapt)

    def adapt(self) -> None:
        """Compact toolbar groups before controls can disappear off the window."""
        self.queued = False
        if self.window is None or sip.isdeleted(self.window) or not self.groups:
            return
        center: int = 220
        if self.widget.image_workspace is not None:
            center = max(220, self.widget.image_workspace.host.minimumSizeHint().width())
        self.widget.frameCenter.setMinimumWidth(center)
        widths: list[int] = [group.natural_width() for group in self.groups]
        pipes_width: int = sum(pipe.sizeHint().width() for pipe in self.toolbar_pipes)
        available: int = self.window.width() - 40 - pipes_width
        edit: int = self.groups.index(self.edit_group)
        annotate: int = self.groups.index(self.annotate_group)
        compact: list[bool] = [False] * len(self.groups)
        # Snap and Trace move into Edit Shape's menu before anything collapses.
        options_in_menu: bool = sum(widths) > available
        if options_in_menu:
            widths[edit] = self.edit_group.natural_width(inline_options=False)
        # Collapse Display, then Layout, Edit, and Annotate; Count never does.
        for index in (1, 0, edit, annotate):
            if sum(widths) <= available:
                break
            compact[index] = True
            widths[index] = self.groups[index].compact_width()
        self.edit_group.set_options_in_menu(options_in_menu)
        for index, group in enumerate(self.groups):
            group.set_compact(compact[index])
        minimum: int = (
            sum(
                (
                    group.natural_width(inline_options=False)
                    if group is self.count_group
                    else group.compact_width()
                )
                for group in self.groups
            )
            + 48
            + pipes_width
        )
        self.window.setMinimumWidth(max(900, minimum, center + 40))
