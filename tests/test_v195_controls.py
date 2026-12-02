"""v1.9.5 controls: app-wide shortcuts, pane groups, layout memory, and mouse."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest
from PIL import Image
from PyQt6 import QtCore, QtGui, QtWidgets

from ddg import Canvas, CentralWidget, __version__
from ddg.central_graphics_view import InteractionMode
from ddg.image_workspace import ImageWorkspace
from ddg.main_window import MainWindow
from ddg.workspace_controls import WorkspaceControls
from test_workspace_controls import window  # noqa: F401

LEFT: QtCore.Qt.DockWidgetArea = QtCore.Qt.DockWidgetArea.LeftDockWidgetArea
RIGHT: QtCore.Qt.DockWidgetArea = QtCore.Qt.DockWidgetArea.RightDockWidgetArea


def open_window(qtbot: Any) -> MainWindow:
    """Open a bare main window whose close skips the unsaved-data prompt.

    Args:
        qtbot: Qt interaction fixture.

    Returns:
        Visible main window.
    """
    result: MainWindow = MainWindow()
    qtbot.addWidget(
        result,
        before_close_func=lambda item: setattr(
            item.centralWidget().canvas, "dirty", False
        ),
    )
    result.resize(1500, 900)
    result.show()
    qtbot.wait(20)
    return result


def test_app_shortcuts_use_application_context(window: MainWindow) -> None:
    """Save, undo, redo, quit, and photo steps work from any DDG window.

    Args:
        window: Initialized main window.
    """
    application: QtCore.Qt.ShortcutContext = (
        QtCore.Qt.ShortcutContext.ApplicationShortcut
    )
    expected: dict[str, list[str]] = {
        "save_action": ["Ctrl+S"],
        "save_as_action": ["Ctrl+Shift+S"],
        "undo_action": ["Ctrl+Z"],
        "redo_action": ["Ctrl+Y", "Ctrl+Shift+Z"],
        "previous_photo_action": ["Up", "W"],
        "next_photo_action": ["Down", "S"],
    }
    for name, keys in expected.items():
        action: QtGui.QAction = getattr(window, name)
        assert action.shortcutContext() == application, name
        # Platform standard keys may add alternatives after the listed ones.
        assert [key.toString() for key in action.shortcuts()][: len(keys)] == keys
    tools: dict[InteractionMode, str] = {
        InteractionMode.COUNT: "Ctrl+Shift+C",
        InteractionMode.POINT: "Ctrl+Shift+M",
        InteractionMode.TEXT_LABEL: "Ctrl+Shift+T",
        InteractionMode.LINE: "Ctrl+Shift+L",
        InteractionMode.POLYGON: "Ctrl+Shift+P",
        InteractionMode.SELECT: "Ctrl+Shift+E",
    }
    for mode, key in tools.items():
        action = window.workspace_controls.actions[mode]
        assert action.shortcut().toString() == key
        if key:
            assert action.shortcutContext() == application


def test_undo_from_photo_selection_and_floating_view(
    window: MainWindow, qtbot: Any
) -> None:
    """Ctrl+Z undoes while focus is in the Image Selection pane or a floating view.

    Args:
        window: Initialized main window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    window.activateWindow()
    widget.canvas.add_point(QtCore.QPointF(300, 300))
    widget.canvas.add_point(QtCore.QPointF(400, 300))
    dots: list[QtCore.QPointF] = widget.canvas.points["a.png"]["Bird"]
    window.panes.show_pane(window.panes.photo_selection)
    photo_list: QtWidgets.QWidget = window.photo_selection_editor.photo_list
    photo_list.setFocus()
    qtbot.keyClick(
        photo_list, QtCore.Qt.Key.Key_Z, QtCore.Qt.KeyboardModifier.ControlModifier
    )
    assert len(dots) == 1
    widget.image_workspace.toggle_float("reference")
    dock: QtWidgets.QDockWidget = widget.image_workspace.docks["reference"]
    assert dock.isFloating()
    view: QtWidgets.QWidget = widget.reference_graphics_view
    view.setFocus()
    qtbot.keyClick(
        view, QtCore.Qt.Key.Key_Z, QtCore.Qt.KeyboardModifier.ControlModifier
    )
    assert dots == []
    widget.image_workspace.toggle_float("reference")


def test_step_keys_stay_with_lists_and_text(window: MainWindow, qtbot: Any) -> None:
    """Down steps the active view, except while a list or text field has focus.

    Args:
        window: Initialized main window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    window.activateWindow()
    window.panes.show_pane(window.panes.photo_selection)
    photo_list: QtWidgets.QWidget = window.photo_selection_editor.photo_list
    photo_list.setFocus()
    qtbot.keyClick(photo_list, QtCore.Qt.Key.Key_Down)
    assert widget.canvas.current_image_name == "a.png"
    survey: QtWidgets.QLineEdit = widget.lineEditSurveyId
    survey.setFocus()
    qtbot.keyClicks(survey, "SW")
    assert survey.text() == "SW"
    assert widget.canvas.current_image_name == "a.png"
    widget._set_last_active_view("current")
    view: QtWidgets.QWidget = widget.graphicsView
    view.setFocus()
    qtbot.keyClick(view, QtCore.Qt.Key.Key_Down)
    assert widget.canvas.current_image_name == "b.png"


def test_pane_groups_follow_docking_and_skip_floating(window: MainWindow) -> None:
    """Group toggles act on the panes docked on that side at the moment of use.

    Args:
        window: Initialized main window.
    """
    panes: Any = window.panes
    left: QtGui.QAction = window.left_panes_action
    right: QtGui.QAction = window.right_panes_action
    # Summary moves right; Left Panes no longer touches it.
    window.addDockWidget(RIGHT, panes.summary)
    assert panes.group(LEFT) == [panes.classes, panes.project, panes.photo_selection]
    left.trigger()
    assert not left.isChecked()
    assert not panes.is_open(panes.classes) and not panes.is_open(panes.project)
    assert not panes.is_open(panes.photo_selection)
    assert panes.is_open(panes.summary)
    left.trigger()
    assert panes.is_open(panes.classes) and panes.is_open(panes.project)
    assert panes.is_open(panes.photo_selection)
    # A floating pane belongs to neither group.
    panes.project.setFloating(True)
    left.trigger()
    assert panes.is_open(panes.project)
    assert not panes.is_open(panes.classes)
    left.trigger()
    panes.project.setFloating(False)
    window.addDockWidget(LEFT, panes.project)
    # Hide remembers what it hid; Show restores only those panes.
    panes.classes.toggleViewAction().trigger()
    assert left.isChecked()
    left.trigger()
    assert panes.hidden[LEFT] == ["projectPane", "photoSelectionEditor"]
    left.trigger()
    assert panes.is_open(panes.project) and not panes.is_open(panes.classes)
    # Docking a pane into a side forgets that side's memory.
    right.trigger()
    assert panes.hidden[RIGHT]
    panes.classes.show()
    window.addDockWidget(RIGHT, panes.classes)
    assert panes.hidden[RIGHT] == []
    assert right.isChecked()


def test_layout_survives_restart_and_reset(qtbot: Any) -> None:
    """The pane layout is saved app-wide and Reset Layout restores the default.

    Args:
        qtbot: Qt interaction fixture.
    """
    first: MainWindow = open_window(qtbot)
    first.addDockWidget(RIGHT, first.panes.summary)
    first.left_panes_action.trigger()
    first.close()
    second: MainWindow = open_window(qtbot)
    panes: Any = second.panes
    assert second.dockWidgetArea(panes.summary) == RIGHT
    assert not panes.is_open(panes.classes)
    assert panes.hidden[LEFT] == ["classesPane", "projectPane", "photoSelectionEditor"]
    second.left_panes_action.trigger()
    assert panes.is_open(panes.classes) and panes.is_open(panes.project)
    panes.reset_layout()
    assert panes.group(LEFT) == [
        panes.classes,
        panes.summary,
        panes.project,
        panes.photo_selection,
    ]
    assert all(panes.is_open(dock) for dock in panes.group(LEFT))
    assert panes.hidden == {LEFT: [], RIGHT: []}


def test_context_menu_enablement_and_offset_undo(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One menu enables what fits the selection; Move by Offset is one undo step.

    Args:
        window: Initialized main window.
        monkeypatch: Dialog substitution fixture.
    """
    widget: Any = window.centralWidget()
    canvas: Any = widget.canvas
    controls: Any = window.workspace_controls
    editor: Any = controls.editors[widget.graphicsView]
    texts: list[str] = [
        action.text().split("\t")[0]
        for action in editor.menu.actions()
        if not action.isSeparator()
    ]
    assert texts[0] == "Change to Active Class"
    editor.update_menu()
    assert not any(
        action.isEnabled()
        for action in editor.menu.actions()
        if not action.isSeparator()
    )
    canvas.add_point(QtCore.QPointF(300, 300))
    canvas.add_point(QtCore.QPointF(320, 300))
    canvas.select_points(QtCore.QRectF(290, 290, 40, 20))
    editor.update_menu()
    for action in (
        editor.active_class_action,
        editor.change_class_action,
        editor.move_action,
        editor.delete_action,
        editor.clear_action,
    ):
        assert action.isEnabled(), action.text()
    for action in (editor.properties_action, editor.lock_action, editor.unlock_action):
        assert not action.isEnabled(), action.text()
    monkeypatch.setattr(
        "ddg.selection_editor.ask_offset", lambda _parent: QtCore.QPointF(5, 6)
    )
    editor.move_action.trigger()
    dots: list[QtCore.QPointF] = canvas.points["a.png"]["Bird"]
    assert dots == [QtCore.QPointF(305, 306), QtCore.QPointF(325, 306)]
    widget.undo_global_history()
    assert dots == [QtCore.QPointF(300, 300), QtCore.QPointF(320, 300)]


def test_wheel_zooms_toward_cursor(window: MainWindow, qtbot: Any) -> None:
    """The photo point under the cursor stays put while the wheel zooms.

    Args:
        window: Initialized main window.
        qtbot: Qt interaction fixture.
    """
    view: Any = window.centralWidget().graphicsView
    view.scale(3, 3)
    view.centerOn(600, 400)
    qtbot.wait(10)
    position: QtCore.QPoint = QtCore.QPoint(
        view.viewport().width() // 4, view.viewport().height() // 3
    )
    before: QtCore.QPointF = view.mapToScene(position)
    scale: float = view.transform().m11()
    for delta in (120, 120, -120):
        event: QtGui.QWheelEvent = QtGui.QWheelEvent(
            QtCore.QPointF(position),
            QtCore.QPointF(view.viewport().mapToGlobal(position)),
            QtCore.QPoint(),
            QtCore.QPoint(0, delta),
            QtCore.Qt.MouseButton.NoButton,
            QtCore.Qt.KeyboardModifier.NoModifier,
            QtCore.Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QtWidgets.QApplication.sendEvent(view.viewport(), event)
        assert QtCore.QLineF(before, view.mapToScene(position)).length() < 1.5
    assert view.transform().m11() > scale


def test_middle_drag_pans_without_adding_a_dot(window: MainWindow, qtbot: Any) -> None:
    """Middle-button drag pans in Count Points without placing a point.

    Args:
        window: Initialized main window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    view: Any = widget.graphicsView
    view.scale(3, 3)
    view.centerOn(600, 400)
    qtbot.wait(10)
    assert window.workspace_controls.mode is InteractionMode.COUNT
    horizontal: int = view.horizontalScrollBar().value()
    vertical: int = view.verticalScrollBar().value()
    start: QtCore.QPoint = view.viewport().rect().center()
    end: QtCore.QPoint = start + QtCore.QPoint(-60, -40)
    middle: QtCore.Qt.MouseButton = QtCore.Qt.MouseButton.MiddleButton
    qtbot.mousePress(view.viewport(), middle, pos=start)
    qtbot.mouseMove(view.viewport(), pos=end)
    move: QtGui.QMouseEvent = QtGui.QMouseEvent(
        QtCore.QEvent.Type.MouseMove,
        QtCore.QPointF(end),
        QtCore.QPointF(view.viewport().mapToGlobal(end)),
        QtCore.Qt.MouseButton.NoButton,
        middle,
        QtCore.Qt.KeyboardModifier.NoModifier,
    )
    QtWidgets.QApplication.sendEvent(view.viewport(), move)
    qtbot.mouseRelease(view.viewport(), middle, pos=end)
    assert view.horizontalScrollBar().value() == horizontal + 60
    assert view.verticalScrollBar().value() == vertical + 40
    assert widget.canvas.points["a.png"] == {} or not any(
        widget.canvas.points["a.png"].values()
    )


def test_notices_replace_message_boxes(
    window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Former pop-ups become status notices, and deleting needs no confirmation.

    Args:
        window: Initialized main window.
        monkeypatch: Message box guard.
    """

    def refuse(*_args: Any, **_kwargs: Any) -> None:
        """Fail if any message box opens."""
        raise AssertionError("message box opened")

    for name in ("information", "warning", "question", "critical"):
        monkeypatch.setattr(QtWidgets.QMessageBox, name, refuse)
    monkeypatch.setattr(QtWidgets.QMessageBox, "exec", refuse)
    widget: Any = window.centralWidget()
    canvas: Any = widget.canvas
    canvas.add_line_annotation([QtCore.QPointF(300, 300), QtCore.QPointF(700, 500)])
    canvas.select_external_annotation(0)
    widget.set_selected_annotation_locked_for_canvas(canvas, True)
    widget.delete_selected_annotation_for_canvas(canvas)
    assert len(canvas.external_annotations) == 1
    assert window.statusBar().currentMessage().startswith("Locked")
    widget.set_selected_annotation_locked_for_canvas(canvas, False)
    widget.delete_selected_annotation_for_canvas(canvas)
    assert canvas.external_annotations == []
    canvas.select_external_annotation(-1)
    widget.delete_selected_annotation_for_canvas(canvas)
    canvas.reset()
    widget.start_cutline()
    assert window.statusBar().currentMessage() == "No image in the active view"


def test_folder_with_url_characters_loads_photos(
    qtbot: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Open Directory loads images from a directory whose name contains # and %.

    Args:
        qtbot: Qt interaction fixture.
        tmp_path: Parent of the oddly named folder.
        monkeypatch: Folder dialog substitution fixture.
    """
    folder: Path = tmp_path / "survey #2 50%"
    folder.mkdir()
    Image.new("RGB", (200, 100)).save(folder / "IMG_0001.JPG")
    result: MainWindow = open_window(qtbot)
    widget: Any = result.centralWidget()
    monkeypatch.setattr(
        QtWidgets.QFileDialog,
        "getExistingDirectory",
        lambda *_args, **_kwargs: str(folder),
    )
    widget.select_folder()
    qtbot.waitUntil(lambda: widget.canvas.current_image_name == "IMG_0001.JPG")
    assert Path(widget.canvas.directory) == folder


def test_grid_and_fit_cover_only_the_photo(window: MainWindow) -> None:
    """A label past the photo's edge stretches neither the grid nor Fit.

    Args:
        window: Initialized main window.
    """
    widget: Any = window.centralWidget()
    canvas: Any = widget.canvas
    canvas.add_text_label_annotation(
        QtCore.QPointF(1150, 780), "A long caption near the corner"
    )
    assert canvas.itemsBoundingRect().width() > 1201
    assert canvas.image_rect() == QtCore.QRectF(0, 0, 1200, 800)
    canvas.show_grid = True
    canvas.display_grid()
    lines: list[QtCore.QLineF] = [
        item.line()
        for item in canvas.items()
        if isinstance(item, QtWidgets.QGraphicsLineItem)
    ]
    assert lines
    assert max(max(line.x1(), line.x2()) for line in lines) <= 1200
    assert max(max(line.y1(), line.y2()) for line in lines) <= 800
    assert widget.graphicsView.content_rect() == QtCore.QRectF(0, 0, 1200, 800)


def test_summary_columns_resize(window: MainWindow) -> None:
    """Image and Count widths are user-resizable and survive count refreshes.

    Args:
        window: Initialized main window.
    """
    widget: Any = window.centralWidget()
    header: QtWidgets.QHeaderView = widget.point_widget.treeView.header()
    interactive: QtWidgets.QHeaderView.ResizeMode = (
        QtWidgets.QHeaderView.ResizeMode.Interactive
    )
    assert header.sectionResizeMode(0) == interactive
    assert header.sectionResizeMode(1) == interactive
    header.resizeSection(0, 150)
    widget.canvas.add_point(QtCore.QPointF(300, 300))
    widget.point_widget.display_count_tree()
    assert header.sectionSize(0) == 150


def test_summary_collapsed_image_shows_total(window: MainWindow) -> None:
    """A collapsed image row sums its classes; expanded, the classes count.

    Args:
        window: Initialized main window.
    """
    widget: Any = window.centralWidget()
    canvas: Canvas = widget.canvas
    canvas.add_class("Gull")
    point_widget: Any = widget.point_widget
    point_widget.display_count_tree()
    canvas.set_current_class(0)
    canvas.add_point(QtCore.QPointF(300, 300))
    canvas.add_point(QtCore.QPointF(400, 300))
    canvas.set_current_class(canvas.classes.index("Gull"))
    canvas.add_point(QtCore.QPointF(500, 300))
    tree: QtWidgets.QTreeView = point_widget.treeView
    model: QtGui.QStandardItemModel = point_widget.model
    image: QtGui.QStandardItem = model.findItems("a.png")[0]
    count: QtGui.QStandardItem = model.item(image.row(), 1)
    # The current image starts expanded: class rows carry the counts.
    assert tree.isExpanded(image.index())
    assert count.text() == ""
    assert [image.child(row, 1).text() for row in range(image.rowCount())] == [
        "2",
        "1",
    ]
    tree.collapse(image.index())
    assert count.text() == "3"
    # A new point updates the collapsed total in place.
    canvas.add_point(QtCore.QPointF(600, 300))
    assert count.text() == "4"
    tree.expand(image.index())
    assert count.text() == ""
    other: QtGui.QStandardItem = model.findItems("b.png")[0]
    assert model.item(other.row(), 1).text() == "0"


def test_menu_order(window: MainWindow) -> None:
    """The menu bar reads File, Edit, View, Tools, Help.

    Args:
        window: Initialized main window.
    """
    assert [action.text() for action in window.menuBar().actions()] == [
        "File",
        "Edit",
        "View",
        "Tools",
        "Help",
    ]


def menu_outline(menu: QtWidgets.QMenu) -> list[str]:
    """Describe a menu as item texts, "|" for dividers, and "▸" for submenus.

    Args:
        menu: Menu to describe.

    Returns:
        One entry per visible item.
    """
    items: list[str] = []
    for action in menu.actions():
        if not action.isVisible():
            continue
        if action.isSeparator():
            items.append("|")
        else:
            text: str = action.text().split("\t")[0]
            items.append(text + " ▸" if action.menu() is not None else text)
    return items


def test_menu_groups(window: MainWindow, qtbot: Any) -> None:
    """File, Edit, View, and Tools group related commands with dividers.

    Args:
        window: Initialized main window.
        qtbot: Qt interaction fixture.
    """
    menus: dict[str, QtWidgets.QMenu] = {
        action.text(): action.menu() for action in window.menuBar().actions()
    }
    assert menu_outline(menus["File"]) == [
        "Open Directory…",
        "Load Project…",
        "|",
        "Save",
        "Save As…",
        "|",
        "Import Classes and Fields…",
        "Export ▸",
        "|",
        "Recover ▸",
        "Reset…",
        "|",
        "Quit",
    ]
    assert menu_outline(menus["Edit"]) == [
        "Undo",
        "Redo",
        "|",
        "Change to Active Class",
        "Change Class ▸",
        "Move by Offset…",
        "|",
        "Delete",
        "Clear Selection",
        "|",
        "Properties…",
        "Lock",
        "Unlock",
    ]
    view: QtWidgets.QMenu = menus["View"]
    assert menu_outline(view) == [
        "Views ▸",
        "Panes ▸",
        "|",
        "Points",
        "Grid",
        "Grid Settings…",
        "Navigator",
        "Annotations",
        "|",
        "Annotation Types ▸",
        "Count Region ▸",
        "|",
        "Symbology…",
    ]
    submenus: dict[str, QtWidgets.QMenu] = {
        action.text(): action.menu() for action in view.actions() if action.menu()
    }
    assert menu_outline(submenus["Annotation Types"]) == [
        "Landmarks",
        "Text Labels",
        "Lines",
        "Polygons",
    ]
    assert menu_outline(submenus["Count Region"]) == [
        "Dim Outside",
        "Highlight Points Outside",
        "Notify When Adding Point Outside",
    ]
    # Tools mirrors the toolbar: Annotate | Edit | Count, then count regions.
    assert menu_outline(menus["Tools"]) == [
        "Landmark",
        "Text Label",
        "Line",
        "Polygon",
        "|",
        "Select",
        "Edit Shape ▸",
        "Snap",
        "Trace",
        "|",
        "Count Points",
        "|",
        "Count Region ▸",
    ]
    text_label: QtGui.QAction = window.workspace_controls.actions[
        InteractionMode.TEXT_LABEL
    ]
    assert text_label.shortcut().toString() == "Ctrl+Shift+T"
    assert menu_outline(menus["Help"])[1] == "Language ▸"

    # View's Grid toggles like the toolbar button and stays in step with it.
    grid: QtGui.QAction = window.workspace_controls.display_actions["Grid"]
    twin: QtGui.QAction = window.grid_toggle_action
    start: bool = grid.isChecked()
    twin.trigger()
    assert grid.isChecked() is not start
    grid.trigger()
    assert twin.isChecked() is start


def test_project_buttons_line_up_with_working_directory(
    window: MainWindow, qtbot: Any
) -> None:
    """Reset and Export sit on the Working Directory row.

    Args:
        window: Initialized main window.
        qtbot: Qt interaction fixture.
    """
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    window.panes.reset_layout()

    def bottom(target: QtWidgets.QWidget) -> int:
        """Return a widget's bottom edge in window coordinates."""
        return target.mapTo(window, QtCore.QPoint(0, target.height())).y()

    for size in ((1600, 950), (1300, 800)):
        window.resize(*size)
        qtbot.wait(50)
        row: int = bottom(widget.pushButtonFolder)
        assert abs(bottom(widget.point_widget.pushButtonReset) - row) <= 1
        assert abs(bottom(widget.point_widget.pushButtonExport) - row) <= 1
        # The Project pane keeps its buttons' height; Summary takes the rest.
        project: QtWidgets.QDockWidget = window.panes.project
        assert project.height() <= project.sizeHint().height() + 2


def front_tab(window: QtWidgets.QMainWindow, title: str) -> str:
    """Return the front tab's title in the dock tab bar that holds ``title``.

    Qt keeps a tabbed-behind dock "visible" off-screen, so the tab bar is the
    reliable record of which pane is in front.

    Args:
        window: Main window that owns the dock tab bars.
        title: Title of any pane in the tab group.

    Returns:
        The current tab's title, or "" when no tab bar holds ``title``.
    """
    for bar in window.findChildren(QtWidgets.QTabBar):
        titles: list[str] = [bar.tabText(index) for index in range(bar.count())]
        if title in titles:
            return bar.tabText(bar.currentIndex())
    return ""


def test_image_selection_open_by_default_and_count(
    window: MainWindow, qtbot: Any
) -> None:
    """Image Selection is open behind Summary; the status count brings it forward.

    Args:
        window: Initialized main window with images loaded.
        qtbot: Qt interaction fixture.
    """
    canvas: Canvas = cast(CentralWidget, window.centralWidget()).canvas
    editor: QtWidgets.QDockWidget = window.photo_selection_editor
    # Open as a tab behind Summary: not hidden, but not the front tab.
    assert not editor.isHidden()
    assert window.tabifiedDockWidgets(window.panes.summary) == [editor]
    assert front_tab(window, "Image Selection") == "Summary"
    # No toolbar button: View ▸ Panes and the status count open the pane.
    assert not hasattr(window, "image_selection_action")
    layout_texts: list[str] = [
        button.text()
        for button in cast(CentralWidget, window.centralWidget())
        .workspace_layout.groups[0]
        .buttons
    ]
    assert "Image Selection" not in layout_texts
    assert canvas.photo_selection is None
    label: QtWidgets.QToolButton = window.photo_selection_label
    total: int = len(canvas.points)
    assert label.isVisible()
    assert label.text() == f"{total} of {total} images selected"
    # The count sits at the right end of the Working Directory row.
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    row: QtWidgets.QHBoxLayout = widget.horizontalLayout
    assert row.indexOf(label) == row.count() - 1
    assert not window.statusBar().isAncestorOf(label)
    path: QtWidgets.QLabel = widget.labelWorkingDirectory
    assert label.x() > path.x() + path.width()
    assert abs(label.geometry().center().y() - path.geometry().center().y()) <= 2
    assert label.geometry().right() >= row.geometry().right() - 2
    # Opening the directory filled the already-open list through load signals.
    tree: QtWidgets.QTreeWidget = window.photo_selection_editor.photo_list
    assert tree.topLevelItemCount() == total
    # The list fills the pane; the preview starts collapsed.
    assert not window.photo_selection_editor.preview_open()
    label.click()
    qtbot.waitUntil(lambda: front_tab(window, "Summary") == "Image Selection")
    editor.close()
    label.click()
    qtbot.waitUntil(editor.isVisible)


def test_pane_title_bars_drag_without_float_buttons(
    window: MainWindow, qtbot: Any
) -> None:
    """Panes and views show a caption and Close; double-click floats or docks.

    Args:
        window: Initialized application window.
        qtbot: Qt interaction fixture.
    """
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    docks: list[QtWidgets.QDockWidget] = list(window.panes.docks) + list(
        cast(ImageWorkspace, widget.image_workspace).docks.values()
    )
    for dock in docks:
        title: QtWidgets.QWidget | None = dock.titleBarWidget()
        assert title is not None
        buttons: list[QtWidgets.QToolButton] = title.findChildren(QtWidgets.QToolButton)
        assert [button.toolTip().split()[0] for button in buttons] == ["Close"]
        assert dock.features() & dock.DockWidgetFeature.DockWidgetFloatable
    fields: QtWidgets.QDockWidget = window.panes.fields
    assert fields.isVisible() and not fields.isFloating()
    title = fields.titleBarWidget()
    assert title is not None
    qtbot.mouseDClick(title, QtCore.Qt.MouseButton.LeftButton, pos=QtCore.QPoint(40, 6))
    qtbot.waitUntil(fields.isFloating)
    qtbot.mouseDClick(
        fields.titleBarWidget(),
        QtCore.Qt.MouseButton.LeftButton,
        pos=QtCore.QPoint(40, 6),
    )
    qtbot.waitUntil(lambda: not fields.isFloating())


def test_window_title_names_project_and_unsaved_state(
    window: MainWindow, tmp_path: Path
) -> None:
    """The title reads "survey.pnt — DotDotGoose 1.9.5" with * while unsaved.

    Args:
        window: Initialized application window with a working directory.
        tmp_path: Project image directory.
    """
    canvas: Canvas = cast(CentralWidget, window.centralWidget()).canvas
    controls: WorkspaceControls = window.workspace_controls
    canvas.dirty = False
    controls.refresh()
    assert window.windowTitle() == f"Untitled[*] — DotDotGoose {__version__}"
    canvas.previous_file_name = str(tmp_path / "survey.pnt")
    canvas.dirty = True
    controls.refresh()
    assert window.windowTitle() == f"survey.pnt[*] — DotDotGoose {__version__}"
    assert window.isWindowModified()
    canvas.dirty = False
    controls.refresh()
    assert not window.isWindowModified()


def test_every_view_reports_notices(window: MainWindow) -> None:
    """Notices from any view's scene reach the status bar.

    Args:
        window: Initialized application window.
    """
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    for number, (_pane, scene) in enumerate(widget.image_panes.values(), 1):
        scene.status_message.emit(f"Notice from view {number}")
        assert window.statusBar().currentMessage() == f"Notice from view {number}"
