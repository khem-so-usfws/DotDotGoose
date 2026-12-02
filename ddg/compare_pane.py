# -*- coding: utf-8 -*-
"""Image view pane: image picker, navigation arrows, and graphics view."""

from __future__ import annotations

from PyQt6 import QtCore, QtGui, QtWidgets

from .central_graphics_view import CentralGraphicsView


def unfinished_notice(view: str) -> str:
    """Return the status notice for a view that holds an unfinished shape.

    Args:
        view: View name, for example ``View 2``.

    Returns:
        Notice naming the view and the keys that resolve the draft.
    """
    return f"Unfinished shape in {view} · Enter finish · Esc cancel"


class ComparePane(QtWidgets.QFrame):
    """One image view: picker, Previous/Next, More, display controls, and the view.

    The pane owns no project state itself.  ``CentralWidget`` supplies the
    available photo names and responds to the emitted selection signal.  In
    the docked workspace, ``ImageWorkspace`` moves the picker row into the
    dock title bar; Fit, 1:1, rotation, and Enhance stay in the row below.
    """

    image_requested: QtCore.pyqtSignal = QtCore.pyqtSignal(str)

    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
        graphics_view: CentralGraphicsView | None = None,
    ) -> None:
        """Create the view pane.

        Args:
            parent: Optional Qt parent widget.
            graphics_view: Existing primary view, or None to create a new one.
        """
        super().__init__(parent)
        self.setObjectName("compareReferencePane")
        self.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
        self.setMinimumSize(0, 0)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored,
            QtWidgets.QSizePolicy.Policy.Ignored,
        )

        layout: QtWidgets.QVBoxLayout = QtWidgets.QVBoxLayout(self)
        layout.setSizeConstraint(QtWidgets.QLayout.SizeConstraint.SetNoConstraint)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)

        self.header: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.header.setSpacing(4)
        self.label: QtWidgets.QLabel = QtWidgets.QLabel(self.tr("View"), self)
        self.label.setStyleSheet("font-weight: bold;")
        self.header.addWidget(self.label)

        self.image_combo: QtWidgets.QComboBox = QtWidgets.QComboBox(self)
        self.image_combo.setSizeAdjustPolicy(
            QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.image_combo.setMinimumContentsLength(8)
        self.image_combo.setMinimumWidth(0)
        self.image_combo.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored,
            QtWidgets.QSizePolicy.Policy.Fixed,
        )
        self.image_combo.setToolTip(self.tr("Image in this view"))
        self.header.addWidget(self.image_combo, 1)

        # Prev and Next step this view alone; Up and Down do so app-wide.
        self.previous_button: QtWidgets.QPushButton = QtWidgets.QPushButton(
            self.tr("Prev"), self
        )
        self.previous_button.setToolTip(self.tr("Previous image (Up)"))
        self.next_button: QtWidgets.QPushButton = QtWidgets.QPushButton(
            self.tr("Next"), self
        )
        self.next_button.setToolTip(self.tr("Next image (Down)"))
        for button in (self.previous_button, self.next_button):
            button.setAutoDefault(False)
            button.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
            button.setFixedWidth(
                button.fontMetrics().horizontalAdvance(button.text()) + 18
            )
            self.header.addWidget(button)

        # Each view has its own display commands in a second row, as in 1.9.4.
        self.fit_action: QtGui.QAction = QtGui.QAction(self.tr("Fit"), self)
        self.actual_size_action: QtGui.QAction = QtGui.QAction(
            self.tr("Actual Size (1:1)"), self
        )
        self.actual_size_action.setIconText("1:1")
        self.rotate_left_action: QtGui.QAction = QtGui.QAction(
            self.tr("Rotate Left"), self
        )
        self.rotate_left_action.setIconText("↶")
        self.rotate_right_action: QtGui.QAction = QtGui.QAction(
            self.tr("Rotate Right"), self
        )
        self.rotate_right_action.setIconText("↷")

        self.overflow_button: QtWidgets.QToolButton = QtWidgets.QToolButton(self)
        self.overflow_button.setText("⋯")
        self.overflow_button.setToolTip(self.tr("More"))
        self.overflow_button.setAutoRaise(True)
        self.overflow_button.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        self.overflow_button.setPopupMode(
            QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup
        )
        self.overflow_menu: QtWidgets.QMenu = QtWidgets.QMenu(self.overflow_button)
        # Controls clipped by a narrow view reappear above this separator.
        self.proxy_separator: QtGui.QAction = self.overflow_menu.addSeparator()
        self.proxy_separator.setVisible(False)
        self.overflow_button.setMenu(self.overflow_menu)
        self.header.addWidget(self.overflow_button)
        layout.addLayout(self.header)

        self.controls: QtWidgets.QHBoxLayout = QtWidgets.QHBoxLayout()
        self.controls.setSpacing(4)
        self.controls.addStretch(1)
        self.control_buttons: list[QtWidgets.QToolButton] = []
        # Set by WorkspaceFeedback, which owns the live Enhance popup.
        self.enhance_action: QtGui.QAction | None = None
        self.enhance_button: QtWidgets.QToolButton | None = None
        self.overflow_proxies: dict[QtWidgets.QToolButton, QtGui.QAction] = {}
        self.fit_button: QtWidgets.QToolButton = self.add_control(self.fit_action)
        self.actual_size_button: QtWidgets.QToolButton = self.add_control(
            self.actual_size_action
        )
        self.rotate_left_button: QtWidgets.QToolButton = self.add_control(
            self.rotate_left_action
        )
        self.rotate_right_button: QtWidgets.QToolButton = self.add_control(
            self.rotate_right_action
        )
        layout.addLayout(self.controls)

        self.graphics_view: CentralGraphicsView = (
            graphics_view if graphics_view is not None else CentralGraphicsView(self)
        )
        if graphics_view is not None:
            self.setObjectName("compareCurrentPane")
        self.graphics_view.setMinimumSize(0, 0)
        layout.addWidget(self.graphics_view, 1)

        self.image_combo.currentTextChanged.connect(self._request_selected_image)
        self.previous_button.clicked.connect(self.previous_image)
        self.next_button.clicked.connect(self.next_image)
        self.fit_action.triggered.connect(self.fit_image)
        self.actual_size_action.triggered.connect(self.actual_size)
        self.rotate_left_action.triggered.connect(
            lambda: self.graphics_view.rotate_view(False)
        )
        self.rotate_right_action.triggered.connect(
            lambda: self.graphics_view.rotate_view(True)
        )

    def add_control(
        self, action: QtGui.QAction, menu: QtWidgets.QMenu | None = None
    ) -> QtWidgets.QToolButton:
        """Add a display command to this view's control row.

        Args:
            action: Command the button shows and triggers.
            menu: Optional popup the button opens instead, such as Enhance.

        Returns:
            The new button.
        """
        button: QtWidgets.QToolButton = QtWidgets.QToolButton(self)
        button.setDefaultAction(action)
        button.setFocusPolicy(QtCore.Qt.FocusPolicy.NoFocus)
        button.setToolTip(action.text())
        proxy: QtGui.QAction = QtGui.QAction(action.text(), self.overflow_menu)
        if menu is not None:
            button.setMenu(menu)
            button.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
            proxy.triggered.connect(lambda: menu.popup(QtGui.QCursor.pos()))
        else:
            proxy.triggered.connect(action.trigger)
        proxy.setVisible(False)
        self.overflow_menu.insertAction(self.proxy_separator, proxy)
        self.overflow_proxies[button] = proxy
        self.controls.addWidget(button)
        self.control_buttons.append(button)
        self.adapt_controls()
        return button

    def adapt_controls(self) -> None:
        """Show the controls that fit; offer the rest in More."""
        available: int = self.contentsRect().width() - 8
        used: int = 0
        hidden: bool = False
        for index, button in enumerate(self.control_buttons):
            used += button.sizeHint().width() + self.controls.spacing()
            # Fit stays visible; later controls move to More once clipped.
            show: bool = index == 0 or (not hidden and used <= available)
            hidden = hidden or not show
            button.setVisible(show)
            self.overflow_proxies[button].setVisible(not show)
        self.proxy_separator.setVisible(hidden)

    def resizeEvent(self, event: QtGui.QResizeEvent) -> None:
        """Re-fit the control row when the view changes width.

        Args:
            event: Qt resize event.
        """
        super().resizeEvent(event)
        self.adapt_controls()

    def control_widgets(self) -> list[QtWidgets.QWidget]:
        """Return the control-row buttons, which activate the view when pressed.

        Returns:
            Display command buttons in display order.
        """
        return list(self.control_buttons)

    def header_widgets(self) -> list[QtWidgets.QWidget]:
        """Return the picker-row controls, which activate the view when pressed.

        Returns:
            Picker, Prev, Next, and More in display order.
        """
        return [
            self.image_combo,
            self.previous_button,
            self.next_button,
            self.overflow_button,
        ]

    def set_images(self, image_names: list[str], selected: str | None = None) -> None:
        """Replace selectable image names without emitting a load request.

        Args:
            image_names: Photo basenames available in this view.
            selected: Image to preserve/select when present.
        """
        blocker: QtCore.QSignalBlocker = QtCore.QSignalBlocker(self.image_combo)
        self.image_combo.clear()
        self.image_combo.addItems(image_names)
        for index, name in enumerate(image_names):
            self.image_combo.setItemData(
                index, name, QtCore.Qt.ItemDataRole.ToolTipRole
            )
        if selected and selected in image_names:
            self.image_combo.setCurrentText(selected)
        del blocker
        self.image_combo.setToolTip(self.image_combo.currentText())
        enabled: bool = self.image_combo.count() > 0
        self.image_combo.setEnabled(enabled)
        self.previous_button.setEnabled(enabled)
        self.next_button.setEnabled(enabled)

    def selected_image(self) -> str | None:
        """Return the photo selected in this view's picker."""
        text: str = self.image_combo.currentText().strip()
        return text if text else None

    def select_image(self, image_name: str) -> None:
        """Select an image in the combo without emitting a load request.

        Args:
            image_name: Image basename already present in the selector.
        """
        index: int = self.image_combo.findText(image_name)
        if index < 0:
            return
        blocker: QtCore.QSignalBlocker = QtCore.QSignalBlocker(self.image_combo)
        self.image_combo.setCurrentIndex(index)
        del blocker
        self.image_combo.setToolTip(self.image_combo.currentText())

    def previous_image(self) -> None:
        """Select the previous photo in this view."""
        count: int = self.image_combo.count()
        if count <= 0:
            return
        index: int = max(0, self.image_combo.currentIndex() - 1)
        self.image_combo.setCurrentIndex(index)

    def next_image(self) -> None:
        """Select the next photo in this view."""
        count: int = self.image_combo.count()
        if count <= 0:
            return
        index: int = min(count - 1, self.image_combo.currentIndex() + 1)
        self.image_combo.setCurrentIndex(index)

    def fit_image(self) -> None:
        """Fit this pane's image while retaining its rotation."""
        self.graphics_view.fit_image()

    def actual_size(self) -> None:
        """Display this pane at 1:1 while retaining its rotation."""
        self.graphics_view.actual_size()

    def _request_selected_image(self, image_name: str) -> None:
        """Emit a non-empty selector change.

        Args:
            image_name: Newly selected image basename.
        """
        self.image_combo.setToolTip(image_name)
        if image_name:
            self.image_requested.emit(image_name)
