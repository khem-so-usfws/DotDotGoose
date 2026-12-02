# -*- coding: utf-8 -*-
#
# DotDotGoose
# Author: Peter Ersts (ersts@amnh.org)
#
# --------------------------------------------------------------------------
#
# This file is part of the DotDotGoose application.
# DotDotGoose was forked from the Neural Network Image Classifier (Nenetic).
#
# DotDotGoose is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# DotDotGoose is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with with this software.  If not, see <http://www.gnu.org/licenses/>.
#
# --------------------------------------------------------------------------
from pathlib import Path

from PyQt6 import QtCore, QtGui, QtWidgets

from ddg import AboutDialog, Canvas, CentralWidget, __version__
from ddg.annotation_symbology_dialog import AnnotationSymbologyDialog
from ddg.annotations import AnnotationShape
from ddg.annotations.model import TEXT_LABEL
from ddg.central_graphics_view import InteractionMode
from ddg.photo_selection import EDITED_DESCRIPTION, PhotoSelection, read_photo_selection
from ddg.photo_selection_editor import PhotoSelectionEditor
from ddg.shortcuts_window import ShortcutsWindow
from ddg.workspace_controls import WorkspaceControls
from ddg.workspace_panes import WorkspacePanes

# Keys that move list or text cursors when those widgets have focus.
EDITING_FOCUS: tuple[type[QtWidgets.QWidget], ...] = (
    QtWidgets.QAbstractItemView,
    QtWidgets.QLineEdit,
    QtWidgets.QAbstractSpinBox,
    QtWidgets.QComboBox,
    QtWidgets.QTextEdit,
    QtWidgets.QPlainTextEdit,
)
STEP_KEYS: set[int] = {
    int(QtCore.Qt.Key.Key_Up),
    int(QtCore.Qt.Key.Key_Down),
    int(QtCore.Qt.Key.Key_W),
    int(QtCore.Qt.Key.Key_S),
}


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        """Build the views, panes, toolbars, menus, and app-wide shortcuts."""
        QtWidgets.QMainWindow.__init__(self)
        self.setWindowTitle("DotDotGoose {}".format(__version__))
        self.setWindowIcon(QtGui.QIcon("icons:ddg.png"))
        self.setCentralWidget(CentralWidget(dockable_panes=True))
        self.about_dialog = AboutDialog(self)
        self.shortcuts_window: ShortcutsWindow | None = None

        self.error_widget = QtWidgets.QTextBrowser()
        self.error_widget.setWindowTitle(self.tr("Unexpected Error"))
        self.error_widget.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.error_widget.resize(900, 500)

        widget: CentralWidget = self.centralWidget()
        self.setMenuBar(QtWidgets.QMenuBar())
        self.menuBar().setNativeMenuBar(False)

        # Layout toolbar: Left Panes, Right Panes, and Views.
        layout_toolbar: QtWidgets.QToolBar = self.addToolBar(self.tr("Layout"))
        layout_toolbar.setObjectName("sidebarToolbar")
        layout_toolbar.setMovable(False)
        layout_toolbar.setFloatable(False)
        self.left_panes_action: QtGui.QAction = QtGui.QAction(
            self.tr("Left Panes"), self
        )
        self.right_panes_action: QtGui.QAction = QtGui.QAction(
            self.tr("Right Panes"), self
        )
        for action in (self.left_panes_action, self.right_panes_action):
            action.setCheckable(True)
            action.setChecked(True)
            action.setToolTip(action.text())
        self.views_menu: QtWidgets.QMenu = widget.image_workspace.build_views_menu(self)
        self.views_button: QtWidgets.QToolButton = QtWidgets.QToolButton(self)
        self.views_button.setText(self.tr("Views"))
        self.views_button.setToolTip(self.tr("Views"))
        # One menu serves the toolbar button and View ▸ Views.
        self.views_button.setMenu(self.views_menu)
        self.views_button.setPopupMode(
            QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup
        )

        # Tools reuse one action each across the toolbar, menu, and shortcut.
        tool_shortcuts: dict[InteractionMode, str] = {
            InteractionMode.COUNT: "Ctrl+Shift+C",
            InteractionMode.POINT: "Ctrl+Shift+M",
            InteractionMode.TEXT_LABEL: "Ctrl+Shift+T",
            InteractionMode.LINE: "Ctrl+Shift+L",
            InteractionMode.POLYGON: "Ctrl+Shift+P",
            InteractionMode.SELECT: "Ctrl+Shift+E",
        }
        tool_actions: dict[InteractionMode, QtGui.QAction] = {}
        for mode, key in tool_shortcuts.items():
            action = QtGui.QAction(self)
            if key:
                action.setShortcut(QtGui.QKeySequence(key))
                action.setShortcutContext(QtCore.Qt.ShortcutContext.ApplicationShortcut)
            action.triggered.connect(
                lambda _checked=False, m=mode: self.workspace_controls.select_tool(m)
            )
            tool_actions[mode] = action
        self.navigator_action: QtGui.QAction = QtGui.QAction(self.tr("Navigator"), self)
        self.navigator_action.setCheckable(True)
        for pane, _canvas in widget.image_panes.values():
            self.navigator_action.toggled.connect(
                pane.graphics_view.set_navigator_enabled
            )
        self.workspace_controls: WorkspaceControls = WorkspaceControls(
            self, layout_toolbar, tool_actions, self.navigator_action
        )

        self.photo_selection_editor: PhotoSelectionEditor = PhotoSelectionEditor(
            widget, self
        )
        # The Image Selection pane owns Load…; the file dialog lives here.
        self.photo_selection_editor.load_requested.connect(self.load_photo_selection)
        self.panes: WorkspacePanes = WorkspacePanes(
            self,
            self.photo_selection_editor,
            self.left_panes_action,
            self.right_panes_action,
        )

        self.build_file_menu()
        self.build_edit_menu()
        # Conventional order: File, Edit, View, Tools, Help.
        self.build_view_menu()
        self.build_tools_menu()
        self.build_help_menu()
        self.build_status_bar()
        self.build_photo_steps()
        # Every view's scene reports notices, such as a point outside the region.
        scenes: list[Canvas] = [widget.canvas]
        for _pane, scene in widget.image_panes.values():
            if all(scene is not known for known in scenes):
                scenes.append(scene)
        for scene in scenes:
            scene.status_message.connect(widget.workspace_feedback.flash)
        widget.canvas.photo_selection_changed.connect(
            self.update_photo_selection_indicator
        )
        widget.canvas.directory_set.connect(lambda _directory: self.update_enabled())
        widget.canvas.image_loaded.connect(lambda *_args: self.update_enabled())
        # Loading images changes the total in the always-visible image count.
        widget.canvas.image_loaded.connect(
            lambda *_args: self.update_photo_selection_indicator()
        )
        widget.canvas.directory_set.connect(
            lambda _directory: self.update_photo_selection_indicator()
        )
        self.update_photo_selection_indicator()
        self.update_enabled()

    # ------------------------------------------------------------------ menus

    def app_action(
        self,
        menu: QtWidgets.QMenu,
        text: str,
        slot: object,
        shortcut: QtGui.QKeySequence | str | list[QtGui.QKeySequence] | None = None,
    ) -> QtGui.QAction:
        """Add a menu action whose shortcut works in every DDG window.

        Args:
            menu: Target menu.
            text: Command name.
            slot: Callable run when triggered.
            shortcut: Optional key sequence(s).

        Returns:
            The new action.
        """
        action: QtGui.QAction = menu.addAction(text)
        action.triggered.connect(lambda _checked=False: slot())
        if shortcut:
            if isinstance(shortcut, list):
                action.setShortcuts(shortcut)
            else:
                action.setShortcut(QtGui.QKeySequence(shortcut))
            # Floating views are separate windows; shortcuts must still reach DDG.
            action.setShortcutContext(QtCore.Qt.ShortcutContext.ApplicationShortcut)
        return action

    def build_file_menu(self) -> None:
        """File: project commands, mirrored by the Project pane buttons."""
        widget: CentralWidget = self.centralWidget()
        point_widget = widget.point_widget
        menu: QtWidgets.QMenu = self.menuBar().addMenu(self.tr("File"))
        menu.setObjectName("File")
        self.app_action(menu, self.tr("Open Directory…"), widget.select_folder)
        self.app_action(menu, self.tr("Load Project…"), point_widget.load)
        menu.addSeparator()
        self.save_action: QtGui.QAction = self.app_action(
            menu, self.tr("Save"), self.save, QtGui.QKeySequence.StandardKey.Save
        )
        self.save_as_action: QtGui.QAction = self.app_action(
            menu, self.tr("Save As…"), widget.canvas.save, "Ctrl+Shift+S"
        )
        menu.addSeparator()
        self.import_action: QtGui.QAction = self.app_action(
            menu, self.tr("Import Classes and Fields…"), point_widget.import_metadata
        )
        export: QtWidgets.QMenu = point_widget.pushButtonExport.menu()
        export.setTitle(self.tr("Export"))
        self.export_menu: QtWidgets.QMenu = export
        menu.addMenu(export)
        menu.addSeparator()
        # Recover and Reset both replace the open project's data.
        recover: QtWidgets.QMenu = widget.workspace_feedback.recover_button.menu()
        recover.setTitle(self.tr("Recover"))
        menu.addMenu(recover)
        self.reset_action: QtGui.QAction = self.app_action(
            menu, self.tr("Reset…"), point_widget.reset
        )
        self.reset_action.setToolTip(point_widget.pushButtonReset.toolTip())
        menu.addSeparator()
        self.app_action(
            menu, self.tr("Quit"), self.quit, QtGui.QKeySequence.StandardKey.Quit
        )
        menu.setToolTipsVisible(True)

    def build_edit_menu(self) -> None:
        """Edit: undo, redo, and the selection commands of the right-click menu."""
        widget: CentralWidget = self.centralWidget()
        menu: QtWidgets.QMenu = self.menuBar().addMenu(self.tr("Edit"))
        menu.setObjectName("Edit")
        self.undo_action: QtGui.QAction = self.app_action(
            menu,
            self.tr("Undo"),
            widget.undo_global_history,
            QtGui.QKeySequence.keyBindings(QtGui.QKeySequence.StandardKey.Undo),
        )
        self.redo_action: QtGui.QAction = self.app_action(
            menu,
            self.tr("Redo"),
            widget.redo_global_history,
            [QtGui.QKeySequence("Ctrl+Y"), QtGui.QKeySequence("Ctrl+Shift+Z")],
        )
        menu.addSeparator()
        # These mirror the active view's right-click menu.
        self.edit_actions: dict[str, QtGui.QAction] = {}
        for key, text in (
            ("active_class_action", self.tr("Change to Active Class\tR")),
            ("move_action", self.tr("Move by Offset…")),
            ("delete_action", self.tr("Delete\tDel")),
            ("clear_action", self.tr("Clear Selection\tEsc")),
        ):
            if key == "delete_action":
                # Reclassify and move, then remove and clear.
                menu.addSeparator()
            self.edit_actions[key] = self.app_action(
                menu, text, lambda k=key: self.active_editor_action(k).trigger()
            )
            if key == "active_class_action":
                self.change_class_menu: QtWidgets.QMenu = menu.addMenu(
                    self.tr("Change Class")
                )
                self.change_class_menu.aboutToShow.connect(self.populate_change_class)
        menu.addSeparator()
        for key, text in (
            ("properties_action", self.tr("Properties…")),
            ("lock_action", self.tr("Lock")),
            ("unlock_action", self.tr("Unlock")),
        ):
            self.edit_actions[key] = self.app_action(
                menu, text, lambda k=key: self.active_editor_action(k).trigger()
            )
        menu.aboutToShow.connect(self.update_edit_menu)

    def active_editor_action(self, name: str) -> QtGui.QAction:
        """Return one of the active view's selection actions.

        Args:
            name: Attribute name on ``SelectionEditor``.

        Returns:
            The action, refreshed for the current selection.
        """
        _canvas, view = self.centralWidget()._active_annotation_context()
        editor = self.workspace_controls.editors[view]
        editor.update_menu()
        return getattr(editor, name)

    def update_edit_menu(self) -> None:
        """Enable Edit items to match the active view's selection."""
        for key, action in self.edit_actions.items():
            action.setEnabled(self.active_editor_action(key).isEnabled())
        self.change_class_menu.setEnabled(
            self.active_editor_action("change_class_action").isEnabled()
        )

    def populate_change_class(self) -> None:
        """List classes for the active view's selected dots."""
        _canvas, view = self.centralWidget()._active_annotation_context()
        editor = self.workspace_controls.editors[view]
        self.change_class_menu.clear()
        for name in editor.canvas.classes:
            self.change_class_menu.addAction(
                name, lambda target=name: editor.change_class(target)
            )

    def build_tools_menu(self) -> None:
        """Tools: the drawing and editing tools, then count-region commands."""
        widget: CentralWidget = self.centralWidget()
        controls: WorkspaceControls = self.workspace_controls
        menu: QtWidgets.QMenu = self.menuBar().addMenu(self.tr("Tools"))
        menu.setObjectName("Tools")
        # Mirrors the toolbar: Annotate | Edit | Count, then count-region commands.
        for mode in (
            InteractionMode.POINT,
            InteractionMode.TEXT_LABEL,
            InteractionMode.LINE,
            InteractionMode.POLYGON,
        ):
            menu.addAction(controls.actions[mode])
        menu.addSeparator()
        menu.addAction(controls.actions[InteractionMode.SELECT])
        menu.addMenu(controls.shape_menu)
        menu.addAction(controls.snap_action)
        menu.addAction(controls.trace_action)
        menu.addSeparator()
        menu.addAction(controls.actions[InteractionMode.COUNT])
        menu.addSeparator()
        region: QtWidgets.QMenu = menu.addMenu(self.tr("Count Region"))
        self.app_action(
            region,
            self.tr("Use Whole Image as Count Region"),
            widget.use_whole_image_count_region,
        )
        self.app_action(
            region, self.tr("Count Region QA…"), widget.show_count_region_qa
        )

    def build_view_menu(self) -> None:
        """View: Views, Panes, the display toggles, and their settings."""
        widget: CentralWidget = self.centralWidget()
        canvas: Canvas = widget.canvas
        controls: WorkspaceControls = self.workspace_controls
        menu: QtWidgets.QMenu = self.menuBar().addMenu(self.tr("View"))
        menu.setObjectName("View")
        self.views_menu.setTitle(self.tr("Views"))
        menu.addMenu(self.views_menu)
        panes_menu: QtWidgets.QMenu = menu.addMenu(self.tr("Panes"))
        panes_menu.addAction(self.left_panes_action)
        panes_menu.addAction(self.right_panes_action)
        panes_menu.addSeparator()
        for dock in self.panes.docks:
            panes_menu.addAction(dock.toggleViewAction())
        panes_menu.addSeparator()
        self.app_action(panes_menu, self.tr("Reset Layout"), self.panes.reset_layout)
        menu.addSeparator()
        # The Display toolbar's toggles, directly in View.
        menu.addAction(controls.display_actions["Points"])
        # The toolbar's Grid carries its settings menu; a menu item with a
        # submenu cannot toggle, so View gets a plain twin plus the settings.
        grid: QtGui.QAction = controls.display_actions["Grid"]
        self.grid_toggle_action: QtGui.QAction = menu.addAction(grid.text())
        self.grid_toggle_action.setCheckable(True)
        self.grid_toggle_action.setChecked(grid.isChecked())
        self.grid_toggle_action.toggled.connect(grid.setChecked)
        grid.toggled.connect(self.grid_toggle_action.setChecked)
        # The size and color widgets live in the toolbar's Grid menu (a widget
        # can sit in only one menu), so this item pops that menu up.
        self.app_action(
            menu,
            self.tr("Grid Settings…"),
            lambda: controls.grid_menu.popup(QtGui.QCursor.pos()),
        )
        menu.addAction(controls.display_actions["Navigator"])
        menu.addAction(controls.display_actions["Annotations"])
        menu.addSeparator()
        types: QtWidgets.QMenu = menu.addMenu(self.tr("Annotation Types"))
        self.annotation_types_menu: QtWidgets.QMenu = types
        self.annotation_type_actions: list[QtGui.QAction] = []
        for label, kind in (
            (self.tr("Landmarks"), AnnotationShape.POINT),
            (self.tr("Text Labels"), TEXT_LABEL),
            (self.tr("Lines"), AnnotationShape.LINE),
            (self.tr("Polygons"), AnnotationShape.POLYGON),
        ):
            action: QtGui.QAction = types.addAction(label)
            action.setCheckable(True)
            action.setChecked(canvas.annotation_type_visible(kind))
            action.toggled.connect(
                lambda visible, k=kind: widget.set_annotation_type_visible(k, visible)
            )
            self.annotation_type_actions.append(action)
        # Per-type choices only matter while Annotations is on.
        annotations: QtGui.QAction = controls.display_actions["Annotations"]
        annotations.toggled.connect(self.update_annotation_type_actions)
        region: QtWidgets.QMenu = menu.addMenu(self.tr("Count Region"))
        for label, getter, setter in (
            (
                self.tr("Dim Outside"),
                canvas.dim_outside_count_region_enabled,
                widget.set_dim_outside_count_region,
            ),
            (
                self.tr("Highlight Points Outside"),
                canvas.highlight_outside_count_region_points_enabled,
                canvas.set_highlight_outside_count_region_points,
            ),
            (
                self.tr("Notify When Adding Point Outside"),
                canvas.warn_outside_count_region_point_enabled,
                canvas.set_warn_outside_count_region_point,
            ),
        ):
            action = region.addAction(label)
            action.setCheckable(True)
            action.setChecked(getter())
            action.toggled.connect(setter)
        menu.addSeparator()
        self.app_action(
            menu, self.tr("Symbology…"), self.configure_annotation_symbology
        )
        self.update_annotation_type_actions(annotations.isChecked())

    def update_annotation_type_actions(self, enabled: bool) -> None:
        """Gray out per-type annotation items while Annotations is off.

        Args:
            enabled: Whether annotations are shown.
        """
        for action in self.annotation_type_actions:
            action.setEnabled(enabled)

    def build_help_menu(self) -> None:
        """Help: keyboard and mouse reference, language, and About."""
        menu: QtWidgets.QMenu = self.menuBar().addMenu(self.tr("Help"))
        menu.setObjectName("Help")
        self.app_action(menu, self.tr("Keyboard and Mouse"), self.show_shortcuts)
        language: QtWidgets.QMenu = menu.addMenu(self.tr("Language"))
        language.setObjectName("Language")
        language.addAction(self.tr("Chinese (Mandarin)"), self.zh_Hans_CN)
        language.addAction(self.tr("English"), self.en_US)
        language.addAction(self.tr("French"), self.fr_FR)
        language.addAction(self.tr("Hungarian"), self.hu_HU)
        language.addAction(self.tr("Spanish"), self.es_CO)
        language.addAction(self.tr("Vietnamese"), self.vi_VN)
        menu.addSeparator()
        self.app_action(menu, self.tr("About"), self.about_dialog.show)

    def build_status_bar(self) -> None:
        """Place the clickable Image Selection count and save indicator.

        The image count sits at the right end of the Working Directory row,
        next to the directory it counts; the save state stays in the status bar.
        """
        self.photo_selection_label: QtWidgets.QToolButton = QtWidgets.QToolButton(self)
        self.photo_selection_label.setObjectName("photoSelectionIndicator")
        self.photo_selection_label.setAutoRaise(True)
        self.photo_selection_label.setToolButtonStyle(
            QtCore.Qt.ToolButtonStyle.ToolButtonTextOnly
        )
        self.photo_selection_label.clicked.connect(
            lambda: self.panes.show_pane(self.photo_selection_editor)
        )
        directory_row: QtWidgets.QHBoxLayout = self.centralWidget().horizontalLayout
        # After the row's spacer, so the count is right-aligned.
        directory_row.addWidget(self.photo_selection_label)
        # Keep some of the elided path in view when the count shares the row.
        path: QtWidgets.QLabel = self.centralWidget().labelWorkingDirectory
        path.setMinimumWidth(path.fontMetrics().averageCharWidth() * 10)
        save_label: QtWidgets.QLabel = self.workspace_controls.save_indicator
        save_label.show()
        save_label.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        save_label.installEventFilter(self)

    def build_photo_steps(self) -> None:
        """Up/W and Down/S step the active view's photo from any DDG window."""
        widget: CentralWidget = self.centralWidget()
        self.previous_photo_action: QtGui.QAction = QtGui.QAction(
            self.tr("Previous Image"), self
        )
        self.next_photo_action: QtGui.QAction = QtGui.QAction(
            self.tr("Next Image"), self
        )
        for action, keys, direction in (
            (self.previous_photo_action, ("Up", "W"), -1),
            (self.next_photo_action, ("Down", "S"), 1),
        ):
            action.setShortcuts([QtGui.QKeySequence(key) for key in keys])
            action.setShortcutContext(QtCore.Qt.ShortcutContext.ApplicationShortcut)
            action.triggered.connect(
                lambda _checked=False, step=direction: widget.step_active_image(step)
            )
            self.addAction(action)
        QtWidgets.QApplication.instance().installEventFilter(self)

    def eventFilter(self, watched: QtCore.QObject, event: QtCore.QEvent) -> bool:
        """Let lists and text fields keep arrow and letter keys; click-to-save.

        Args:
            watched: Object receiving the event.
            event: Qt event.

        Returns:
            Whether the event was handled here.
        """
        if (
            event.type() == QtCore.QEvent.Type.ShortcutOverride
            and isinstance(event, QtGui.QKeyEvent)
            and event.key() in STEP_KEYS
            and event.modifiers() == QtCore.Qt.KeyboardModifier.NoModifier
            and isinstance(QtWidgets.QApplication.focusWidget(), EDITING_FOCUS)
        ):
            # Accepting the override hands the key to the focused widget.
            event.accept()
            return True
        if (
            watched is self.workspace_controls.save_indicator
            and event.type() == QtCore.QEvent.Type.MouseButtonRelease
        ):
            if self.centralWidget().canvas.dirty:
                self.save()
            return True
        return super().eventFilter(watched, event)

    def save(self) -> None:
        """Save to the project file, asking for a path the first time."""
        self.centralWidget().canvas.quick_save()

    def update_enabled(self) -> None:
        """Disable commands that need an open folder or a loaded photo."""
        widget: CentralWidget = self.centralWidget()
        has_project: bool = bool(widget.canvas.directory and widget.canvas.points)
        has_photo: bool = any(
            canvas.current_image_name for _pane, canvas in widget.image_panes.values()
        )
        self.photo_selection_editor.load_button.setEnabled(has_project)
        self.views_menu.setEnabled(has_photo)
        self.views_button.setEnabled(has_photo)
        for mode, action in self.workspace_controls.actions.items():
            if mode is not InteractionMode.COUNT:
                action.setEnabled(has_photo)

    def createPopupMenu(self) -> QtWidgets.QMenu:
        """Right-click on a toolbar or pane title lists the panes, not toolbars.

        Returns:
            Menu with the group toggles and each pane.
        """
        menu: QtWidgets.QMenu = QtWidgets.QMenu(self)
        menu.addAction(self.left_panes_action)
        menu.addAction(self.right_panes_action)
        menu.addSeparator()
        for dock in self.panes.docks:
            menu.addAction(dock.toggleViewAction())
        return menu

    def show_shortcuts(self) -> None:
        """Show the non-modal Keyboard and Mouse reference."""
        if self.shortcuts_window is None:
            self.shortcuts_window = ShortcutsWindow(self)
        self.shortcuts_window.show()
        self.shortcuts_window.raise_()
        self.shortcuts_window.activateWindow()

    def configure_annotation_symbology(self) -> None:
        """Open annotation symbology settings and refresh visible annotations."""
        dialog: AnnotationSymbologyDialog = AnnotationSymbologyDialog(self)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.centralWidget().refresh_annotation_styles()

    def load_photo_selection(self) -> None:
        """Open a companion selection and apply it to the current project."""
        widget: CentralWidget = self.centralWidget()
        if not widget.canvas.directory or not widget.canvas.points:
            return
        selected: PhotoSelection | None = widget.canvas.photo_selection
        initial_folder: str = (
            str(selected.source.parent)
            if selected and selected.source
            else widget.canvas.directory
        )
        file_name: str
        file_name, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            self.tr("Load Image Selection"),
            initial_folder,
            self.tr("JSON files (*.json)"),
        )
        if not file_name:
            return
        try:
            widget.apply_photo_selection(read_photo_selection(Path(file_name)))
        except (OSError, ValueError) as error:
            message: QtWidgets.QMessageBox = QtWidgets.QMessageBox(self)
            message.setIcon(QtWidgets.QMessageBox.Icon.Warning)
            message.setWindowTitle(self.tr("Image Selection"))
            lines: list[str] = str(error).splitlines()
            message.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            message.setText("\n".join(lines[:4]))
            if len(lines) > 4:
                message.setDetailedText(str(error))
            message.exec()

    def update_photo_selection_indicator(self) -> None:
        """Show how many project images are selected, with or without a JSON.

        The count stays visible whenever images are loaded, so it is always a
        click target for the Image Selection pane.
        """
        canvas: Canvas = self.centralWidget().canvas
        selection: PhotoSelection | None = canvas.photo_selection
        edited: bool = (
            selection is not None and selection.description == EDITED_DESCRIPTION
        )
        total: int = len(canvas.points)
        self.photo_selection_label.setVisible(bool(total))
        if selection is None:
            self.photo_selection_label.setText(
                self.tr("{} of {} images selected").format(total, total)
            )
            self.photo_selection_label.setToolTip(
                self.tr("All images · click to open Image Selection")
            )
        else:
            self.photo_selection_label.setText(
                self.tr("{} of {} images selected").format(
                    len(selection.names), len(canvas.points)
                )
            )
            lines: list[str] = [selection.description]
            original: PhotoSelection | None = selection.original
            if edited and original is not None and original.source is not None:
                lines.append(self.tr("Based on {}").format(original.source))
            if selection.source is not None and (
                not edited or original is None or selection.source != original.source
            ):
                lines.append(str(selection.source))
            self.photo_selection_label.setToolTip("\n".join(lines))

    def edit_photo_selection(self) -> None:
        """Show the Image Selection pane."""
        self.panes.show_pane(self.photo_selection_editor)

    def closeEvent(self, event):
        widget: CentralWidget = self.centralWidget()
        if widget.image_workspace is not None and not widget.image_workspace.can_switch():
            event.ignore()
            return
        if widget.canvas.dirty_data_check():
            self.panes.save()
            QtWidgets.QApplication.instance().removeEventFilter(self)
            if widget.image_workspace is not None:
                widget.image_workspace.shutdown()
            event.accept()
        else:
            event.ignore()

    def display_exception(self, error):
        self.error_widget.clear()
        for line in error:
            self.error_widget.append(line)
        self.error_widget.show()

    def en_US(self):
        settings = QtCore.QSettings("AMNH", "DotDotGoose")
        settings.setValue('locale', 'en_US')
        self.restart_message()

    def es_CO(self):
        settings = QtCore.QSettings("AMNH", "DotDotGoose")
        settings.setValue('locale', 'es_CO')
        self.restart_message()

    def fr_FR(self):
        settings = QtCore.QSettings("AMNH", "DotDotGoose")
        settings.setValue('locale', 'fr')
        self.restart_message()

    def hu_HU(self):
        settings = QtCore.QSettings("AMNH", "DotDotGoose")
        settings.setValue('locale', 'hu')
        self.restart_message()

    def vi_VN(self):
        settings = QtCore.QSettings("AMNH", "DotDotGoose")
        settings.setValue('locale', 'vi_VN')
        self.restart_message()

    def zh_Hans_CN(self):
        settings = QtCore.QSettings("AMNH", "DotDotGoose")
        settings.setValue('locale', 'zh_Hans_CN')
        self.restart_message()

    def restart_message(self):
        QtWidgets.QMessageBox.warning(self, self.tr('Restart Required'), self.tr('You must restart the application for the language setting to be applied.'), QtWidgets.QMessageBox.StandardButton.Ok)

    def quit(self):
        self.close()
