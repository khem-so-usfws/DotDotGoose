"""Help ▸ Keyboard and Mouse: a non-modal reference of DDG's controls."""

from __future__ import annotations

from PyQt6 import QtCore, QtWidgets

# (input, action, where it works); kept in step with the v1.9.5 spec.
KEYBOARD: tuple[tuple[str, str, str], ...] = (
    ("1 to 0", "Select class 1 to 10", "View, Count Points"),
    ("C (hold) + drag", "Pan", "View"),
    ("Z (hold) + drag", "Zoom in to a rectangle", "View"),
    ("X (hold) + drag", "Zoom out from a rectangle", "View"),
    ("Up or W", "Previous image in the active view", "Anywhere but lists and text"),
    ("Down or S", "Next image in the active view", "Anywhere but lists and text"),
    ("Ctrl+S", "Save", "Anywhere"),
    ("Ctrl+Shift+S", "Save As", "Anywhere"),
    ("Ctrl+Z", "Undo", "Anywhere"),
    ("Ctrl+Y or Ctrl+Shift+Z", "Redo", "Anywhere"),
    ("Esc", "Cancel the draft, else clear the selection", "View"),
    ("Enter", "Finish a line or polygon; apply a shape edit", "View"),
    ("Delete or Backspace", "Delete the selection", "View"),
    ("R", "Change selected points to the active class", "View, Count Points"),
    ("D", "Show or hide points", "View, Count Points"),
    ("G", "Show or hide the grid", "View, Count Points"),
    ("Ctrl+Shift+M", "Landmark tool", "Anywhere"),
    ("Ctrl+Shift+T", "Text Label tool", "Anywhere"),
    ("Ctrl+Shift+L", "Line tool", "Anywhere"),
    ("Ctrl+Shift+P", "Polygon tool", "Anywhere"),
    ("Ctrl+Shift+E", "Select tool", "Anywhere"),
    ("Ctrl+Shift+C", "Count Points tool", "Anywhere"),
    ("Ctrl+Q", "Quit", "Anywhere"),
    ("Enter", "Open the image in the active view", "Image Selection"),
    ("Space", "Select or deselect the highlighted images", "Image Selection"),
    ("Ctrl+A", "Highlight every image", "Image Selection"),
)
MOUSE: tuple[tuple[str, str, str], ...] = (
    ("Wheel", "Zoom toward the cursor", "View"),
    ("Middle-button drag", "Pan", "View"),
    ("Click", "Use the tool; activates the view", "View"),
    ("Shift+drag", "Select points or items in a rectangle", "View"),
    ("Shift+click", "Add or remove an item from the selection", "View, Select"),
    ("Double-click", "Finish a line or polygon", "View"),
    ("Right-click", "Selection menu", "View"),
    (
        "Ctrl+click or Shift+click",
        "Highlight several images",
        "Image Selection",
    ),
    ("Right-click", "Select or deselect the highlighted images", "Image Selection"),
    ("Double-click", "Open the image in the active view", "Summary, Image Selection"),
    ("Drag a title bar", "Move, float, or dock a pane or view", "Panes, views"),
    ("Double-click a title bar", "Float or dock a pane or view", "Panes, views"),
)


class ShortcutsWindow(QtWidgets.QWidget):
    """Resizable, non-modal list of keyboard and mouse controls."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        """Build one table per input type.

        Args:
            parent: Owner window; the reference stays above it but not modal.
        """
        super().__init__(parent, QtCore.Qt.WindowType.Tool)
        self.setWindowTitle("Keyboard and Mouse")
        self.resize(560, 620)
        layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(self)
        for title, rows in (("Keyboard", KEYBOARD), ("Mouse", MOUSE)):
            label: QtWidgets.QLabel = QtWidgets.QLabel(title, self)
            label.setStyleSheet("font-weight: bold;")
            layout.addWidget(label)
            layout.addWidget(self.table(rows), len(rows))

    def table(self, rows: tuple[tuple[str, str, str], ...]) -> QtWidgets.QTableWidget:
        """Return a read-only table of inputs, actions, and scopes.

        Args:
            rows: Input, action, and scope for each control.

        Returns:
            Table widget.
        """
        table: QtWidgets.QTableWidget = QtWidgets.QTableWidget(len(rows), 3, self)
        table.setHorizontalHeaderLabels(["Input", "Action", "Where"])
        table.verticalHeader().hide()
        table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.NoSelection)
        for row, values in enumerate(rows):
            for column, text in enumerate(values):
                table.setItem(row, column, QtWidgets.QTableWidgetItem(text))
        header: QtWidgets.QHeaderView = table.horizontalHeader()
        header.setSectionResizeMode(
            0, QtWidgets.QHeaderView.ResizeMode.ResizeToContents
        )
        header.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(
            2, QtWidgets.QHeaderView.ResizeMode.ResizeToContents
        )
        return table
