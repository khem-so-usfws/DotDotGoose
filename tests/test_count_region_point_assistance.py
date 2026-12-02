"""Tests for count-region point highlighting and placement assistance."""

from __future__ import annotations

from typing import Any

from PyQt6 import QtCore, QtGui, QtWidgets

from ddg import Canvas
from ddg.annotations import Annotation, AnnotationShape


def _count_region() -> Annotation:
    """Return a simple square count-region annotation."""
    return Annotation(
        label="count_region",
        shape_type=AnnotationShape.POLYGON,
        points=[
            (0.0, 0.0),
            (100.0, 0.0),
            (100.0, 100.0),
            (0.0, 100.0),
        ],
    )


def test_point_outside_count_region_requires_explicit_region(qtbot: Any) -> None:
    """Images without a count region should not flag ordinary bird points."""
    canvas: Canvas = Canvas()

    assert canvas.point_is_outside_count_region(QtCore.QPointF(500.0, 500.0)) is False

    canvas.external_annotations = [_count_region()]

    assert canvas.point_is_outside_count_region(QtCore.QPointF(50.0, 50.0)) is False
    assert canvas.point_is_outside_count_region(QtCore.QPointF(150.0, 50.0)) is True


def test_display_points_marks_only_outside_points(qtbot: Any, monkeypatch: Any) -> None:
    """Outside bird points should receive a distinct warning-ring graphic."""
    canvas: Canvas = Canvas()
    canvas.current_image_name = "IMG_8000.JPG"
    canvas.current_class_name = "COMU"
    canvas.colors = {"COMU": QtGui.QColor("blue")}
    canvas.points = {
        "IMG_8000.JPG": {
            "COMU": [
                QtCore.QPointF(50.0, 50.0),
                QtCore.QPointF(150.0, 50.0),
            ]
        }
    }
    canvas.external_annotations = [_count_region()]
    monkeypatch.setattr(
        canvas,
        "highlight_outside_count_region_points_enabled",
        lambda: True,
    )

    canvas.display_points()

    item_kinds: list[object] = [item.data(0) for item in canvas.items()]
    assert item_kinds.count("ddg_bird_point") == 2
    assert item_kinds.count("ddg_count_region_warning") == 1


def test_outside_point_adds_with_status_notice(qtbot: Any, monkeypatch: Any) -> None:
    """An outside point is added at once and announced in the status bar."""
    canvas: Canvas = Canvas()
    canvas.current_image_name = "IMG_8001.JPG"
    canvas.current_class_name = "COMU"
    canvas.colors = {"COMU": QtGui.QColor("blue")}
    canvas.points = {"IMG_8001.JPG": {}}
    canvas.external_annotations = [_count_region()]
    monkeypatch.setattr(
        canvas,
        "warn_outside_count_region_point_enabled",
        lambda: True,
    )

    def no_dialog(*_args: object, **_kwargs: object) -> None:
        """Fail if adding a point still opens a dialog."""
        raise AssertionError("no dialog expected")

    monkeypatch.setattr(QtWidgets.QMessageBox, "question", no_dialog)
    messages: list[str] = []
    canvas.status_message.connect(messages.append)

    canvas.add_point(QtCore.QPointF(150.0, 50.0))

    assert canvas.points["IMG_8001.JPG"]["COMU"] == [QtCore.QPointF(150.0, 50.0)]
    assert canvas.dirty is True
    assert messages == ["Point added outside the count region · Ctrl+Z to undo"]

    messages.clear()
    canvas.add_point(QtCore.QPointF(50.0, 50.0))
    assert messages == []


def test_outside_point_warning_can_be_disabled(qtbot: Any, monkeypatch: Any) -> None:
    """Disabling the notice should allow outside points silently."""
    canvas: Canvas = Canvas()
    canvas.current_image_name = "IMG_8002.JPG"
    canvas.current_class_name = "COMU"
    canvas.colors = {"COMU": QtGui.QColor("blue")}
    canvas.points = {"IMG_8002.JPG": {}}
    canvas.external_annotations = [_count_region()]
    monkeypatch.setattr(
        canvas,
        "warn_outside_count_region_point_enabled",
        lambda: False,
    )
    monkeypatch.setattr(
        canvas,
        "highlight_outside_count_region_points_enabled",
        lambda: False,
    )

    canvas.add_point(QtCore.QPointF(150.0, 50.0))

    assert canvas.points["IMG_8002.JPG"]["COMU"] == [
        QtCore.QPointF(150.0, 50.0)
    ]
    assert canvas.dirty is True


def test_display_points_reads_highlight_preference_once(
    qtbot: Any, monkeypatch: Any
) -> None:
    """One redraw should not query persistent settings once per point."""
    canvas: Canvas = Canvas()
    canvas.current_image_name = "IMG_8003.JPG"
    canvas.current_class_name = "COMU"
    canvas.colors = {"COMU": QtGui.QColor("blue")}
    canvas.points = {
        "IMG_8003.JPG": {
            "COMU": [QtCore.QPointF(float(x), 50.0) for x in range(10)]
        }
    }
    canvas.external_annotations = [_count_region()]
    calls: list[bool] = []

    def highlight_enabled() -> bool:
        """Record one preference lookup and return the enabled state."""
        calls.append(True)
        return True

    monkeypatch.setattr(
        canvas,
        "highlight_outside_count_region_points_enabled",
        highlight_enabled,
    )

    canvas.display_points()

    assert len(calls) == 1
