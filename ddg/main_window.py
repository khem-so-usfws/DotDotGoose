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
from ddg.workspace_controls import WorkspaceControls


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        """Initialize the DDG main window, menus, and Compare controls."""
        QtWidgets.QMainWindow.__init__(self)
        self.setWindowTitle('DotDotGoose [v {}]'.format(__version__))
        self.setWindowIcon(QtGui.QIcon("icons:ddg.png"))
        self.setCentralWidget(CentralWidget(dockable_panes=True))
        self.about_dialog = AboutDialog(self)

        self.error_widget = QtWidgets.QTextBrowser()
        self.error_widget.setWindowTitle(self.tr('EXCEPTION DETECTED'))
        self.error_widget.setWindowModality(QtCore.Qt.WindowModality.ApplicationModal)
        self.error_widget.resize(900, 500)

        self.setMenuBar(QtWidgets.QMenuBar())
        self.menuBar().setNativeMenuBar(False)
        menu = self.menuBar().addMenu(self.tr('File'))
        menu.setObjectName('File')
        menu.addAction(self.tr('Quit'), self.quit)

        view_menu: QtWidgets.QMenu = self.menuBar().addMenu(self.tr("View"))
        view_menu.setObjectName("View")
        photo_menu: QtWidgets.QMenu = view_menu.addMenu(self.tr("Photo Selection"))
        photo_menu.addAction(self.tr("Load Selection JSON…"), self.load_photo_selection)
        self.photo_selection_editor: PhotoSelectionEditor = PhotoSelectionEditor(
            self.centralWidget(), self
        )
        self.addDockWidget(
            QtCore.Qt.DockWidgetArea.RightDockWidgetArea, self.photo_selection_editor
        )
        self.photo_selection_editor.hide()
        self.edit_photo_selection_action: QtGui.QAction = photo_menu.addAction(
            self.tr("Edit Selection"), self.edit_photo_selection
        )
        self.save_photo_selection_action: QtGui.QAction = photo_menu.addAction(
            self.tr("Save Selection As…"), self.photo_selection_editor.save_as
        )
        self.restore_photo_selection_action: QtGui.QAction = photo_menu.addAction(
            self.tr("Restore Imported Selection"),
            self.photo_selection_editor.restore_original,
        )
        photo_menu.addSeparator()
        self.show_all_photos_action: QtGui.QAction = photo_menu.addAction(
            self.tr("Show All Photos"),
            lambda: self.centralWidget().apply_photo_selection(None),
        )
        self.photo_selection_label: QtWidgets.QLabel = QtWidgets.QLabel(self)
        self.photo_selection_label.setObjectName("photoSelectionIndicator")
        self.statusBar().addPermanentWidget(self.photo_selection_label)
        self.centralWidget().canvas.photo_selection_changed.connect(
            self.update_photo_selection_indicator
        )
        self.centralWidget().canvas.status_message.connect(
            lambda message: self.statusBar().showMessage(message, 8000)
        )
        self.update_photo_selection_indicator()
        self.navigator_action: QtGui.QAction = view_menu.addAction(
            self.tr("Show Image Navigators")
        )
        self.navigator_action.setCheckable(True)
        for pane, _canvas in self.centralWidget().image_panes.values():
            self.navigator_action.toggled.connect(pane.graphics_view.set_navigator_enabled)

        sidebar_toolbar: QtWidgets.QToolBar = self.addToolBar(self.tr("Sidebars"))
        sidebar_toolbar.setObjectName("sidebarToolbar")
        sidebar_toolbar.setMovable(False)
        sidebar_toolbar.setFloatable(False)
        self.left_sidebar_action: QtGui.QAction = view_menu.addAction(
            self.tr("Left sidebar")
        )
        self.left_sidebar_action.setCheckable(True)
        self.left_sidebar_action.setChecked(True)
        self.left_sidebar_action.setToolTip(self.tr("Show or hide classes and counts"))
        self.left_sidebar_action.toggled.connect(
            self.centralWidget().framePointWidget.setVisible
        )
        sidebar_toolbar.addAction(self.left_sidebar_action)
        self.right_sidebar_action: QtGui.QAction = view_menu.addAction(
            self.tr("Right sidebar")
        )
        self.right_sidebar_action.setCheckable(True)
        self.right_sidebar_action.setChecked(True)
        self.right_sidebar_action.setToolTip(
            self.tr("Show or hide image data and custom fields")
        )
        self.right_sidebar_action.toggled.connect(
            self.centralWidget().frameCustomField.setVisible
        )
        sidebar_toolbar.addAction(self.right_sidebar_action)
        move_dots_action: QtGui.QAction = view_menu.addAction(
            self.tr("Move Dots by Pixel Offset…")
        )
        move_dots_action.triggered.connect(self.centralWidget().move_selected_dots)
        view_menu.addSeparator()
        self.compare_action: QtGui.QAction = view_menu.addAction(
            self.tr("Panes")
        )
        self.compare_action.setCheckable(True)
        self.compare_action.setChecked(False)
        self.compare_action.toggled.connect(
            self.centralWidget().set_compare_enabled
        )
        self.centralWidget().compare_enabled_changed.connect(
            self.compare_action.setChecked
        )

        compare_layout_menu: QtWidgets.QMenu = view_menu.addMenu(
            self.tr("Pane Layout")
        )
        self.compare_layout_group: QtGui.QActionGroup = QtGui.QActionGroup(self)
        self.compare_layout_group.setExclusive(True)
        self.compare_1x2_action: QtGui.QAction = compare_layout_menu.addAction(
            self.tr("1×2 Side by Side")
        )
        self.compare_1x2_action.setCheckable(True)
        self.compare_2x1_action: QtGui.QAction = compare_layout_menu.addAction(
            self.tr("2×1 Stacked")
        )
        self.compare_2x1_action.setCheckable(True)
        self.compare_layout_group.addAction(self.compare_1x2_action)
        self.compare_layout_group.addAction(self.compare_2x1_action)
        self.compare_1x2_action.triggered.connect(
            lambda: self.centralWidget().set_compare_layout("1x2")
        )
        self.compare_2x1_action.triggered.connect(
            lambda: self.centralWidget().set_compare_layout("2x1")
        )
        if self.centralWidget().compare_layout() == "2x1":
            self.compare_2x1_action.setChecked(True)
        else:
            self.compare_1x2_action.setChecked(True)
        self.centralWidget().compare_layout_changed.connect(
            self._compare_layout_changed
        )

        annotation_menu: QtWidgets.QMenu = self.menuBar().addMenu(
            self.tr("Annotations")
        )
        annotation_menu.setObjectName("Annotations")
        select_annotation_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Select Dots and Annotations")
        )
        select_annotation_action.setShortcut(QtGui.QKeySequence("Ctrl+Shift+E"))
        select_annotation_action.triggered.connect(self.start_annotation_selection)

        annotation_properties_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Annotation Properties...")
        )
        annotation_properties_action.triggered.connect(
            self.centralWidget().edit_selected_annotation_properties
        )
        lock_annotation_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Lock Selected Annotation")
        )
        lock_annotation_action.triggered.connect(
            lambda: self.centralWidget().set_selected_annotation_locked(True)
        )
        unlock_annotation_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Unlock Selected Annotation")
        )
        unlock_annotation_action.triggered.connect(
            lambda: self.centralWidget().set_selected_annotation_locked(False)
        )

        annotation_menu.addSeparator()
        draw_landmark_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Draw Landmark Point")
        )
        draw_landmark_action.setShortcut(QtGui.QKeySequence("Ctrl+Shift+M"))
        draw_landmark_action.triggered.connect(self.start_landmark_point)

        draw_text_label_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Add Text Label")
        )
        draw_text_label_action.triggered.connect(self.start_text_label)

        draw_line_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Draw Cutline")
        )
        draw_line_action.setShortcut(QtGui.QKeySequence("Ctrl+Shift+L"))
        draw_line_action.triggered.connect(self.start_cutline)

        draw_polygon_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Draw Count Region Polygon")
        )
        draw_polygon_action.setShortcut(QtGui.QKeySequence("Ctrl+Shift+P"))
        draw_polygon_action.triggered.connect(self.start_count_region_polygon)

        use_whole_image_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Use Whole Image as Count Region")
        )
        use_whole_image_action.triggered.connect(
            self.centralWidget().use_whole_image_count_region
        )

        annotation_menu.addSeparator()
        dim_outside_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Dim Outside Count Region")
        )
        dim_outside_action.setCheckable(True)
        dim_outside_action.setChecked(
            self.centralWidget().canvas.dim_outside_count_region_enabled()
        )
        dim_outside_action.toggled.connect(
            self.centralWidget().set_dim_outside_count_region
        )

        highlight_outside_points_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Highlight Points Outside Count Region")
        )
        highlight_outside_points_action.setCheckable(True)
        highlight_outside_points_action.setChecked(
            self.centralWidget().canvas.highlight_outside_count_region_points_enabled()
        )
        highlight_outside_points_action.toggled.connect(
            self.centralWidget().canvas.set_highlight_outside_count_region_points
        )

        warn_outside_point_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Warn When Adding Point Outside Count Region")
        )
        warn_outside_point_action.setCheckable(True)
        warn_outside_point_action.setChecked(
            self.centralWidget().canvas.warn_outside_count_region_point_enabled()
        )
        warn_outside_point_action.toggled.connect(
            self.centralWidget().canvas.set_warn_outside_count_region_point
        )

        count_region_qa_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Count Region QA...")
        )
        count_region_qa_action.triggered.connect(
            self.centralWidget().show_count_region_qa
        )

        annotation_menu.addSeparator()
        show_points_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Show Point Annotations")
        )
        show_points_action.setCheckable(True)
        show_points_action.setChecked(
            self.centralWidget().canvas.annotation_type_visible(
                AnnotationShape.POINT
            )
        )
        show_points_action.toggled.connect(
            lambda visible: self.centralWidget().set_annotation_type_visible(
                AnnotationShape.POINT, visible
            )
        )

        show_text_labels_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Show Text Labels")
        )
        show_text_labels_action.setCheckable(True)
        show_text_labels_action.setChecked(
            self.centralWidget().canvas.annotation_type_visible(TEXT_LABEL)
        )
        show_text_labels_action.toggled.connect(
            lambda visible: self.centralWidget().set_annotation_type_visible(
                TEXT_LABEL, visible
            )
        )

        show_lines_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Show Line Annotations")
        )
        show_lines_action.setCheckable(True)
        show_lines_action.setChecked(
            self.centralWidget().canvas.annotation_type_visible(
                AnnotationShape.LINE
            )
        )
        show_lines_action.toggled.connect(
            lambda visible: self.centralWidget().set_annotation_type_visible(
                AnnotationShape.LINE, visible
            )
        )

        show_polygons_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Show Polygon Annotations")
        )
        show_polygons_action.setCheckable(True)
        show_polygons_action.setChecked(
            self.centralWidget().canvas.annotation_type_visible(
                AnnotationShape.POLYGON
            )
        )
        show_polygons_action.toggled.connect(
            lambda visible: self.centralWidget().set_annotation_type_visible(
                AnnotationShape.POLYGON, visible
            )
        )

        annotation_menu.addSeparator()
        symbology_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Symbology...")
        )
        symbology_action.triggered.connect(self.configure_annotation_symbology)

        annotation_menu.addSeparator()
        cancel_annotation_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Cancel Annotation")
        )
        cancel_annotation_action.triggered.connect(
            self.centralWidget().cancel_annotation
        )
        self.centralWidget().graphicsView.annotation_mode_changed.connect(
            self.annotation_mode_changed
        )
        self.centralWidget().reference_graphics_view.annotation_mode_changed.connect(
            self.reference_annotation_mode_changed
        )
        self.centralWidget().annotation_tool_armed.connect(
            self.compare_annotation_tool_armed
        )

        annotation_menu.addSeparator()
        annotation_help_action: QtGui.QAction = annotation_menu.addAction(
            self.tr("Annotation Help...")
        )
        annotation_help_action.triggered.connect(self.show_annotation_help)

        self.annotation_mode_changed(
            self.centralWidget().graphicsView.interaction_mode.value
        )

        menu = self.menuBar().addMenu(self.tr('Language'))
        menu.setObjectName('Language')
        menu.addAction(self.tr('Chinese (Mandarin)'), self.zh_Hans_CN)
        menu.addAction(self.tr('English'), self.en_US)
        menu.addAction(self.tr('French'), self.fr_FR)
        menu.addAction(self.tr('Hungarian'), self.hu_HU)
        menu.addAction(self.tr('Spanish'), self.es_CO)
        menu.addAction(self.tr('Vietnamese'), self.vi_VN)

        self.menuBar().addSeparator()

        self.menuBar().addAction(self.tr("About"), self.about_dialog.show)
        self.workspace_controls: WorkspaceControls = WorkspaceControls(
            self,
            sidebar_toolbar,
            {
                InteractionMode.POINT: draw_landmark_action,
                InteractionMode.TEXT_LABEL: draw_text_label_action,
                InteractionMode.LINE: draw_line_action,
                InteractionMode.POLYGON: draw_polygon_action,
                InteractionMode.SELECT: select_annotation_action,
            },
            self.navigator_action,
        )

    def _compare_layout_changed(self, layout_name: str) -> None:
        """Keep compare-layout menu checks synchronized with the central view."""
        self.compare_1x2_action.setChecked(layout_name == "1x2")
        self.compare_2x1_action.setChecked(layout_name == "2x1")

    def annotation_mode_changed(self, mode: str) -> None:
        """Show concise guidance when annotation mode changes.

        Args:
            mode: Current graphics-view interaction mode.
        """
        if mode == "select":
            self.statusBar().showMessage(
                self.tr(
                    "Select: drag selected dots or annotations to move; "
                    "Delete removes selected items. Use Edit Shape for "
                    "reshaping and vertex edits."
                )
            )
        elif mode == "point":
            self.statusBar().showMessage(
                self.tr(
                    "Landmark point: click once to place; C+drag pans; "
                    "Z/X+drag zoom; Esc to cancel."
                )
            )
        elif mode == InteractionMode.TEXT_LABEL.value:
            self.statusBar().showMessage(
                self.tr(
                    "Text Label: click an image to place a label and enter its text."
                )
            )
        elif mode == "line":
            self.statusBar().showMessage(
                self.tr(
                    "Cutline: click vertices; C+drag pans; Z/X+drag zoom; "
                    "Enter or double-click to finish; Esc to cancel."
                )
            )
        elif mode == "polygon":
            self.statusBar().showMessage(
                self.tr(
                    "Count-region polygon: click vertices; C+drag pans; "
                    "Z/X+drag zoom; Enter or double-click to finish; Esc to cancel."
                )
            )
        else:
            self.statusBar().showMessage(
                self.tr(
                    "Count mode: click adds a point; Shift+drag selects points; "
                    "C+drag pans; Z+drag zooms in; X+drag zooms out."
                )
            )

    def compare_annotation_tool_armed(self, mode: str) -> None:
        """Show guidance while a drawing tool awaits its target image pane.

        Args:
            mode: Armed annotation interaction mode.
        """
        if mode == "point":
            message: str = self.tr(
                "Landmark point: click an image pane to place it; "
                "Esc to cancel."
            )
        elif mode == "line":
            message = self.tr(
                "Cutline armed: click an image pane to place the "
                "first vertex; then Enter/double-click to finish."
            )
        elif mode == "polygon":
            message = self.tr(
                "Count-region polygon armed: click an image pane "
                "to place the first vertex; then Enter/double-click to finish."
            )
        else:
            self.annotation_mode_changed("count")
            return
        self.statusBar().showMessage(message)

    def reference_annotation_mode_changed(self, mode: str) -> None:
        """Show the same tool guidance for either editable pane.

        Args:
            mode: Reference pane's current interaction mode.
        """
        self.annotation_mode_changed(mode)

    def show_annotation_help(self) -> None:
        """Show concise built-in help for native annotation controls."""
        help_text: str = self.tr(
            "Normal counting\n"
            "  Click: add point in the selected class\n"
            "  Shift+drag: select points\n"
            "  C+drag: temporarily pan\n"
            "  Z+drag: rectangle zoom in\n"
            "  X+drag: rectangle zoom out\n"
            "  Mouse wheel: incremental zoom\n\n"
            "Image panes\n"
            "  Panes opens up to four editable images.\n"
            "  Drag a title bar or use More to float or dock a pane.\n"
            "  Click a pane directly to activate it and begin editing.\n\n"
            "Native annotations\n"
            "  Toolbar tools apply to all panes and stay selected.\n"
            "  Count dots returns to counting; Esc clears selection/cancels a draft.\n"
            "  Landmark: one point per click\n"
            "  Text Label: click an image, type a caption, then press Enter\n"
            "  Cutline: click vertices, Enter/double-click to finish\n"
            "  Count region: click vertices, Enter/double-click to finish\n"
            "  Select: click dots or annotations; Shift+click toggles selection\n"
            "  Shift+drag selects enclosed items\n"
            "  Drag selected items to move; Delete removes; Esc clears selection\n"
            "  Edit Shape: Reshape, Trim/Extend, or Edit Vertices on one annotation\n"
            "  Snap: optional point placement on vertices and edges\n"
            "  Trace: join and leave a cutline while drawing or reshaping a polygon\n"
            "  Enter applies a shape preview; Esc cancels its draft\n"
            "  C/Z/X navigation overrides also work while annotating\n"
            "  Ctrl+Z/Ctrl+Y: undo/redo edits chronologically across panes\n\n"
            "Count regions\n"
            "  Point centers inside any count_region polygon are valid.\n"
            "  Count Region QA can navigate points outside the valid area."
        )
        QtWidgets.QMessageBox.information(
            self, self.tr("Native Annotation Help"), help_text
        )

    def configure_annotation_symbology(self) -> None:
        """Open annotation symbology settings and refresh visible annotations."""
        dialog: AnnotationSymbologyDialog = AnnotationSymbologyDialog(self)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self.centralWidget().refresh_annotation_styles()

    def start_annotation_selection(self) -> None:
        """Start native annotation selection/edit mode."""
        self.centralWidget().workspace_feedback.controls.select_tool(
            InteractionMode.SELECT
        )

    def start_landmark_point(self) -> None:
        """Start native landmark point drawing."""
        self.centralWidget().workspace_feedback.controls.select_tool(
            InteractionMode.POINT
        )

    def start_text_label(self) -> None:
        """Start text label placement in all image panes."""
        self.workspace_controls.select_tool(InteractionMode.TEXT_LABEL)

    def load_photo_selection(self) -> None:
        """Open a companion selection and apply it to the current project."""
        widget: CentralWidget = self.centralWidget()
        if not widget.canvas.directory or not widget.canvas.points:
            QtWidgets.QMessageBox.information(
                self,
                self.tr("Photo Selection"),
                self.tr("Open the photo folder or a DDG project first."),
            )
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
            self.tr("Load Photo Selection JSON"),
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
            message.setWindowTitle(self.tr("Photo Selection"))
            lines: list[str] = str(error).splitlines()
            message.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            message.setText("\n".join(lines[:4]))
            if len(lines) > 4:
                message.setDetailedText(str(error))
            message.exec()

    def update_photo_selection_indicator(self) -> None:
        """Show how many project photos are in the active filter."""
        canvas: Canvas = self.centralWidget().canvas
        selection: PhotoSelection | None = canvas.photo_selection
        edited: bool = (
            selection is not None and selection.description == EDITED_DESCRIPTION
        )
        self.show_all_photos_action.setEnabled(selection is not None)
        self.save_photo_selection_action.setEnabled(edited)
        self.restore_photo_selection_action.setEnabled(edited)
        self.photo_selection_label.setVisible(selection is not None)
        if selection is not None:
            self.photo_selection_label.setText(
                self.tr("Selected photos · {} of {}").format(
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
        """Show the photo selection editor for the open project."""
        if not self.centralWidget().canvas.points:
            QtWidgets.QMessageBox.information(
                self,
                self.tr("Photo Selection"),
                self.tr("Open the photo folder or a DDG project first."),
            )
            return
        self.photo_selection_editor.show()
        self.photo_selection_editor.raise_()
        self.photo_selection_editor.refresh()

    def start_cutline(self) -> None:
        """Start native cutline drawing."""
        self.centralWidget().workspace_feedback.controls.select_tool(
            InteractionMode.LINE
        )

    def start_count_region_polygon(self) -> None:
        """Start native count-region polygon drawing."""
        self.centralWidget().workspace_feedback.controls.select_tool(
            InteractionMode.POLYGON
        )

    def closeEvent(self, event):
        widget: CentralWidget = self.centralWidget()
        if widget.image_workspace is not None and not widget.image_workspace.can_switch():
            event.ignore()
            return
        if widget.canvas.dirty_data_check():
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
