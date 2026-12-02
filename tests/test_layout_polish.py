"""Restored sidebar/folder layout and consistent project menu buttons."""

from pathlib import Path
from typing import Any

import pytest
from PyQt6 import QtCore, QtWidgets

from ddg.central_graphics_view import InteractionMode
from ddg.main_window import MainWindow
from test_workspace_controls import window  # noqa: F401


@pytest.fixture(autouse=True)
def resource_paths() -> None:
    """Register the same icon search path used by the application launcher."""
    QtCore.QDir.addSearchPath("icons", str(Path(__file__).parents[1] / "icons"))


def test_starting_width_and_resizing(window: MainWindow, qtbot: Any) -> None:
    """Side panes start at a working width and can be resized.

    Args:
        window: Initialized main window.
        qtbot: Qt interaction fixture.
    """
    window.resize(1700, 900)
    qtbot.wait(20)
    classes: QtWidgets.QDockWidget = window.panes.classes
    assert 200 <= classes.width() <= 420
    window.resizeDocks([classes], [350], QtCore.Qt.Orientation.Horizontal)
    qtbot.wait(20)
    assert abs(classes.width() - 350) <= 8


def test_class_beside_count_and_compact_tool(window: MainWindow, qtbot: Any) -> None:
    """The class picker follows Count Points in expanded and compact layouts.

    Args:
        window: Initialized main window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    layout: Any = widget.workspace_layout
    picker: QtWidgets.QComboBox = window.workspace_controls.class_combo
    window.resize(1700, 900)
    qtbot.wait(20)
    group: Any = layout.tools_group
    assert (
        group.buttons[0].defaultAction()
        is window.workspace_controls.actions[InteractionMode.COUNT]
    )
    assert group.layout().itemAt(group.class_slot).widget() is picker
    assert picker.parentWidget() is group
    assert not window.statusBar().isAncestorOf(picker)
    assert picker.currentText() == "Bird"
    group.set_compact(True)
    assert group.layout().itemAt(group.layout().count() - 2).widget() is group.selector
    assert group.layout().itemAt(group.layout().count() - 1).widget() is picker
    assert picker.isVisible()
    group.set_compact(False)
    assert group.layout().itemAt(group.class_slot).widget() is picker


def test_class_picker_selects_class(window: MainWindow, qtbot: Any) -> None:
    """Choosing a class in the toolbar sets the counting class.

    Args:
        window: Initialized main window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    widget.canvas.add_class("Gull")
    widget.point_widget.display_classes()
    window.workspace_controls.refresh()
    picker: QtWidgets.QComboBox = window.workspace_controls.class_combo
    assert [picker.itemText(i) for i in range(picker.count())] == ["Bird", "Gull"]
    picker.activated.emit(1)
    assert widget.canvas.current_class_name == "Gull"
    window.workspace_controls.refresh()
    assert picker.currentText() == "Gull"


def test_restored_folder_and_matching_menus(window: MainWindow) -> None:
    """The 1.9.4 folder row sits below the views; Recover/Export match styling.

    Args:
        window: Initialized main window.
    """
    widget: Any = window.centralWidget()
    assert widget.pushButtonFolder.isVisible()
    assert widget.frameCenter.isAncestorOf(widget.pushButtonFolder)
    assert widget.frameCenter.isAncestorOf(widget.labelWorkingDirectory)
    assert not window.panes.project.isAncestorOf(widget.pushButtonFolder)
    assert widget.label_3.text() == "Working Directory:"
    assert widget.label_3.isVisible()
    assert widget.labelWorkingDirectory.text()
    assert widget.labelWorkingDirectory.full_path == widget.canvas.directory
    recover: QtWidgets.QPushButton = widget.workspace_feedback.recover_button
    export: QtWidgets.QPushButton = widget.point_widget.pushButtonExport
    assert type(recover) is type(export)
    assert recover.menu() is not None
    assert export.menu() is not None
    assert not recover.icon().isNull()
    assert recover.iconSize() == export.iconSize()
    for button in (
        widget.point_widget.pushButtonLoadPoints,
        widget.point_widget.pushButtonImport,
        widget.point_widget.pushButtonSave,
        widget.point_widget.pushButtonReset,
        recover,
        export,
    ):
        assert "text-align: left" in button.styleSheet()
        assert button.height() == widget.point_widget.pushButtonSave.height()
