"""Unified dot and annotation selection with transactional group edits."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from PyQt6 import QtCore, QtGui, QtWidgets, sip

from .annotations import Annotation, AnnotationShape
from .canvas import Canvas, HistoryEvent
from .central_graphics_view import CentralGraphicsView, InteractionMode

if TYPE_CHECKING:
    from .workspace_controls import WorkspaceControls

PointSnapshot = dict[str, list[tuple[QtCore.QPointF, QtCore.QPointF]]]


@dataclass
class EditState:
    """Point object identities/coordinates and an optional sidecar snapshot."""

    points: PointSnapshot
    annotations: dict[str, Any] | None


def apply_selection_state(canvas: Canvas, event: HistoryEvent, index: int) -> bool:
    """Restore one side of a mixed edit, writing annotations before point changes.

    Args:
        canvas: Owning scene/project.
        event: Complete mixed-edit history event.
        index: Before-state index (2) or after-state index (3).

    Returns:
        Whether the complete edit was restored successfully.
    """
    image_path: str = str(event[1])
    state: EditState = cast(EditState, event[index])
    if bool(event[4]) and not canvas._apply_annotation_history_snapshot(
        image_path, state.annotations, None
    ):
        return False
    name: str = Path(image_path).name
    if bool(event[5]):
        old_classes: set[str] = set(canvas.points.get(name, {}))
        restored: dict[str, list[QtCore.QPointF]] = {}
        for class_name, points in state.points.items():
            restored[class_name] = []
            for point, position in points:
                point.setX(position.x())
                point.setY(position.y())
                restored[class_name].append(point)
        canvas.points[name] = restored
        for class_name in old_classes | set(restored):
            canvas.update_point_count.emit(
                name, class_name, len(restored.get(class_name, []))
            )
        canvas.dirty = True
    if canvas.current_image_name == name:
        canvas.selection = []
        canvas.clear_external_annotation_selection()
        canvas.display_points()
    return True


def ask_offset(parent: QtWidgets.QWidget) -> QtCore.QPointF | None:
    """Ask for an X and Y offset in one dialog.

    Args:
        parent: Dialog owner.

    Returns:
        The offset in source pixels, or None when cancelled or zero.
    """
    dialog: QtWidgets.QDialog = QtWidgets.QDialog(parent)
    dialog.setWindowTitle("Move by Offset")
    form: QtWidgets.QFormLayout = QtWidgets.QFormLayout(dialog)
    fields: list[QtWidgets.QDoubleSpinBox] = []
    for label in ("X (pixels)", "Y (pixels)"):
        field: QtWidgets.QDoubleSpinBox = QtWidgets.QDoubleSpinBox(dialog)
        field.setRange(-1000000, 1000000)
        field.setDecimals(1)
        form.addRow(label, field)
        fields.append(field)
    buttons: QtWidgets.QDialogButtonBox = QtWidgets.QDialogButtonBox(
        QtWidgets.QDialogButtonBox.StandardButton.Ok
        | QtWidgets.QDialogButtonBox.StandardButton.Cancel,
        dialog,
    )
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    form.addRow(buttons)
    fields[0].selectAll()
    accepted: bool = dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted
    offset: QtCore.QPointF = QtCore.QPointF(fields[0].value(), fields[1].value())
    dialog.deleteLater()
    if not accepted or offset.isNull():
        return None
    return offset


@dataclass
class Target:
    """A screen-distance hit on a dot or annotation."""

    kind: str
    distance: float
    annotation: int = -1
    class_name: str = ""
    point: QtCore.QPointF | None = None


class SelectionEditor(QtCore.QObject):
    """Provide the same selection and edit gestures for both kinds of geometry."""

    def __init__(
        self,
        controls: WorkspaceControls,
        view: CentralGraphicsView,
        canvas: Canvas,
    ) -> None:
        """Install selection gestures on one view, retaining C/Z/X navigation.

        Args:
            controls: Shared workspace tools.
            view: Target graphics view.
            canvas: Owning scene.
        """
        super().__init__(view)
        self.controls: WorkspaceControls = controls
        self.view: CentralGraphicsView = view
        self.canvas: Canvas = canvas
        self.gesture: str = ""
        self.start: QtCore.QPoint = QtCore.QPoint()
        self.source_start: QtCore.QPointF = QtCore.QPointF()
        self.drag_rect: QtCore.QRect = QtCore.QRect()
        self.rubber: QtWidgets.QRubberBand = QtWidgets.QRubberBand(
            QtWidgets.QRubberBand.Shape.Rectangle, view.viewport()
        )
        # One right-click menu for the selection, in every tool.
        self.menu: QtWidgets.QMenu = QtWidgets.QMenu(view)
        self.active_class_action: QtGui.QAction = self.menu.addAction(
            "Change to Active Class\tR", self.change_to_active_class
        )
        self.class_menu: QtWidgets.QMenu = self.menu.addMenu("Change Class")
        self.class_menu.aboutToShow.connect(self.populate_class_menu)
        self.change_class_action: QtGui.QAction = self.class_menu.menuAction()
        self.move_action: QtGui.QAction = self.menu.addAction(
            "Move by Offset…", self.move_by_offset
        )
        self.delete_action: QtGui.QAction = self.menu.addAction(
            "Delete\tDel", self.delete_selection
        )
        self.menu.addSeparator()
        self.properties_action: QtGui.QAction = self.menu.addAction(
            "Properties…", self.properties
        )
        self.lock_action: QtGui.QAction = self.menu.addAction(
            "Lock", lambda: self.set_locked(True)
        )
        self.unlock_action: QtGui.QAction = self.menu.addAction(
            "Unlock", lambda: self.set_locked(False)
        )
        self.menu.addSeparator()
        self.clear_action: QtGui.QAction = self.menu.addAction(
            "Clear Selection\tEsc", self.clear
        )
        self.menu.aboutToShow.connect(self.update_menu)
        view.viewport().installEventFilter(self)
        view.installEventFilter(self)
        canvas.image_about_to_change.connect(self.cancel_gesture)

    def eventFilter(self, watched: QtCore.QObject, event: QtCore.QEvent) -> bool:
        """Handle selection events before the legacy annotation-only handlers.

        Args:
            watched: View or viewport receiving the event.
            event: Input event.

        Returns:
            Whether the event was handled here.
        """
        kind: QtCore.QEvent.Type = event.type()
        if kind not in {
            QtCore.QEvent.Type.KeyPress,
            QtCore.QEvent.Type.MouseButtonPress,
            QtCore.QEvent.Type.MouseButtonRelease,
            QtCore.QEvent.Type.MouseMove,
            QtCore.QEvent.Type.ContextMenu,
        } or sip.isdeleted(self.view):
            return False
        if (
            watched is self.view.viewport()
            and kind == QtCore.QEvent.Type.ContextMenu
            and self.controls.mode is not InteractionMode.SELECT
        ):
            # Drawing tools keep right-click free while a draft is open.
            if self.view.has_annotation_draft():
                return False
            self.view.view_activated.emit()
            if self.view.annotation_target_blocked:
                return True
            self.update_menu()
            self.menu.exec(cast(QtGui.QContextMenuEvent, event).globalPos())
            return True
        if self.controls.mode is not InteractionMode.SELECT:
            return False
        if (
            self.view._active_navigation_override() is not None
            or self.view.navigation_gesture is not None
        ) and kind != QtCore.QEvent.Type.KeyPress:
            return False
        if kind == QtCore.QEvent.Type.KeyPress:
            key: QtGui.QKeyEvent = cast(QtGui.QKeyEvent, event)
            if key.key() == QtCore.Qt.Key.Key_Escape:
                if self.view.navigation_gesture is not None:
                    return False
                self.clear()
                event.accept()
                return True
            if key.key() in {QtCore.Qt.Key.Key_Delete, QtCore.Qt.Key.Key_Backspace}:
                self.delete_selection()
                event.accept()
                return True
        if watched is self.view.viewport():
            if kind == QtCore.QEvent.Type.MouseButtonPress:
                mouse: QtGui.QMouseEvent = cast(QtGui.QMouseEvent, event)
                if mouse.button() == QtCore.Qt.MouseButton.LeftButton:
                    self.press(mouse)
                    return True
            elif kind == QtCore.QEvent.Type.MouseMove and self.gesture:
                self.move(cast(QtGui.QMouseEvent, event))
                return True
            elif kind == QtCore.QEvent.Type.MouseButtonRelease:
                mouse = cast(QtGui.QMouseEvent, event)
                if mouse.button() == QtCore.Qt.MouseButton.LeftButton:
                    self.release(mouse)
                    return True
            elif kind == QtCore.QEvent.Type.ContextMenu:
                self.context_menu(cast(QtGui.QContextMenuEvent, event))
                return True
        return False

    def point_snapshot(self) -> PointSnapshot:
        """Capture source coordinates while retaining count-dot object identities."""
        return {
            name: [(point, QtCore.QPointF(point)) for point in points]
            for name, points in self.canvas.points.get(
                self.canvas.current_image_name, {}
            ).items()
        }

    def selection_description(self) -> str:
        """Describe selected points, annotations, and locks for the tooltip."""
        counts: Counter[str] = Counter(name for name, _point in self.canvas.selection)
        lines: list[str] = [
            f"{sum(counts.values())} points; "
            f"{len(self.canvas.selected_annotation_indices)} annotations"
        ]
        lines.extend(f"{name}: {count}" for name, count in sorted(counts.items()))
        for index in sorted(self.canvas.selected_annotation_indices):
            annotation: Annotation = self.canvas.external_annotations[index]
            lines.append(
                f"{annotation.display_label} ({annotation.shape_type.value})"
                + (" · locked" if annotation.locked else "")
            )
        return "\n".join(lines)

    def single_annotation(self) -> Annotation | None:
        """Return the one selected annotation when no dots are selected."""
        indices: set[int] = self.canvas.selected_annotation_indices
        if len(indices) != 1 or self.canvas.selection:
            return None
        index: int = next(iter(indices))
        if 0 <= index < len(self.canvas.external_annotations):
            return self.canvas.external_annotations[index]
        return None

    def update_menu(self) -> None:
        """Enable, rather than hide, the actions for the current selection."""
        dots: bool = bool(self.canvas.selection)
        anything: bool = dots or bool(self.canvas.selected_annotation_indices)
        annotation: Annotation | None = self.single_annotation()
        self.active_class_action.setEnabled(
            dots and self.canvas.current_class_name is not None
        )
        self.change_class_action.setEnabled(dots and bool(self.canvas.classes))
        self.move_action.setEnabled(anything)
        self.delete_action.setEnabled(anything)
        self.properties_action.setEnabled(annotation is not None)
        self.lock_action.setEnabled(annotation is not None and not annotation.locked)
        self.unlock_action.setEnabled(annotation is not None and annotation.locked)
        self.clear_action.setEnabled(anything)

    def populate_class_menu(self) -> None:
        """List the project's classes as Change Class choices."""
        self.class_menu.clear()
        for row, name in enumerate(self.canvas.classes):
            action: QtGui.QAction = self.class_menu.addAction(
                name, lambda target=name: self.change_class(target)
            )
            if row < 10:
                action.setToolTip(f"{name} ({(row + 1) % 10})")

    def properties(self) -> None:
        """Use the existing properties editor for one selected annotation."""
        self.controls.widget.edit_selected_annotation_properties_for_canvas(self.canvas)

    def set_locked(self, locked: bool) -> None:
        """Lock or unlock the one selected annotation.

        Args:
            locked: Requested lock state.
        """
        if self.single_annotation() is not None:
            self.canvas.selected_external_annotation_index = next(
                iter(self.canvas.selected_annotation_indices)
            )
            self.controls.widget.set_selected_annotation_locked_for_canvas(
                self.canvas, locked
            )
            self.controls.refresh()

    def change_to_active_class(self) -> None:
        """Move the selected dots to the active class (the R key)."""
        if self.canvas.current_class_name is not None:
            self.change_class(self.canvas.current_class_name)

    def change_class(self, target: str) -> None:
        """Move the selected dots to an existing class as one undoable edit.

        Args:
            target: Destination class.
        """
        if not self.canvas.selection or target not in self.canvas.classes:
            return
        if self.canvas.change_selected_point_class(target):
            current_canvas: Canvas = self.controls.widget.canvas
            if (
                self.canvas is not current_canvas
                and self.canvas.current_image_name == current_canvas.current_image_name
            ):
                current_canvas.display_points()
            self.controls.refresh()

    def refresh_selection(self) -> None:
        """Render selection highlights and handles without changing geometry."""
        indices: set[int] = self.canvas.selected_annotation_indices
        self.canvas.selected_external_annotation_index = (
            next(iter(indices))
            if len(indices) == 1 and not self.canvas.selection
            else None
        )
        self.canvas._rerender_external_annotations(
            refresh_mask=False, refresh_points=False
        )
        self.canvas.display_points()
        self.controls.refresh()

    def clear(self) -> None:
        """Clear dots and annotations while retaining Select."""
        self.cancel_gesture()
        self.canvas.selection = []
        self.canvas.clear_external_annotation_selection()
        self.canvas.display_points()
        self.controls.feedback.notice = ""
        self.controls.refresh()

    def cancel_gesture(self) -> None:
        """Discard the visual drag preview; committed geometry is unchanged."""
        self.gesture = ""
        self.rubber.hide()

    @staticmethod
    def segment_distance(
        point: QtCore.QPointF, first: QtCore.QPointF, last: QtCore.QPointF
    ) -> float:
        """Measure a screen-space distance to a segment.

        Args:
            point: Cursor position.
            first: Segment start.
            last: Segment end.

        Returns:
            Distance in viewport pixels.
        """
        delta: QtCore.QPointF = last - first
        length: float = delta.x() ** 2 + delta.y() ** 2
        fraction: float = (
            max(
                0.0,
                min(
                    1.0,
                    (
                        (point.x() - first.x()) * delta.x()
                        + (point.y() - first.y()) * delta.y()
                    )
                    / length,
                ),
            )
            if length
            else 0.0
        )
        return QtCore.QLineF(point, first + fraction * delta).length()

    def hits(self, position: QtCore.QPoint) -> list[Target]:
        """Find visible geometry using a fixed eight-pixel screen tolerance.

        Args:
            position: Viewport cursor position.

        Returns:
            Candidates ordered by distance and dot preference.
        """
        cursor: QtCore.QPointF = QtCore.QPointF(position)
        result: list[Target] = []
        # Use viewport bounds so a label can be selected between its letters.
        annotation_items: set[int] = {
            int(item.data(1))
            for item in self.view.items(
                QtCore.QRect(position, QtCore.QSize(1, 1)),
                QtCore.Qt.ItemSelectionMode.IntersectsItemBoundingRect,
            )
            if item.data(0) == "ddg_external_annotation"
        }
        if self.canvas.show_points:
            for name, points in self.canvas.points.get(
                self.canvas.current_image_name, {}
            ).items():
                for point in points:
                    distance: float = QtCore.QLineF(
                        cursor, QtCore.QPointF(self.view.mapFromScene(point))
                    ).length()
                    if distance <= 8:
                        result.append(
                            Target("dot", distance, class_name=name, point=point)
                        )
        for index, annotation in enumerate(self.canvas.external_annotations):
            if not self.canvas.annotation_type_visible(annotation.visibility_type):
                continue
            points: list[QtCore.QPointF] = [
                QtCore.QPointF(self.view.mapFromScene(QtCore.QPointF(x, y)))
                for x, y in annotation.points
            ]
            inside: bool = False
            if len(points) == 1:
                distance = QtCore.QLineF(cursor, points[0]).length()
                if annotation.is_text_label and index in annotation_items:
                    distance = min(distance, 4.0)
            else:
                pairs: list[tuple[QtCore.QPointF, QtCore.QPointF]] = list(
                    zip(points, points[1:])
                )
                if annotation.shape_type is AnnotationShape.POLYGON:
                    pairs.append((points[-1], points[0]))
                distance = min(
                    self.segment_distance(cursor, first, last) for first, last in pairs
                )
                if annotation.shape_type is AnnotationShape.POLYGON and QtGui.QPolygonF(
                    points
                ).containsPoint(cursor, QtCore.Qt.FillRule.OddEvenFill):
                    inside = True
                    distance = min(distance, 20.0)
            if distance <= 8 or inside:
                result.append(Target("annotation", distance, annotation=index))
        result.sort(key=lambda hit: (hit.distance, hit.kind != "dot"))
        return result

    def choose(self, position: QtCore.QPoint) -> Target | None:
        """Resolve close overlaps with a menu rather than choosing arbitrarily.

        Args:
            position: Viewport cursor position.

        Returns:
            Chosen hit or no selection.
        """
        hits: list[Target] = self.hits(position)
        if not hits:
            return None
        first: Target = hits[0]
        nearby: list[Target] = [first]
        identities: set[tuple[str, int]] = {
            (
                ("dot", id(first.point))
                if first.kind == "dot"
                else ("annotation", first.annotation)
            )
        }
        for hit in hits[1:]:
            identity: tuple[str, int] = (
                ("dot", id(hit.point))
                if hit.kind == "dot"
                else ("annotation", hit.annotation)
            )
            if hit.distance <= first.distance + 1.5 and identity not in identities:
                nearby.append(hit)
                identities.add(identity)
        if len(nearby) == 1:
            return first
        selected: list[Target] = [hit for hit in nearby if self.is_selected(hit)]
        if len(selected) == 1:
            return selected[0]
        menu: QtWidgets.QMenu = QtWidgets.QMenu(self.view)
        actions: dict[QtGui.QAction, Target] = {}
        for number, hit in enumerate(nearby, 1):
            text: str = (
                f"Point · {hit.class_name}"
                if hit.kind == "dot"
                else f"{self.canvas.external_annotations[hit.annotation].display_label} · annotation {hit.annotation + 1}"
            )
            actions[menu.addAction(f"{number}. {text}")] = hit
        action: QtGui.QAction | None = menu.exec(
            self.view.viewport().mapToGlobal(position)
        )
        return actions.get(action) if action is not None else None

    def is_selected(self, target: Target) -> bool:
        """Check a candidate against identity-based count and annotation selection.

        Args:
            target: Candidate item.

        Returns:
            Whether the item is already selected.
        """
        return (
            any(point is target.point for _name, point in self.canvas.selection)
            if target.kind == "dot"
            else target.annotation in self.canvas.selected_annotation_indices
        )

    def toggle(self, target: Target) -> None:
        """Add or remove a candidate without changing other selected items.

        Args:
            target: Candidate item.
        """
        if target.kind == "dot":
            if self.is_selected(target):
                self.canvas.selection = [
                    (name, point)
                    for name, point in self.canvas.selection
                    if point is not target.point
                ]
            elif target.point is not None:
                self.canvas.selection.append((target.class_name, target.point))
        elif target.annotation in self.canvas.selected_annotation_indices:
            self.canvas.selected_annotation_indices.remove(target.annotation)
        else:
            self.canvas.selected_annotation_indices.add(target.annotation)
        self.refresh_selection()

    def press(self, event: QtGui.QMouseEvent) -> None:
        """Select on the first click and arm movement only for selected items.

        Args:
            event: Left-button press.
        """
        self.view.view_activated.emit()
        if self.view.annotation_target_blocked:
            return
        self.cancel_gesture()
        self.start = event.position().toPoint()
        self.source_start = self.view.mapToScene(self.start)
        shift: bool = bool(event.modifiers() & QtCore.Qt.KeyboardModifier.ShiftModifier)
        if shift:
            # Defer hit testing until release so a box can start over geometry.
            self.gesture = "box"
            self.rubber.setGeometry(QtCore.QRect(self.start, QtCore.QSize()))
            event.accept()
            return
        candidates: list[Target] = self.hits(self.start)
        target: Target | None = self.choose(self.start) if candidates else None
        if candidates and target is None:
            return
        if target is None:
            self.clear()
            return
        if not self.is_selected(target):
            self.clear()
            self.toggle(target)
        elif self.editable():
            self.gesture = "move"
            bounds: QtCore.QRectF = QtCore.QRectF()
            for point in self.selected_positions():
                pixel: QtCore.QPoint = self.view.mapFromScene(point)
                rect: QtCore.QRectF = QtCore.QRectF(
                    pixel.x() - 6, pixel.y() - 6, 12, 12
                )
                bounds = bounds.united(rect)
            self.drag_rect = bounds.toAlignedRect()
        event.accept()

    def selected_positions(self) -> list[QtCore.QPointF]:
        """Return vertices and dot centers used for the group drag preview."""
        return [QtCore.QPointF(point) for _name, point in self.canvas.selection] + [
            QtCore.QPointF(x, y)
            for index in self.canvas.selected_annotation_indices
            for x, y in self.canvas.external_annotations[index].points
        ]

    def move(self, event: QtGui.QMouseEvent) -> None:
        """Show a bounding-box preview without changing saved geometry mid-drag.

        Args:
            event: Drag position.
        """
        position: QtCore.QPoint = event.position().toPoint()
        if (
            position - self.start
        ).manhattanLength() < QtWidgets.QApplication.startDragDistance():
            return
        self.rubber.setGeometry(
            QtCore.QRect(self.start, position).normalized()
            if self.gesture == "box"
            else self.drag_rect.translated(position - self.start)
        )
        self.rubber.show()

    def release(self, event: QtGui.QMouseEvent) -> None:
        """Commit a group edit or finish an additive click or box selection.

        Args:
            event: Left-button release.
        """
        position: QtCore.QPoint = event.position().toPoint()
        dragged: bool = (
            position - self.start
        ).manhattanLength() >= QtWidgets.QApplication.startDragDistance()
        if self.gesture == "box":
            if dragged:
                self.select_box(QtCore.QRect(self.start, position).normalized())
            elif not self.rubber.isVisible():
                # A drag that returns to its origin should not toggle the item.
                target: Target | None = self.choose(self.start)
                if target is not None:
                    self.toggle(target)
        elif self.gesture and dragged:
            self.edit(offset=self.view.mapToScene(position) - self.source_start)
        self.cancel_gesture()
        event.accept()

    def select_box(self, rect: QtCore.QRect) -> None:
        """Add visible items fully enclosed by a screen-space rectangle.

        Args:
            rect: Selection rectangle in viewport coordinates.
        """
        if self.canvas.show_points:
            for name, points in self.canvas.points.get(
                self.canvas.current_image_name, {}
            ).items():
                for point in points:
                    if rect.contains(self.view.mapFromScene(point)) and not any(
                        existing is point for _name, existing in self.canvas.selection
                    ):
                        self.canvas.selection.append((name, point))
        for index, annotation in enumerate(self.canvas.external_annotations):
            if self.canvas.annotation_type_visible(annotation.visibility_type) and all(
                rect.contains(self.view.mapFromScene(QtCore.QPointF(x, y)))
                for x, y in annotation.points
            ):
                self.canvas.selected_annotation_indices.add(index)
        self.refresh_selection()

    def editable(self) -> bool:
        """Block a whole operation if its selection contains a locked annotation."""
        if any(
            self.canvas.external_annotations[index].locked
            for index in self.canvas.selected_annotation_indices
        ):
            self.controls.feedback.notice = "Selection includes a locked annotation. Unlock it or remove it from the selection before moving/deleting."
            self.controls.refresh()
            return False
        return True

    def edit(
        self,
        offset: QtCore.QPointF | None = None,
        delete: bool = False,
    ) -> bool:
        """Commit a single atomic, undoable dot/annotation group change.

        Args:
            offset: Source-pixel translation, or no translation for deletion.
            delete: Whether to remove selected items.

        Returns:
            Whether the operation committed successfully.
        """
        if (
            not (self.canvas.selection or self.canvas.selected_annotation_indices)
            or not self.editable()
        ):
            return False
        if offset is not None and offset.isNull() and not delete:
            return False
        image_path: str = str(
            Path(self.canvas.directory) / (self.canvas.current_image_name or "")
        )
        annotation_edit: bool = bool(self.canvas.selected_annotation_indices)
        point_edit: bool = bool(self.canvas.selection)
        snapshot: dict[str, Any] | None = (
            self.canvas._annotation_history_snapshot(image_path)
            if annotation_edit
            else None
        )
        if annotation_edit and (
            snapshot is None or self.canvas._annotation_snapshot_unavailable(snapshot)
        ):
            self.controls.feedback.notice = "Cannot edit: the annotation sidecar could not be read. No items changed."
            self.controls.refresh()
            return False
        before: EditState = EditState(
            self.point_snapshot() if point_edit else {}, snapshot
        )
        after: EditState = EditState(
            {
                name: [(point, QtCore.QPointF(position)) for point, position in points]
                for name, points in before.points.items()
            },
            deepcopy(snapshot),
        )
        selected_ids: set[int] = {id(point) for _name, point in self.canvas.selection}
        if point_edit:
            for name, points in after.points.items():
                after.points[name] = [
                    (
                        point,
                        (
                            position + (offset or QtCore.QPointF())
                            if id(point) in selected_ids
                            else position
                        ),
                    )
                    for point, position in points
                    if not (delete and id(point) in selected_ids)
                ]
        source_indices: set[int] = set()
        if after.annotations is not None:
            shapes: list[dict[str, Any]] = after.annotations["shapes"]
            for index in self.canvas.selected_annotation_indices:
                source: int | None = self.canvas.external_annotations[
                    index
                ].source_shape_index
                if source is None or not 0 <= source < len(shapes):
                    self.controls.feedback.notice = "Cannot edit an annotation with no valid sidecar index. No items changed."
                    self.controls.refresh()
                    return False
                source_indices.add(source)
                if not delete:
                    delta: QtCore.QPointF = offset or QtCore.QPointF()
                    shapes[source]["points"] = [
                        [x + delta.x(), y + delta.y()]
                        for x, y in shapes[source]["points"]
                    ]
            if delete:
                after.annotations["shapes"] = [
                    shape
                    for index, shape in enumerate(shapes)
                    if index not in source_indices
                ]
        event: HistoryEvent = (
            "selection_edit",
            image_path,
            before,
            after,
            annotation_edit,
            point_edit,
        )
        if not apply_selection_state(self.canvas, event, 3):
            self.controls.feedback.notice = (
                "The selection edit could not be saved. No items changed."
            )
            self.controls.refresh()
            return False
        self.canvas._append_history_event(event)
        if not delete:
            self.canvas.selection = [
                (name, point)
                for name, points in before.points.items()
                for point, _position in points
                if id(point) in selected_ids
            ]
            self.canvas.selected_annotation_indices = (
                set(
                    source_index
                    for source_index, annotation in enumerate(
                        self.canvas.external_annotations
                    )
                    if annotation.source_shape_index in source_indices
                )
                if annotation_edit
                else set()
            )
            self.refresh_selection()
        self.controls.feedback.notice = ""
        self.controls.refresh()
        return True

    def delete_selection(self) -> None:
        """Delete the selection using the same undoable action for either type."""
        self.cancel_gesture()
        self.edit(delete=True)

    def move_by_offset(self) -> None:
        """Move the whole selection by a precise source-pixel offset."""
        if not self.editable():
            return
        offset: QtCore.QPointF | None = ask_offset(self.view)
        if offset is not None:
            self.edit(offset=offset)

    def context_menu(self, event: QtGui.QContextMenuEvent) -> None:
        """Expose whole-item actions for the clicked selection.

        Args:
            event: Requested context-menu position.
        """
        self.view.view_activated.emit()
        if self.view.annotation_target_blocked:
            return
        hit: Target | None = self.choose(event.pos())
        if hit is not None and not self.is_selected(hit):
            self.clear()
            self.toggle(hit)
        if not (self.canvas.selection or self.canvas.selected_annotation_indices):
            return
        self.update_menu()
        self.menu.exec(event.globalPos())
