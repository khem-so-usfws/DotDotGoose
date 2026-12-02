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
import os
import sys
from typing import TYPE_CHECKING, Callable
from PyQt6 import QtCore, QtGui, QtWidgets, uic

from .chip_dialog import ChipDialog

if TYPE_CHECKING:
    from .canvas import Canvas

# from .ui_point_widget import Ui_Pointwidget as WIDGET
if getattr(sys, 'frozen', False):
    bundle_dir = sys._MEIPASS
else:
    bundle_dir = os.path.dirname(__file__)
WIDGET, _ = uic.loadUiType(os.path.join(bundle_dir, 'point_widget.ui'))


class PointWidget(QtWidgets.QWidget, WIDGET):
    hide_custom_fields = QtCore.pyqtSignal(bool)

    def __init__(self, canvas, parent=None):
        QtWidgets.QWidget.__init__(self, parent)
        self.setupUi(self)
        self.canvas = canvas
        self.load_active_image: Callable[[str], None] | None = None
        self.active_image_canvas: Callable[[], Canvas] | None = None

        self.pushButtonAddClass.clicked.connect(self.add_class)
        self.pushButtonRemoveClass.clicked.connect(self.remove_class)
        self.pushButtonImport.clicked.connect(self.import_metadata)
        self.pushButtonSave.clicked.connect(self.canvas.save)
        self.pushButtonLoadPoints.clicked.connect(self.load)
        self.pushButtonReset.clicked.connect(self.reset)
        self.pushButtonExport.clicked.connect(self.export)

        self.pushButtonExport.setIcon(QtGui.QIcon('icons:export.svg'))
        self.pushButtonReset.setIcon(QtGui.QIcon('icons:reset.svg'))
        self.pushButtonReset.setStyleSheet('text-align: left;')
        self.pushButtonImport.setIcon(QtGui.QIcon('icons:import.svg'))
        self.pushButtonImport.setStyleSheet('text-align: left;')
        self.pushButtonSave.setIcon(QtGui.QIcon('icons:save.svg'))
        self.pushButtonSave.setStyleSheet('text-align: left;')
        self.pushButtonLoadPoints.setIcon(QtGui.QIcon('icons:load.svg'))
        self.pushButtonLoadPoints.setStyleSheet('text-align: left;')
        self.pushButtonRemoveClass.setIcon(QtGui.QIcon('icons:delete.svg'))
        self.pushButtonAddClass.setIcon(QtGui.QIcon('icons:add.svg'))

        self.tableWidgetClasses.verticalHeader().setVisible(False)
        self.tableWidgetClasses.horizontalHeader().setMinimumSectionSize(1)
        self.tableWidgetClasses.horizontalHeader().setStretchLastSection(False)
        self.tableWidgetClasses.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeMode.Stretch)
        self.tableWidgetClasses.setColumnWidth(1, 30)
        self.tableWidgetClasses.cellClicked.connect(self.cell_clicked)
        self.tableWidgetClasses.cellChanged.connect(self.cell_changed)
        self.tableWidgetClasses.selectionModel().selectionChanged.connect(self.selection_changed)

        self.checkBoxDisplayPoints.toggled.connect(self.display_points)
        self.checkBoxDisplayGrid.toggled.connect(self.display_grid)
        self.canvas.image_loading.connect(self.set_sliders)
        self.canvas.image_loaded.connect(self.image_loaded)
        self.canvas.update_point_count.connect(self.update_point_count)
        self.canvas.points_loaded.connect(self.points_loaded)
        self.canvas.photo_selection_changed.connect(self.display_count_tree)
        self.canvas.metadata_imported.connect(self.display_count_tree)

        self.model = QtGui.QStandardItemModel()
        self.current_model_index = QtCore.QModelIndex()
        self.treeView.setModel(self.model)
        self.reset_model()
        self.treeView.doubleClicked.connect(self.select_model_item)
        # A collapsed image row shows its total; expanded, its class rows do.
        self.treeView.expanded.connect(self.show_image_total)
        self.treeView.collapsed.connect(self.show_image_total)

        self.spinBoxPointRadius.valueChanged.connect(self.canvas.set_point_radius)
        self.spinBoxGrid.valueChanged.connect(self.canvas.set_grid_size)

        icon = QtGui.QPixmap(20, 20)
        icon.fill(QtCore.Qt.GlobalColor.yellow)
        self.labelPointColor.setPixmap(icon)
        self.labelPointColor.mousePressEvent = self.change_active_point_color
        icon = QtGui.QPixmap(20, 20)
        icon.fill(QtCore.Qt.GlobalColor.white)
        self.labelGridColor.setPixmap(icon)
        self.labelGridColor.mousePressEvent = self.change_grid_color

        self.checkBoxImageFields.clicked.connect(self.hide_custom_fields.emit)
        self.horizontalSliderBrightness.valueChanged.connect(self.set_brightness)
        self.horizontalSliderContrast.valueChanged.connect(self.set_contrast)

    def add_class(self) -> None:
        """Add a class row and start editing its name in place."""
        base: str = self.tr("New class")
        class_name: str = base
        number: int = 2
        while class_name in self.canvas.classes:
            class_name = f"{base} {number}"
            number += 1
        self.canvas.add_class(class_name)
        self.display_classes()
        self.display_count_tree()
        row: int = self.canvas.classes.index(class_name)
        self.tableWidgetClasses.selectRow(row)
        item: QtWidgets.QTableWidgetItem | None = self.tableWidgetClasses.item(row, 0)
        if item is not None:
            self.tableWidgetClasses.setCurrentItem(item)
            self.tableWidgetClasses.editItem(item)

    def display_grid(self, display):
        self.canvas.toggle_grid(display=display)

    def display_points(self, display):
        self.canvas.toggle_points(display=display)

    def cell_changed(self, row, column):
        if column == 0:
            old_class = self.canvas.classes[row]
            new_class = self.tableWidgetClasses.item(row, column).text()
            if old_class != new_class:
                self.tableWidgetClasses.selectionModel().clear()
                self.canvas.rename_class(old_class, new_class)
                self.display_classes()
                self.display_count_tree()

    def cell_clicked(self, row, column):
        if column == 1:
            color = QtWidgets.QColorDialog.getColor()
            if color.isValid():
                self.canvas.colors[self.canvas.classes[row]] = color
                self.canvas.dirty = True
                item = QtWidgets.QTableWidgetItem()
                icon = QtGui.QPixmap(20, 20)
                icon.fill(color)
                item.setData(QtCore.Qt.ItemDataRole.DecorationRole, icon)
                self.tableWidgetClasses.setItem(row, 1, item)
                self.canvas.display_points()

    def change_active_point_color(self, event):
        color = QtWidgets.QColorDialog.getColor()
        if color.isValid():
            self.set_active_point_color(color)

    def change_grid_color(self, event):
        color = QtWidgets.QColorDialog.getColor()
        if color.isValid():
            self.set_grid_color(color)

    def display_classes(self):
        self.tableWidgetClasses.setRowCount(len(self.canvas.classes))
        row = 0
        for class_name in self.canvas.classes:
            item = QtWidgets.QTableWidgetItem(class_name)
            self.tableWidgetClasses.setItem(row, 0, item)

            item = QtWidgets.QTableWidgetItem()
            icon = QtGui.QPixmap(20, 20)
            icon.fill(self.canvas.colors[class_name])
            item.setData(QtCore.Qt.ItemDataRole.DecorationRole, icon)
            self.tableWidgetClasses.setItem(row, 1, item)
            row += 1
        self.tableWidgetClasses.selectionModel().clear()

    def display_count_tree(self) -> None:
        """List count data for the current photo scope in filename order.

        Expanded photos and the scroll position survive the rebuild, so editing
        the photo selection does not collapse the tree.
        """
        # The current photo's row is expanded automatically; keep only rows
        # the analyst expanded so that navigation does not accumulate rows.
        previous: str = (
            self.model.itemFromIndex(self.current_model_index).text()
            if self.current_model_index.isValid()
            else ""
        )
        expanded: set[str] = {
            self.model.item(row).text()
            for row in range(self.model.rowCount())
            if self.treeView.isExpanded(self.model.item(row).index())
        } - {previous}
        scroll: QtWidgets.QScrollBar = self.treeView.verticalScrollBar()
        position: int = scroll.value()
        self.reset_model()
        for image in sorted(self.canvas.project_image_names()):
            image_item = QtGui.QStandardItem(image)
            image_item.setEditable(False)
            class_item = QtGui.QStandardItem('')
            class_item.setEditable(False)
            self.model.appendRow([image_item, class_item])
            file_name = os.path.join(self.canvas.directory, image)
            if not os.path.exists(file_name):
                font = image_item.font()
                font.setStrikeOut(True)
                image_item.setFont(font)
                image_item.setForeground(QtGui.QBrush(QtCore.Qt.GlobalColor.red))
            if image == self.canvas.current_image_name:
                font = image_item.font()
                font.setBold(True)
                image_item.setFont(font)
                self.treeView.setExpanded(image_item.index(), True)
                self.current_model_index = image_item.index()

            for class_name in self.canvas.classes:
                class_item = QtGui.QStandardItem(class_name)
                class_item.setEditable(False)
                class_item.setSelectable(False)
                class_count = QtGui.QStandardItem('0')
                if class_name in self.canvas.points[image]:
                    class_count = QtGui.QStandardItem(str(len(self.canvas.points[image][class_name])))
                class_count.setEditable(False)
                class_count.setSelectable(False)
                image_item.appendRow([class_item, class_count])
            if image in expanded:
                self.treeView.setExpanded(image_item.index(), True)
            self.show_image_total(image_item.index())
        if previous and previous == self.canvas.current_image_name:
            # Same photo, different scope: stay where the analyst was looking.
            scroll.setValue(position)
        else:
            self.treeView.scrollTo(self.current_model_index)

    def export(self, *, all_photos: bool = False) -> None:
        """Export selected photos or explicitly use the full project.

        Args:
            all_photos: Include every project photo in a bulk export.
        """
        selected_only: bool = self.canvas.photo_selection is not None and not all_photos
        suffix: str = "-selected" if selected_only else ""
        directory: str = self.canvas.directory
        file_name: str
        if self.radioButtonCounts.isChecked():
            file_name, _ = QtWidgets.QFileDialog.getSaveFileName(
                self,
                self.tr("Export Count Summary"),
                os.path.join(directory, f"counts{suffix}.csv"),
                self.tr("Text CSV (*.csv)"),
            )
            if file_name:
                self.canvas.export_counts(file_name, all_photos=all_photos)
        elif self.radioButtonPoints.isChecked():
            file_name, _ = QtWidgets.QFileDialog.getSaveFileName(
                self,
                self.tr("Export Points"),
                os.path.join(directory, f"points{suffix}.csv"),
                self.tr("Text CSV (*.csv)"),
            )
            if file_name:
                self.canvas.export_points(file_name, all_photos=all_photos)
        elif self.radioButtonOverlay.isChecked():
            canvas: Canvas = (
                self.active_image_canvas() if self.active_image_canvas else self.canvas
            )
            if not canvas.current_image_name:
                return
            file_name, _ = QtWidgets.QFileDialog.getSaveFileName(
                self,
                self.tr("Export Image With Points"),
                os.path.join(directory, "overlay.png"),
                self.tr("PNG (*.png);;JPG (*.jpg)"),
            )
            if file_name:
                canvas.export_overlay(file_name)
        else:
            points: dict[str, dict[str, list[QtCore.QPointF]]] = {
                name: self.canvas.points[name]
                for name in self.canvas.project_image_names(all_photos=all_photos)
            }
            self.chip_dialog = ChipDialog(
                self.canvas.classes, points, directory, self.canvas.survey_id
            )
            self.chip_dialog.show()

    def image_loaded(self, directory, file_name):
        # self.tableWidgetClasses.selectionModel().clear()
        self.display_count_tree()

    def import_metadata(self):
        if self.canvas.dirty_data_check():
            file_name = QtWidgets.QFileDialog.getOpenFileName(
                self,
                self.tr("Load Project"),
                self.canvas.directory,
                "Project Files (*.pnt)",
            )
            if file_name[0] != '':
                self.canvas.import_metadata(file_name[0])

    def load(self):
        if self.canvas.image_change_allowed and not self.canvas.image_change_allowed():
            return
        if self.canvas.dirty_data_check():
            file_name = QtWidgets.QFileDialog.getOpenFileName(
                self,
                self.tr("Load Project"),
                self.canvas.directory,
                "Project Files (*.pnt)",
            )
            if file_name[0] != '':
                self.canvas.load_points(file_name[0])

    def next(self):
        max_index = self.model.rowCount()
        next_index = self.current_model_index.row() + 1
        if next_index < max_index:
            item = self.model.item(next_index)
            self.select_model_item(item.index())

    def points_loaded(self):
        self.display_classes()
        self.update_ui_settings()

    def previous(self):
        next_index = self.current_model_index.row() - 1
        if next_index >= 0:
            item = self.model.item(next_index)
            self.select_model_item(item.index())

    def reset(self):
        if self.canvas.image_change_allowed and not self.canvas.image_change_allowed():
            return
        msgBox = QtWidgets.QMessageBox()
        msgBox.setWindowTitle(self.tr('Warning'))
        msgBox.setText(self.tr("This clears all points, classes, and fields."))
        msgBox.setInformativeText(self.tr('Do you want to continue?'))
        msgBox.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Cancel | QtWidgets.QMessageBox.StandardButton.Ok)
        msgBox.setDefaultButton(QtWidgets.QMessageBox.StandardButton.Cancel)
        response = msgBox.exec()
        if response == QtWidgets.QMessageBox.StandardButton.Ok:
            self.canvas.reset()
            self.display_classes()
            self.display_count_tree()

    def reset_model(self) -> None:
        """Clear the Summary tree while keeping the user's column widths."""
        header: QtWidgets.QHeaderView = self.treeView.header()
        # Clearing the model resets header sections; remember a dragged width.
        image_width: int | None = (
            header.sectionSize(0) if self.model.columnCount() == 2 else None
        )
        self.current_model_index = QtCore.QModelIndex()
        self.model.clear()
        self.model.setColumnCount(2)
        self.model.setHeaderData(0, QtCore.Qt.Orientation.Horizontal, self.tr('Image'))
        self.model.setHeaderData(1, QtCore.Qt.Orientation.Horizontal, self.tr('Count'))
        self.treeView.setExpandsOnDoubleClick(False)
        # Both columns resize by dragging the header divider; Count fills the rest.
        header.setStretchLastSection(True)
        header.setMinimumSectionSize(40)
        for column in (0, 1):
            header.setSectionResizeMode(
                column, QtWidgets.QHeaderView.ResizeMode.Interactive
            )
        if image_width is None or image_width <= header.minimumSectionSize():
            image_width = max(140, self.treeView.viewport().width() - 70)
        header.resizeSection(0, image_width)
        self.treeView.setTextElideMode(QtCore.Qt.TextElideMode.ElideMiddle)

    def remove_class(self):
        indexes = self.tableWidgetClasses.selectedIndexes()
        if len(indexes) > 0:
            class_name = self.canvas.classes[indexes[0].row()]
            msgBox = QtWidgets.QMessageBox()
            msgBox.setWindowTitle(self.tr('Warning'))
            dots: int = sum(
                len(classes.get(class_name, []))
                for classes in self.canvas.points.values()
            )
            msgBox.setText(
                self.tr("Delete class {} and its {} points?").format(class_name, dots)
            )
            msgBox.setStandardButtons(QtWidgets.QMessageBox.StandardButton.Cancel | QtWidgets.QMessageBox.StandardButton.Ok)
            msgBox.setDefaultButton(QtWidgets.QMessageBox.StandardButton.Cancel)
            response = msgBox.exec()
            if response == QtWidgets.QMessageBox.StandardButton.Ok:
                self.canvas.remove_class(class_name)
                self.display_classes()
                self.display_count_tree()

    def select_model_item(self, model_index):
        item = self.model.itemFromIndex(model_index)
        if item.isSelectable():
            if item.column() != 0:
                index = self.model.index(item.row(), 0)
                item = self.model.itemFromIndex(index)
            if self.load_active_image is not None:
                self.load_active_image(item.text())
                return
            path = os.path.join(self.canvas.directory, item.text())
            self.canvas.load_image(path)

    def selection_changed(self, selected, deselected):
        if len(selected.indexes()) > 0:
            self.canvas.set_current_class(selected.indexes()[0].row())
        else:
            self.canvas.set_current_class(None)

    def set_active_point_color(self, color):
        icon = QtGui.QPixmap(20, 20)
        icon.fill(color)
        self.labelPointColor.setPixmap(icon)
        self.canvas.set_point_color(color)

    def set_active_class(self, row):
        if row < self.tableWidgetClasses.rowCount():
            self.tableWidgetClasses.selectRow(row)

    def set_brightness(self, value):
        self.canvas.generate_lookup_table(value, self.horizontalSliderContrast.value())
        self.canvas.redraw_image()

    def set_contrast(self, value):
        self.canvas.generate_lookup_table(self.horizontalSliderBrightness.value(), value)
        self.canvas.redraw_image()

    def set_grid_color(self, color):
        icon = QtGui.QPixmap(20, 20)
        icon.fill(color)
        self.labelGridColor.setPixmap(icon)
        self.canvas.set_grid_color(color)

    def set_sliders(self, large_image, redraw):
        self.horizontalSliderBrightness.setTracking(not large_image)
        self.horizontalSliderContrast.setTracking(not large_image)
        if not redraw:
            self.horizontalSliderBrightness.blockSignals(True)
            self.horizontalSliderContrast.blockSignals(True)
            self.horizontalSliderBrightness.setValue(0)
            self.horizontalSliderContrast.setValue(0)
            self.horizontalSliderBrightness.blockSignals(False)
            self.horizontalSliderContrast.blockSignals(False)

    def update_point_count(
        self, image_name: str, class_name: str, class_count: int
    ) -> None:
        """Refresh a sidebar count row if its photo is visible."""
        if not self.canvas.photo_in_scope(image_name):
            return
        items = self.model.findItems(image_name)
        if len(items) == 0:
            self.display_count_tree()
        else:
            items[0].child(self.canvas.classes.index(class_name), 1).setText(
                str(class_count)
            )
            self.show_image_total(items[0].index())

    def show_image_total(self, index: QtCore.QModelIndex) -> None:
        """Show an image row's summed count while it is collapsed.

        Expanded, the row's Count is blank and its class rows carry the counts.

        Args:
            index: Index of an image row in the Summary tree.
        """
        image_item: QtGui.QStandardItem | None = self.model.itemFromIndex(
            index.siblingAtColumn(0)
        )
        if image_item is None or image_item.parent() is not None:
            return  # Class rows have no total of their own.
        total: int = sum(
            int(image_item.child(row, 1).text() or 0)
            for row in range(image_item.rowCount())
        )
        count_item: QtGui.QStandardItem | None = self.model.item(image_item.row(), 1)
        if count_item is not None:
            expanded: bool = self.treeView.isExpanded(image_item.index())
            count_item.setText("" if expanded else str(total))

    def update_ui_settings(self):
        ui = self.canvas.ui
        color = QtGui.QColor(ui['point']['color'][0], ui['point']['color'][1], ui['point']['color'][2])
        self.set_active_point_color(color)
        self.spinBoxPointRadius.setValue(ui['point']['radius'])
        color = QtGui.QColor(ui['grid']['color'][0], ui['grid']['color'][1], ui['grid']['color'][2])
        self.set_grid_color(color)
        self.spinBoxGrid.setValue(ui['grid']['size'])
