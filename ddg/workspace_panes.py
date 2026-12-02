"""Dockable panes, Left Panes and Right Panes groups, and pane layout memory.

Panes are the dockable tool windows around the views: Classes, Summary,
Project, Fields, and Image Selection.  They dock on the left or right, or
float.  Dragging a title bar floats or docks a pane, and double-clicking it
toggles.  A group is decided by location when its toolbar button is clicked:
Left Panes is whatever is docked on the left at that moment.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6 import QtCore, QtGui, QtWidgets

if TYPE_CHECKING:
    from .central_widget import CentralWidget
    from .main_window import MainWindow

LEFT: QtCore.Qt.DockWidgetArea = QtCore.Qt.DockWidgetArea.LeftDockWidgetArea
RIGHT: QtCore.Qt.DockWidgetArea = QtCore.Qt.DockWidgetArea.RightDockWidgetArea
SIDES: dict[QtCore.Qt.DockWidgetArea, str] = {LEFT: "left", RIGHT: "right"}
# Bump when the saved main-window state can no longer be restored.
# 3: Image Selection opens as its own column right of Fields.
# 4: Image Selection opens below Fields; Project keeps its buttons' height.
LAYOUT_VERSION: int = 4


class DockTitleBar(QtWidgets.QWidget):
    """Caption and close button; the rest of the bar drags the dock.

    Mouse events the bar does not use reach the dock, so Qt's own drag to
    float or redock and double-click to toggle keep working without a
    separate Float or Dock button.
    """

    def __init__(
        self,
        dock: QtWidgets.QDockWidget,
        close_tip: str,
        follow_title: bool = True,
    ) -> None:
        """Build the bar for one dock.

        Args:
            dock: Dock that receives the bar and its unused mouse events.
            close_tip: Tooltip and accessible name for the close button.
            follow_title: Whether the caption tracks the dock's window title.
        """
        super().__init__(dock)
        row: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(6, 2, 2, 2)
        row.setSpacing(3)
        self.caption: QtWidgets.QLabel = QtWidgets.QLabel(dock.windowTitle(), self)
        self.caption.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Preferred,
            QtWidgets.QSizePolicy.Policy.Preferred,
        )
        self.caption.setStyleSheet("font-weight: bold;")
        # Presses pass through the caption, so the whole row is a drag handle.
        self.caption.setAttribute(
            QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )
        row.addWidget(self.caption, 1)
        self.close_button: QtWidgets.QToolButton = QtWidgets.QToolButton(self)
        self.close_button.setAutoRaise(True)
        self.close_button.setIcon(
            dock.style().standardIcon(
                QtWidgets.QStyle.StandardPixmap.SP_TitleBarCloseButton
            )
        )
        self.close_button.setToolTip(close_tip)
        self.close_button.setAccessibleName(close_tip)
        self.close_button.clicked.connect(dock.close)
        row.addWidget(self.close_button)
        self.setToolTip("Drag to move, float, or dock · double-click to float or dock")
        if follow_title:
            dock.windowTitleChanged.connect(self.caption.setText)


def pane_dock(
    window: QtWidgets.QMainWindow, title: str, name: str, content: QtWidgets.QWidget
) -> QtWidgets.QDockWidget:
    """Wrap one pane's content in a dock that can sit left, right, or float.

    Args:
        window: Main window that owns the dock.
        title: Pane name shown in its title bar.
        name: Stable object name used by saved layouts.
        content: Pane contents.

    Returns:
        The new dock widget.
    """
    dock: QtWidgets.QDockWidget = QtWidgets.QDockWidget(title, window)
    dock.setObjectName(name)
    dock.setWidget(content)
    configure_dock(dock)
    return dock


def configure_dock(dock: QtWidgets.QDockWidget) -> None:
    """Allow left, right, or floating placement with a caption-and-close bar.

    Args:
        dock: Pane dock to configure.
    """
    dock.setAllowedAreas(LEFT | RIGHT)
    dock.setFeatures(
        QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetClosable
        | QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetMovable
        | QtWidgets.QDockWidget.DockWidgetFeature.DockWidgetFloatable
    )
    if not isinstance(dock.titleBarWidget(), DockTitleBar):
        dock.setTitleBarWidget(DockTitleBar(dock, f"Close {dock.windowTitle()}"))


class WorkspacePanes(QtCore.QObject):
    """Build the five panes and keep the Left/Right Panes buttons in sync."""

    def __init__(
        self,
        window: MainWindow,
        photo_selection: QtWidgets.QDockWidget,
        left_action: QtGui.QAction,
        right_action: QtGui.QAction,
    ) -> None:
        """Move the sidebar contents into docks and apply the saved layout.

        Args:
            window: Main window.
            photo_selection: Existing Image Selection dock.
            left_action: Checkable Left Panes action.
            right_action: Checkable Right Panes action.
        """
        super().__init__(window)
        self.window: MainWindow = window
        self.widget: CentralWidget = window.centralWidget()
        self.settings: QtCore.QSettings = QtCore.QSettings("AMNH", "DotDotGoose")
        self.actions: dict[QtCore.Qt.DockWidgetArea, QtGui.QAction] = {
            LEFT: left_action,
            RIGHT: right_action,
        }
        # Panes hidden by a group button, by object name, per side.
        self.hidden: dict[QtCore.Qt.DockWidgetArea, list[str]] = {LEFT: [], RIGHT: []}
        self.syncing: bool = False
        # True until Image Selection first opens below Fields in the default layout.
        self.split_pending: bool = True
        window.setDockOptions(
            QtWidgets.QMainWindow.DockOption.AnimatedDocks
            | QtWidgets.QMainWindow.DockOption.AllowTabbedDocks
            | QtWidgets.QMainWindow.DockOption.AllowNestedDocks
        )
        self.widget.workspace_layout.detach_sidebars()
        self.classes: QtWidgets.QDockWidget = pane_dock(
            window, "Classes", "classesPane", self.build_classes()
        )
        self.summary: QtWidgets.QDockWidget = pane_dock(
            window, "Summary", "summaryPane", self.build_summary()
        )
        self.project: QtWidgets.QDockWidget = pane_dock(
            window, "Project", "projectPane", self.build_project()
        )
        self.fields: QtWidgets.QDockWidget = pane_dock(
            window, "Fields", "fieldsPane", self.build_fields()
        )
        self.photo_selection: QtWidgets.QDockWidget = photo_selection
        configure_dock(photo_selection)
        # Its bottom buttons line up with the Working Directory row too.
        # The editor's own "widget" attribute shadows QDockWidget.widget().
        body: QtWidgets.QWidget | None = QtWidgets.QDockWidget.widget(photo_selection)
        body_layout: QtWidgets.QLayout | None = body.layout() if body else None
        if body_layout is not None:
            margins: QtCore.QMargins = body_layout.contentsMargins()
            margins.setBottom(self.bottom_margin())
            body_layout.setContentsMargins(margins)
        self.docks: list[QtWidgets.QDockWidget] = [
            self.classes,
            self.summary,
            self.project,
            self.fields,
            self.photo_selection,
        ]
        self.defaults: dict[str, QtCore.Qt.DockWidgetArea] = {
            self.classes.objectName(): LEFT,
            self.summary.objectName(): LEFT,
            self.project.objectName(): LEFT,
            self.fields.objectName(): RIGHT,
            self.photo_selection.objectName(): RIGHT,
        }
        self.default_layout()
        for dock in self.docks:
            dock.toggleViewAction().toggled.connect(lambda _shown: self.sync())
            dock.dockLocationChanged.connect(lambda area, d=dock: self.docked(d, area))
            dock.topLevelChanged.connect(lambda _floating: self.sync())
        self.photo_selection.visibilityChanged.connect(self.size_selection_split)
        for area, action in self.actions.items():
            action.toggled.connect(
                lambda shown, side=area: self.set_group_visible(side, shown)
            )
        self.restore()
        self.sync()

    def build_classes(self) -> QtWidgets.QWidget:
        """Return the class table with a Point Radius and color footer."""
        point_widget = self.widget.point_widget
        content: QtWidgets.QWidget = QtWidgets.QWidget()
        layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(content)
        layout.setContentsMargins(4, 4, 4, 4)
        group: QtWidgets.QGroupBox = point_widget.groupBoxClasses
        group.setTitle("")
        group.setFlat(True)
        layout.addWidget(group, 1)
        footer: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        footer.setContentsMargins(4, 0, 4, 0)
        footer.addWidget(QtWidgets.QLabel("Point Radius", content))
        point_widget.label_2.hide()
        footer.addWidget(point_widget.spinBoxPointRadius)
        footer.addStretch(1)
        point_widget.labelPointColor.setToolTip("Active class color")
        point_widget.labelPointColor.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        footer.addWidget(point_widget.labelPointColor)
        layout.addLayout(footer)
        return content

    def build_summary(self) -> QtWidgets.QWidget:
        """Return the image and class count tree."""
        group: QtWidgets.QGroupBox = self.widget.point_widget.groupBoxSummary
        group.setTitle("")
        group.setFlat(True)
        return group

    def bottom_margin(self) -> int:
        """Return the gap below the Working Directory row in the central area.

        Panes docked at the bottom of a side use it so their last row of
        buttons lines up with that row on every platform style.

        Returns:
            Bottom margin in pixels.
        """
        layout: QtWidgets.QLayout | None = self.widget.layout()
        return layout.contentsMargins().bottom() if layout is not None else 4

    def build_project(self) -> QtWidgets.QWidget:
        """Return the project buttons, aligned to the pane's bottom edge.

        Docked at the bottom of the left column, the Reset and Export row then
        lines up with the Working Directory row below the views.
        """
        widget: CentralWidget = self.widget
        content: QtWidgets.QWidget = QtWidgets.QWidget()
        layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(content)
        layout.setContentsMargins(4, 4, 4, self.bottom_margin())
        # Extra height goes above the buttons wherever the pane is placed.
        layout.addStretch(1)
        layout.addWidget(widget.workspace_layout.project_frame)
        # The pane keeps its buttons' height; Summary takes the spare height.
        content.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Preferred,
            QtWidgets.QSizePolicy.Policy.Maximum,
        )
        widget.point_widget.frameControls.hide()
        return content

    def build_fields(self) -> QtWidgets.QWidget:
        """Return the survey ID, image data, and custom fields."""
        frame: QtWidgets.QFrame = self.widget.frameCustomField
        frame.setMinimumWidth(0)
        frame.show()
        return frame

    def default_layout(self) -> None:
        """Dock Classes, Summary, Project left; Fields and Image Selection right.

        Image Selection starts open below Fields in the right column, in plain
        sight without narrowing the views.
        """
        window: QtWidgets.QMainWindow = self.window
        for dock in self.docks:
            dock.setFloating(False)
            window.removeDockWidget(dock)
        window.addDockWidget(LEFT, self.classes)
        window.addDockWidget(LEFT, self.summary, QtCore.Qt.Orientation.Vertical)
        window.addDockWidget(LEFT, self.project, QtCore.Qt.Orientation.Vertical)
        window.addDockWidget(RIGHT, self.fields)
        window.splitDockWidget(
            self.fields, self.photo_selection, QtCore.Qt.Orientation.Vertical
        )
        for dock in self.docks:
            dock.show()
        self.fields.raise_()
        window.resizeDocks(
            [self.classes, self.fields], [300, 300], QtCore.Qt.Orientation.Horizontal
        )
        project_height: int = self.project.sizeHint().height()
        window.resizeDocks(
            [self.classes, self.summary, self.project],
            [260, 300, project_height],
            QtCore.Qt.Orientation.Vertical,
        )
        # The split is sized once the docks have real heights (first showing).
        self.split_pending = True
        self.hidden = {LEFT: [], RIGHT: []}

    def size_selection_split(self, visible: bool) -> None:
        """Give Image Selection most of the right column the first time it opens.

        Args:
            visible: Whether the Image Selection pane just became visible.
        """
        if not visible or not self.split_pending:
            return
        self.split_pending = False
        if self.area(self.photo_selection) == self.area(self.fields) == RIGHT:
            # Fields needs little height; the image list benefits from more.
            total: int = self.fields.height() + self.photo_selection.height()
            self.window.resizeDocks(
                [self.fields, self.photo_selection],
                [total * 2 // 5, total * 3 // 5],
                QtCore.Qt.Orientation.Vertical,
            )

    def reset_layout(self) -> None:
        """Restore the default pane layout and forget group memory."""
        self.syncing = True
        try:
            self.default_layout()
        finally:
            self.syncing = False
        self.sync()
        if self.window.isVisible():
            # Size the Fields / Image Selection split once the layout settles.
            QtCore.QTimer.singleShot(0, lambda: self.size_selection_split(True))

    def is_open(self, dock: QtWidgets.QDockWidget) -> bool:
        """Return whether a pane is open, including a tab behind another pane.

        Args:
            dock: Pane to check.
        """
        return dock.toggleViewAction().isChecked()

    def area(self, dock: QtWidgets.QDockWidget) -> QtCore.Qt.DockWidgetArea | None:
        """Return the dock area a docked pane sits in, or None when floating.

        Args:
            dock: Pane to locate.
        """
        if dock.isFloating():
            return None
        area: QtCore.Qt.DockWidgetArea = self.window.dockWidgetArea(dock)
        return area if area in SIDES else None

    def group(self, area: QtCore.Qt.DockWidgetArea) -> list[QtWidgets.QDockWidget]:
        """Return the panes docked in one area right now.

        Args:
            area: Left or right dock area.
        """
        return [dock for dock in self.docks if self.area(dock) == area]

    def set_group_visible(self, area: QtCore.Qt.DockWidgetArea, shown: bool) -> None:
        """Hide or show every pane docked on one side.

        Args:
            area: Left or right dock area.
            shown: Whether the group should be visible.
        """
        if self.syncing:
            return
        self.syncing = True
        try:
            if not shown:
                visible: list[QtWidgets.QDockWidget] = [
                    dock for dock in self.group(area) if self.is_open(dock)
                ]
                self.hidden[area] = [dock.objectName() for dock in visible]
                for dock in visible:
                    dock.hide()
            else:
                names: list[str] = self.hidden[area]
                targets: list[QtWidgets.QDockWidget] = [
                    dock for dock in self.group(area) if dock.objectName() in names
                ]
                if not targets:
                    # Nothing remembered: show every pane last docked here.
                    targets = self.group(area)
                for dock in targets:
                    dock.show()
                self.hidden[area] = []
        finally:
            self.syncing = False
        self.sync()

    def docked(
        self, dock: QtWidgets.QDockWidget, area: QtCore.Qt.DockWidgetArea
    ) -> None:
        """Forget a side's group memory once a pane is docked into it.

        Args:
            dock: Pane that moved.
            area: Its new dock area.
        """
        if not self.syncing and area in SIDES and self.is_open(dock):
            self.hidden[area] = []
        self.sync()

    def sync(self) -> None:
        """Check each group button while any pane on that side is open."""
        if self.syncing:
            return
        for area, action in self.actions.items():
            shown: bool = any(self.is_open(dock) for dock in self.group(area))
            if action.isChecked() != shown:
                blocker: QtCore.QSignalBlocker = QtCore.QSignalBlocker(action)
                action.setChecked(shown)
                del blocker

    def show_pane(self, dock: QtWidgets.QDockWidget) -> None:
        """Open a pane and bring its tab to the front.

        Args:
            dock: Pane to show.
        """
        dock.show()
        dock.raise_()

    def save(self) -> None:
        """Save dock positions, tabs, sizes, and group memory for the app."""
        self.settings.setValue("panes/state", self.window.saveState(LAYOUT_VERSION))
        for area, side in SIDES.items():
            self.settings.setValue(f"panes/hidden_{side}", list(self.hidden[area]))

    def restore(self) -> None:
        """Apply the saved layout, if any, after the default one."""
        state: QtCore.QByteArray | None = self.settings.value("panes/state")
        if state and self.window.restoreState(state, LAYOUT_VERSION):
            # A saved layout already holds the user's pane sizes.
            self.split_pending = False
        for area, side in SIDES.items():
            names: object = self.settings.value(f"panes/hidden_{side}", [])
            if isinstance(names, str):
                names = [names]
            self.hidden[area] = [str(name) for name in names or []]
