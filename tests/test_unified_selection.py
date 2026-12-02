"""End-to-end unified selection, movement, deletion, and the Views menu."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from PyQt6 import QtCore, QtGui, QtWidgets

from ddg.central_graphics_view import InteractionMode
from ddg.main_window import MainWindow
from ddg.shape_editor import ShapeTool
from test_workspace_controls import window  # noqa: F401


def views_menu_actions(window: MainWindow) -> dict[str, QtGui.QAction]:
    """Return the Views menu's actions, including submenus, by their text.

    Args:
        window: Real application window.

    Returns:
        Actions keyed by "Arrange/Row" style paths for submenu entries.
    """
    menu: QtWidgets.QMenu = window.views_menu
    menu.aboutToShow.emit()
    found: dict[str, QtGui.QAction] = {}
    for action in menu.actions():
        submenu: QtWidgets.QMenu | None = action.menu()
        if submenu is None:
            found[action.text()] = action
            continue
        for item in submenu.actions():
            found[f"{submenu.title()}/{item.text()}"] = item
    return found


def test_views_menu_counts_arrange_and_reopen(window: MainWindow, qtbot: Any) -> None:
    """One Views menu sets the view count, arrangement, and reopens views.

    Args:
        window: Real application window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    workspace: Any = widget.image_workspace
    assert window.views_button.menu() is window.views_menu
    actions: dict[str, QtGui.QAction] = views_menu_actions(window)
    assert [name for name in actions if "/" not in name and name] == [
        "1 View",
        "2 Views",
        "3 Views",
        "4 Views",
    ]
    assert actions["2 Views"].isChecked()
    assert [name for name in actions if name.startswith("Arrange/")] == [
        "Arrange/Row",
        "Arrange/Column",
        "Arrange/Grid",
    ]
    actions["4 Views"].trigger()
    assert len(workspace.opened) == 4
    actions["Arrange/Grid"].trigger()
    assert workspace.orientation == "grid"
    assert views_menu_actions(window)["Arrange/Grid"].isChecked()
    actions["Arrange/Column"].trigger()
    assert widget.compare_layout() == "column"
    actions["1 View"].trigger()
    assert workspace.opened == {"current"}
    assert not widget.compare_enabled()
    reopen: dict[str, QtGui.QAction] = {
        name.split("/", 1)[1]: action
        for name, action in views_menu_actions(window).items()
        if name.startswith("Reopen/")
    }
    first: str = next(name for name in reopen if name.startswith("View 1"))
    assert not reopen[first].isEnabled()
    second: str = next(name for name in reopen if name.startswith("View 2"))
    assert second == "View 2 · b.png"
    assert reopen[second].isEnabled()
    reopen[second].trigger()
    assert widget.compare_enabled()
    assert widget.reference_canvas.current_image_name == "b.png"
    assert workspace.docks["reference"].windowTitle() == "View 2"
    widget.set_compare_layout("1x2")
    qtbot.wait(10)


def test_layout_group_keeps_views_visible_when_compact(
    window: MainWindow, qtbot: Any
) -> None:
    """Keep the Views button usable when the Layout group collapses.

    Args:
        window: Visible application window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    group: Any = widget.workspace_layout.groups[0]
    button: QtWidgets.QToolButton = window.views_button

    # Force the Layout group itself to compact regardless of the platform font.
    window.left_panes_action.setIconText("Left Panes " * 18)
    window.right_panes_action.setIconText("Right Panes " * 18)
    window.resize(900, 850)
    qtbot.waitUntil(lambda: group.compact)
    assert group.selector.isVisible()
    assert button.isVisible()
    bounds: QtCore.QRect = QtCore.QRect(
        button.mapTo(window, QtCore.QPoint()), button.size()
    )
    assert window.rect().contains(bounds)
    assert group.selector.menu().actions() == [
        window.left_panes_action,
        window.right_panes_action,
    ]
    menu: QtWidgets.QMenu = button.menu()
    menu.aboutToShow.connect(lambda: QtCore.QTimer.singleShot(0, menu.close))
    with qtbot.waitSignal(menu.aboutToShow, timeout=1000):
        qtbot.mouseClick(button, QtCore.Qt.MouseButton.LeftButton)


def test_batch_change_class_in_reference(window: MainWindow, qtbot: Any) -> None:
    """Reclassify a mixed selection in Reference and undo it as one edit.

    Args:
        window: Visible main window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    controls: Any = window.workspace_controls
    canvas: Any = widget.reference_canvas
    widget.canvas.classes.extend(["Other", "Target"])
    widget.canvas.colors.update(
        Other=QtGui.QColor("blue"), Target=QtGui.QColor("green")
    )
    widget.point_widget.display_count_tree()
    canvas.add_point(QtCore.QPointF(300, 300))
    canvas.add_point(QtCore.QPointF(300, 300))
    canvas.set_current_class(1)
    canvas.add_point(QtCore.QPointF(600, 300))
    canvas.set_current_class(0)
    canvas.add_landmark_annotation(QtCore.QPointF(450, 450))
    points: dict[str, list[QtCore.QPointF]] = canvas.points[canvas.current_image_name]
    untouched: QtCore.QPointF = points["Bird"][0]
    first: QtCore.QPointF = points["Bird"][1]
    second: QtCore.QPointF = points["Other"][0]
    view: Any = widget.reference_graphics_view
    view.view_activated.emit()
    controls.select_tool(InteractionMode.SELECT)
    canvas.selection = [("Bird", first), ("Other", second)]
    canvas.select_external_annotation(0)
    editor: Any = controls.editors[view]
    editor.refresh_selection()
    assert editor.change_class_action in editor.menu.actions()
    assert editor.change_class_action.isEnabled()
    counts: list[tuple[str, str, int]] = []
    canvas.update_point_count.connect(
        lambda image, name, count: counts.append((image, name, count))
    )
    history_size: int = len(widget._global_undo_order)

    # Change Class is a submenu of existing classes; no dialog opens.
    editor.class_menu.aboutToShow.emit()
    targets: dict[str, QtGui.QAction] = {
        action.text(): action for action in editor.class_menu.actions()
    }
    assert list(targets) == ["Bird", "Other", "Target"]
    targets["Target"].trigger()
    assert len(widget._global_undo_order) == history_size + 1
    assert len(points["Bird"]) == 1 and points["Bird"][0] is untouched
    assert points["Target"] == [first, second]
    assert canvas.selection == [("Target", first), ("Target", second)]
    assert canvas.selected_annotation_indices == {0}
    assert widget.canvas.current_class_name == "Bird"
    assert widget.canvas.dirty
    assert set(counts) == {
        ("b.png", "Bird", 1),
        ("b.png", "Other", 0),
        ("b.png", "Target", 2),
    }
    widget.undo_global_history()
    assert points["Bird"][1] is first and points["Other"][0] is second
    assert not points["Target"]
    widget.redo_global_history()
    assert points["Target"] == [first, second]


def test_mixed_drag_delete_and_history(window: MainWindow, qtbot: Any) -> None:
    """Dots and annotations move/delete together, one history event per operation.

    Args:
        window: Real application window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    for pane, canvas in widget.workspace_feedback.panes:
        if not pane.isVisible():
            continue
        canvas.add_point(QtCore.QPointF(400, 300))
        canvas.add_line_annotation([QtCore.QPointF(600, 300), QtCore.QPointF(800, 500)])
    window.workspace_controls.select_tool(InteractionMode.SELECT)
    for pane, canvas in widget.workspace_feedback.panes:
        if not pane.isVisible():
            continue
        view: Any = pane.graphics_view
        editor: Any = window.workspace_controls.editors[view]
        view.rotate_view(True)
        view.fit_image()
        qtbot.wait(10)
        dot: QtCore.QPointF = canvas.points[canvas.current_image_name]["Bird"][0]
        start: QtCore.QPoint = view.mapFromScene(dot)
        qtbot.mouseClick(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=start)
        assert len(canvas.selection) == 1
        line: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(700, 400))
        qtbot.mouseClick(
            view.viewport(),
            QtCore.Qt.MouseButton.LeftButton,
            modifier=QtCore.Qt.KeyboardModifier.ShiftModifier,
            pos=line,
        )
        assert canvas.selected_annotation_indices == {0}
        assert not canvas.external_annotation_handle_items
        original: list[tuple[float, float]] = list(
            canvas.external_annotations[0].points
        )
        end: QtCore.QPoint = start + QtCore.QPoint(30, 24)
        delta: QtCore.QPointF = view.mapToScene(end) - view.mapToScene(start)
        history: int = len(widget._global_undo_order)
        qtbot.mousePress(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=start)
        qtbot.mouseMove(view.viewport(), end)
        qtbot.mouseRelease(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=end)
        assert QtCore.QLineF(dot, QtCore.QPointF(400, 300) + delta).length() < 0.01
        assert canvas.external_annotations[0].points == [
            (x + delta.x(), y + delta.y()) for x, y in original
        ]
        assert len(widget._global_undo_order) == history + 1
        assert len(canvas.selection) == 1
        assert canvas.selected_annotation_indices == {0}
        widget.undo_global_history()
        assert dot == QtCore.QPointF(400, 300)
        assert canvas.external_annotations[0].points == original
        widget.redo_global_history()
        assert QtCore.QLineF(dot, QtCore.QPointF(400, 300) + delta).length() < 0.01
        editor.select_box(view.viewport().rect())
        history = len(widget._global_undo_order)
        qtbot.keyClick(view, QtCore.Qt.Key.Key_Delete)
        assert canvas.points[canvas.current_image_name]["Bird"] == []
        assert canvas.external_annotations == []
        assert len(widget._global_undo_order) == history + 1
        widget.undo_global_history()
        assert len(canvas.points[canvas.current_image_name]["Bird"]) == 1
        assert len(canvas.external_annotations) == 1
        widget.redo_global_history()
        assert not canvas.external_annotations
        assert not canvas.points[canvas.current_image_name]["Bird"]


def test_first_drag_selects_then_shift_box_and_escape(
    window: MainWindow, qtbot: Any
) -> None:
    """First-click selection does not accidentally move, and Shift gestures add/toggle.

    Args:
        window: Real application window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    canvas: Any = widget.canvas
    view: Any = widget.graphicsView
    canvas.add_point(QtCore.QPointF(400, 300))
    canvas.add_point(QtCore.QPointF(600, 400))
    window.workspace_controls.select_tool(InteractionMode.SELECT)
    start: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(400, 300))
    qtbot.mousePress(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=start)
    qtbot.mouseMove(view.viewport(), start + QtCore.QPoint(30, 20))
    qtbot.mouseRelease(
        view.viewport(),
        QtCore.Qt.MouseButton.LeftButton,
        pos=start + QtCore.QPoint(30, 20),
    )
    assert canvas.points["a.png"]["Bird"][0] == QtCore.QPointF(400, 300)
    assert len(canvas.selection) == 1
    second: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(600, 400))
    qtbot.mouseClick(
        view.viewport(),
        QtCore.Qt.MouseButton.LeftButton,
        modifier=QtCore.Qt.KeyboardModifier.ShiftModifier,
        pos=second,
    )
    assert len(canvas.selection) == 2
    qtbot.mouseClick(
        view.viewport(),
        QtCore.Qt.MouseButton.LeftButton,
        modifier=QtCore.Qt.KeyboardModifier.ShiftModifier,
        pos=start,
    )
    assert len(canvas.selection) == 1
    qtbot.keyClick(view, QtCore.Qt.Key.Key_Escape)
    assert not canvas.selection
    first_corner: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(350, 250))
    last_corner: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(650, 450))
    qtbot.mousePress(
        view.viewport(),
        QtCore.Qt.MouseButton.LeftButton,
        modifier=QtCore.Qt.KeyboardModifier.ShiftModifier,
        pos=first_corner,
    )
    qtbot.mouseMove(view.viewport(), last_corner)
    qtbot.mouseRelease(
        view.viewport(),
        QtCore.Qt.MouseButton.LeftButton,
        modifier=QtCore.Qt.KeyboardModifier.ShiftModifier,
        pos=last_corner,
    )
    assert len(canvas.selection) == 2
    assert view.interaction_mode is InteractionMode.SELECT


@pytest.mark.parametrize("reference", [False, True])
def test_shift_drag_can_start_on_geometry(
    window: MainWindow, qtbot: Any, reference: bool
) -> None:
    """Shift+drag adds enclosed dots when it starts on a selected dot.

    Args:
        window: Real application window.
        qtbot: Qt interaction fixture.
        reference: Whether to exercise the reference pane.
    """
    widget: Any = window.centralWidget()
    canvas: Any = widget.reference_canvas if reference else widget.canvas
    view: Any = widget.reference_graphics_view if reference else widget.graphicsView
    first: QtCore.QPointF = QtCore.QPointF(400, 300)
    second: QtCore.QPointF = QtCore.QPointF(550, 400)
    canvas.add_point(first)
    canvas.add_point(second)
    canvas.add_polygon_annotation(
        [
            QtCore.QPointF(x, y)
            for x, y in ((200, 100), (900, 100), (900, 650), (200, 650))
        ]
    )
    window.workspace_controls.select_tool(InteractionMode.SELECT)
    start: QtCore.QPoint = view.mapFromScene(first)
    end: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(650, 475))
    left: QtCore.Qt.MouseButton = QtCore.Qt.MouseButton.LeftButton
    shift: QtCore.Qt.KeyboardModifier = QtCore.Qt.KeyboardModifier.ShiftModifier
    qtbot.mouseClick(view.viewport(), left, pos=start)
    assert [point for _name, point in canvas.selection] == [first]

    qtbot.mousePress(view.viewport(), left, modifier=shift, pos=start)
    qtbot.mouseMove(view.viewport(), end)
    qtbot.mouseRelease(view.viewport(), left, modifier=shift, pos=end)

    assert [point for _name, point in canvas.selection] == [first, second]
    assert not canvas.selected_annotation_indices


def test_locked_and_failed_write_are_atomic(
    window: MainWindow, monkeypatch: Any
) -> None:
    """Locked geometry and failed sidecar writes leave the entire group unchanged.

    Args:
        window: Real application window.
        monkeypatch: Attribute substitution fixture.
    """
    widget: Any = window.centralWidget()
    canvas: Any = widget.canvas
    canvas.add_point(QtCore.QPointF(400, 300))
    canvas.add_line_annotation([QtCore.QPointF(600, 300), QtCore.QPointF(800, 500)])
    window.workspace_controls.select_tool(InteractionMode.SELECT)
    editor: Any = window.workspace_controls.editors[widget.graphicsView]
    editor.select_box(widget.graphicsView.viewport().rect())
    original: list[tuple[float, float]] = list(canvas.external_annotations[0].points)
    canvas.external_annotations[0].set_locked(True)
    assert not editor.edit(offset=QtCore.QPointF(25, 10))
    assert "locked" in widget.workspace_feedback.notice
    assert canvas.points["a.png"]["Bird"][0] == QtCore.QPointF(400, 300)
    assert canvas.external_annotations[0].points == original
    canvas.external_annotations[0].set_locked(False)
    history: int = len(canvas.undo_queue)
    monkeypatch.setattr(
        canvas, "_apply_annotation_history_snapshot", lambda *_args: False
    )
    assert not editor.edit(offset=QtCore.QPointF(25, 10))
    assert canvas.points["a.png"]["Bird"][0] == QtCore.QPointF(400, 300)
    assert canvas.external_annotations[0].points == original
    assert len(canvas.undo_queue) == history


def test_vertex_drag_and_overlap_chooser(window: MainWindow, qtbot: Any) -> None:
    """Selected vertices edit independently, and coincident items offer a chooser.

    Args:
        window: Real application window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    canvas: Any = widget.canvas
    view: Any = widget.graphicsView
    canvas.add_line_annotation([QtCore.QPointF(400, 300), QtCore.QPointF(700, 500)])
    window.workspace_controls.select_tool(InteractionMode.SELECT)
    midpoint: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(550, 400))
    qtbot.mouseClick(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=midpoint)
    window.workspace_controls.shape_actions[ShapeTool.VERTICES].trigger()
    original: list[tuple[float, float]] = list(canvas.external_annotations[0].points)
    start: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(*original[0]))
    end: QtCore.QPoint = start + QtCore.QPoint(20, 30)
    delta: QtCore.QPointF = view.mapToScene(end) - view.mapToScene(start)
    history: int = len(canvas.undo_queue)
    qtbot.mousePress(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=start)
    qtbot.mouseMove(view.viewport(), end)
    qtbot.mouseRelease(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=end)
    assert canvas.external_annotations[0].points == [
        (original[0][0] + delta.x(), original[0][1] + delta.y()),
        original[1],
    ]
    assert len(canvas.undo_queue) == history + 1
    widget.undo_global_history()
    assert canvas.external_annotations[0].points == original
    window.workspace_controls.select_tool(InteractionMode.SELECT)
    editor: Any = window.workspace_controls.editors[view]
    editor.clear()
    canvas.add_point(QtCore.QPointF(550, 400))
    chosen: list[str] = []

    def choose_annotation() -> None:
        """Choose the annotation from the actual overlap popup."""
        popup: Any = QtWidgets.QApplication.activePopupWidget()
        assert isinstance(popup, QtWidgets.QMenu)
        actions: list[QtGui.QAction] = popup.actions()
        assert len(actions) == 2
        action: QtGui.QAction = next(
            action for action in actions if "annotation" in action.text()
        )
        chosen.append(action.text())
        popup.setActiveAction(action)
        qtbot.keyClick(popup, QtCore.Qt.Key.Key_Return)

    QtCore.QTimer.singleShot(20, choose_annotation)
    qtbot.mouseClick(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=midpoint)
    assert chosen
    assert canvas.selected_annotation_indices == {0}
    assert not canvas.selection


def test_native_metadata_and_other_image_history(
    window: MainWindow, qtbot: Any
) -> None:
    """Group edits preserve sidecar metadata and undo correctly after navigation.

    Args:
        window: Real application window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    canvas: Any = widget.canvas
    canvas.add_point(QtCore.QPointF(400, 300))
    canvas.add_polygon_annotation(
        [QtCore.QPointF(600, 300), QtCore.QPointF(800, 300), QtCore.QPointF(700, 500)]
    )
    path: Path = Path(canvas.directory) / "a.json"
    raw: dict[str, Any] = json.loads(path.read_text())
    raw["custom_metadata"] = {"survey": "retain me"}
    raw["imageData"] = "opaque-existing-embedding"
    raw["shapes"][0]["description"] = "retain this too"
    path.write_text(json.dumps(raw))
    canvas.display_external_annotations(str(Path(canvas.directory) / "a.png"))
    window.workspace_controls.select_tool(InteractionMode.SELECT)
    editor: Any = window.workspace_controls.editors[widget.graphicsView]
    editor.select_box(widget.graphicsView.viewport().rect())
    assert editor.edit(offset=QtCore.QPointF(15, 25))
    after: dict[str, Any] = json.loads(path.read_text())
    assert after["custom_metadata"] == raw["custom_metadata"]
    assert after["imageData"] == raw["imageData"]
    assert after["shapes"][0]["description"] == raw["shapes"][0]["description"]
    widget.load_current_image("b.png")
    qtbot.wait(10)
    widget.undo_global_history()
    assert canvas.points["a.png"]["Bird"][0] == QtCore.QPointF(400, 300)
    assert (
        json.loads(path.read_text())["shapes"][0]["points"]
        == raw["shapes"][0]["points"]
    )
    widget.redo_global_history()
    assert canvas.points["a.png"]["Bird"][0] == QtCore.QPointF(415, 325)


def test_polygon_interior_and_existing_dot_selection(
    window: MainWindow, qtbot: Any
) -> None:
    """Polygon interiors are selectable and Count selections carry into editing.

    Args:
        window: Real application window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    canvas: Any = widget.canvas
    view: Any = widget.graphicsView
    canvas.add_point(QtCore.QPointF(400, 300))
    canvas.add_polygon_annotation(
        [
            QtCore.QPointF(200, 100),
            QtCore.QPointF(1000, 100),
            QtCore.QPointF(1000, 700),
            QtCore.QPointF(200, 700),
        ]
    )
    canvas.select_points(QtCore.QRectF(390, 290, 20, 20))
    window.workspace_controls.select_tool(InteractionMode.SELECT)
    assert len(canvas.selection) == 1
    editor: Any = window.workspace_controls.editors[view]
    editor.clear()
    position: QtCore.QPoint = view.mapFromScene(QtCore.QPointF(700, 450))
    qtbot.mouseClick(view.viewport(), QtCore.Qt.MouseButton.LeftButton, pos=position)
    assert canvas.selected_annotation_indices == {0}
    assert not canvas.selection
