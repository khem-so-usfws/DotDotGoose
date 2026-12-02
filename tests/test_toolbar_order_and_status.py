"""Toolbar grouping, path visibility, default pane layout, and quiet status."""

from pathlib import Path
from typing import Any, cast

from PyQt6 import QtCore, QtGui, QtWidgets
from pytestqt.qtbot import QtBot

from ddg.central_graphics_view import InteractionMode
from ddg.central_widget import CentralWidget
from ddg.main_window import MainWindow
from test_workspace_controls import window  # noqa: F401


def test_toolbar_order_pipes_and_one_active_tool(
    window: MainWindow, qtbot: Any
) -> None:
    """Layout, Display, and Tools read left to right with one tool on.

    Args:
        window: Initialized application window.
        qtbot: Qt interaction fixture.
    """
    window.resize(1900, 950)
    qtbot.wait(30)
    layout: Any = window.centralWidget().workspace_layout
    controls: Any = window.workspace_controls
    panels: QtWidgets.QToolBar = window.findChild(QtWidgets.QToolBar, "sidebarToolbar")
    assert panels.x() < controls.display_toolbar.x() < controls.tools_toolbar.x()
    assert not hasattr(controls, "navigate_toolbar")
    assert len(layout.toolbar_pipes) == 4
    assert all(pipe.text() == "|" and pipe.isVisible() for pipe in layout.toolbar_pipes)
    assert [action.text() for action in controls.display_actions.values()] == [
        "Points",
        "Grid",
        "Navigator",
        "Annotations",
    ]
    # The 1.9.4 order: Annotate | Edit | Count.
    annotate: Any = layout.annotate_group
    edit: Any = layout.edit_group
    count: Any = layout.count_group
    assert layout.groups[2:] == [annotate, edit, count]
    assert annotate.x() < edit.x() < count.x()
    order: list[InteractionMode] = [
        InteractionMode.POINT,
        InteractionMode.TEXT_LABEL,
        InteractionMode.LINE,
        InteractionMode.POLYGON,
        InteractionMode.SELECT,
        InteractionMode.COUNT,
    ]
    tool_actions: list[QtGui.QAction] = [controls.actions[mode] for mode in order]
    assert [action.text() for action in tool_actions] == [
        "Landmark",
        "Text Label",
        "Line",
        "Polygon",
        "Select",
        "Count Points",
    ]
    assert [button.defaultAction() for button in annotate.buttons] == tool_actions[:4]
    assert [button.defaultAction() for button in edit.buttons] == [
        tool_actions[4],
        controls.shape_default,
    ]
    assert [button.defaultAction() for button in count.buttons] == tool_actions[5:]
    assert annotate.selector.menu().actions() == tool_actions[:4]
    assert edit.selector.menu().actions() == [
        tool_actions[4],
        controls.shape_menu.menuAction(),
    ]
    assert count.buttons[0].x() < controls.class_combo.x()
    snap, trace = edit.option_buttons
    assert snap.isVisible() and trace.isVisible()
    assert controls.shape_button.x() < snap.x() < trace.x()
    assert not edit.inline_pipes
    for mode in order[1:] + order[:1]:
        controls.actions[mode].trigger()
        assert [action.isChecked() for action in controls.actions.values()].count(
            True
        ) == 1
        assert controls.mode is mode
        assert all(
            pane.graphics_view.interaction_mode is mode
            for pane, _canvas in layout.widget.workspace_feedback.panes
        )
    font: QtGui.QFont = QtGui.QFont(window.font())
    font.setPointSize(16)
    window.setFont(font)
    window.resize(900, 850)
    qtbot.wait(50)
    # Annotate and Edit collapse to split buttons; Count never collapses.
    assert annotate.compact and edit.compact and not count.compact
    assert controls.mode is InteractionMode.POINT
    assert annotate.selector.text() == "Landmark"
    assert annotate.selector.isChecked()
    assert edit.selector.text() == "Select"
    assert not edit.selector.isChecked()
    assert (
        annotate.selector.popupMode()
        == QtWidgets.QToolButton.ToolButtonPopupMode.MenuButtonPopup
    )
    controls.actions[InteractionMode.LINE].trigger()
    qtbot.wait(10)
    assert annotate.selector.text() == "Line"
    controls.actions[InteractionMode.COUNT].trigger()
    qtbot.wait(10)
    # The collapsed button keeps the last-used tool; one click reuses it.
    assert annotate.selector.text() == "Line"
    assert not annotate.selector.isChecked()
    annotate.selector.click()
    assert controls.mode is InteractionMode.LINE
    assert count.buttons[0].isVisible()
    assert controls.class_combo.isVisible()


def test_panel_buttons_keep_their_geometry(window: MainWindow, qtbot: QtBot) -> None:
    """Toggling a pane group keeps the toolbar steady beside the Views menu.

    Args:
        window: Initialized application window.
        qtbot: Qt interaction fixture.
    """
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    group: Any = widget.workspace_layout.groups[0]
    buttons: list[QtWidgets.QToolButton] = group.buttons[:2]
    assert [button.defaultAction() for button in buttons] == [
        window.left_panes_action,
        window.right_panes_action,
    ]
    views: QtWidgets.QToolButton = window.views_button
    assert group.buttons[2] is views
    assert views.menu() is window.views_menu
    assert views.popupMode() == QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup
    before: list[QtCore.QRect] = [
        QtCore.QRect(button.mapTo(window, QtCore.QPoint()), button.size())
        for button in group.buttons
    ]
    size_hints: list[QtCore.QSize] = [button.sizeHint() for button in buttons]
    for button in buttons:
        assert button.isVisible() and button.isChecked()
        for checked in (False, True):
            qtbot.mouseClick(button, QtCore.Qt.MouseButton.LeftButton)
            assert button.isChecked() == checked
            assert [item.sizeHint() for item in buttons] == size_hints
            qtbot.wait(30)
            assert [
                QtCore.QRect(item.mapTo(window, QtCore.QPoint()), item.size())
                for item in group.buttons
            ] == before


def test_working_directory_has_visible_space(window: MainWindow, qtbot: Any) -> None:
    """The path has real visible width and safely abbreviates long directories.

    Args:
        window: Initialized application window.
        qtbot: Qt interaction fixture.
    """
    widget: Any = window.centralWidget()
    label: Any = widget.labelWorkingDirectory
    assert widget.frameCenter.isAncestorOf(label)
    assert label.width() > 50
    assert label.text()
    assert label.full_path == widget.canvas.directory
    assert label.toolTip() == widget.canvas.directory
    assert widget.horizontalLayout.stretch(widget.horizontalLayout.indexOf(label)) == 1
    available_width: int = label.contentsRect().width()
    segment: str = "long-project-name/"
    segment_width: int = label.fontMetrics().horizontalAdvance(segment)
    # Force overflow regardless of the window width or platform font.
    repetitions: int = available_width // segment_width + 2
    long_path: str = f"C:/Users/observer/{segment * repetitions}DotDotGoose"
    assert label.fontMetrics().horizontalAdvance(long_path) > available_width
    label.setText(long_path)
    displayed_path: str = label.text()
    assert label.full_path == long_path
    assert label.toolTip() == long_path
    # Check middle elision without relying on Qt's choice of ellipsis glyph.
    assert displayed_path != long_path
    assert displayed_path.startswith("C:/")
    assert displayed_path.endswith("DotDotGoose")
    assert label.fontMetrics().horizontalAdvance(displayed_path) <= available_width
    label.setText(widget.canvas.directory)
    window.resize(900, 850)
    qtbot.wait(30)
    assert label.width() > 30
    assert label.text()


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


def test_default_pane_layout_and_manual_sizes(window: MainWindow, qtbot: Any) -> None:
    """Panes start in the default places and keep a width the user chose.

    Args:
        window: Initialized application window.
        qtbot: Qt interaction fixture.
    """
    panes: Any = window.panes
    left: QtCore.Qt.DockWidgetArea = QtCore.Qt.DockWidgetArea.LeftDockWidgetArea
    right: QtCore.Qt.DockWidgetArea = QtCore.Qt.DockWidgetArea.RightDockWidgetArea
    assert panes.group(left) == [
        panes.classes,
        panes.summary,
        panes.project,
        panes.photo_selection,
    ]
    assert panes.group(right) == [panes.fields]
    # Image Selection is open by default as a tab behind Summary, so it is one
    # click away without taking width from the views.
    window.resize(1600, 950)
    qtbot.wait(30)
    assert window.tabifiedDockWidgets(panes.summary) == [panes.photo_selection]
    assert not panes.photo_selection.isHidden()
    assert front_tab(window, "Image Selection") == "Summary"
    assert window.tabifiedDockWidgets(panes.fields) == []
    assert panes.fields.width() >= 290
    assert [dock.windowTitle() for dock in panes.docks] == [
        "Classes",
        "Summary",
        "Project",
        "Fields",
        "Image Selection",
    ]
    window.resize(1800, 950)
    qtbot.wait(30)
    window.resizeDocks([panes.classes], [350], QtCore.Qt.Orientation.Horizontal)
    qtbot.wait(30)
    chosen: int = panes.classes.width()
    window.resize(window.width() - 60, window.height())
    qtbot.wait(30)
    assert abs(panes.classes.width() - chosen) <= 2


def test_save_status_blank_confirmation_and_failures(
    window: MainWindow, tmp_path: Path, monkeypatch: Any
) -> None:
    """Clean idle is quiet; Saved expires while unsaved/error messages persist.

    Args:
        window: Initialized application window.
        tmp_path: Isolated save destination.
        monkeypatch: Clock substitution fixture.
    """
    now: list[float] = [100.0]
    monkeypatch.setattr("ddg.workspace_controls.monotonic", lambda: now[0])
    monkeypatch.setattr("ddg.workspace_feedback.monotonic", lambda: now[0])
    widget: Any = window.centralWidget()
    controls: Any = window.workspace_controls
    widget.canvas.dirty = False
    controls.refresh()
    assert controls.save_indicator.text() == ""
    widget.canvas.add_point(QtCore.QPointF(300, 300))
    controls.refresh()
    assert controls.save_indicator.text() == "Unsaved changes"
    assert widget.canvas.save_points(str(tmp_path / "survey.pnt"))
    assert controls.save_indicator.text() == "Saved"
    now[0] = 106.0
    controls.refresh()
    assert controls.save_indicator.text() == ""
    assert "survey.pnt" in controls.save_indicator.toolTip()
    widget.canvas.add_point(QtCore.QPointF(350, 300))
    assert not widget.canvas.save_points(str(tmp_path / "missing" / "survey.pnt"))
    now[0] = 1000.0
    controls.refresh()
    assert controls.save_indicator.text() == "Save failed"
    assert widget.canvas.dirty
    assert widget.canvas.save_points(str(tmp_path / "survey.pnt"))
    widget.workspace_feedback.recovery_text = "Recovery failed: test failure"
    controls.refresh()
    assert controls.save_indicator.text() == "Recovery failed"
