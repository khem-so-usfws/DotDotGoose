"""Regression tests for project save, reopen, class, and export fixes in 1.9.4."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from PyQt6 import QtCore, QtGui, QtWidgets

from ddg import Canvas


def counting_canvas(monkeypatch: pytest.MonkeyPatch) -> Canvas:
    """Return a canvas with two photos and two classes, without rendering.

    Args:
        monkeypatch: Fixture used to skip scene drawing.

    Returns:
        A canvas ready for point edits.
    """
    canvas: Canvas = Canvas()
    canvas.points = {"A.JPG": {}, "B.JPG": {}}
    canvas.classes = ["CLASS", "OTHER"]
    canvas.colors = {"CLASS": QtGui.QColor("blue"), "OTHER": QtGui.QColor("red")}
    canvas.current_image_name = "A.JPG"
    canvas.current_class_name = "CLASS"
    monkeypatch.setattr(canvas, "display_points", lambda: None)
    monkeypatch.setattr(
        canvas, "warn_outside_count_region_point_enabled", lambda: False
    )
    return canvas


@pytest.mark.parametrize("change", ["rename", "merge", "remove"])
def test_class_change_clears_history(
    qtbot: Any, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    """Undo after a class change cannot address the old class name."""
    canvas: Canvas = counting_canvas(monkeypatch)
    messages: list[str] = []
    canvas.status_message.connect(messages.append)
    point: QtCore.QPointF = QtCore.QPointF(1, 2)
    canvas.add_point(point)
    canvas.selection = [("CLASS", point)]
    canvas.delete_selected_points()
    canvas.undo()
    assert canvas.undo_queue and canvas.redo_queue

    if change == "rename":
        canvas.rename_class("CLASS", "NEW")
        assert canvas.points["A.JPG"]["NEW"] == [point]
    elif change == "merge":
        canvas.rename_class("CLASS", "OTHER")
        assert canvas.points["A.JPG"]["OTHER"] == [point]
    else:
        canvas.remove_class("CLASS")
        assert "CLASS" not in canvas.points["A.JPG"]

    assert canvas.undo_queue == [] and canvas.redo_queue == []
    assert not canvas.undo() and not canvas.redo()
    assert messages == ["Class changed. Undo history was cleared."]


def test_save_retry_keeps_the_successful_path(
    qtbot: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Quick save goes to the retry location, not the failed one."""
    canvas: Canvas = Canvas()
    canvas.directory = str(tmp_path)
    outside: Path = tmp_path / "elsewhere"
    outside.mkdir()
    names = iter([str(tmp_path / "locked.pnt"), str(outside / "copy.pnt")])
    monkeypatch.setattr(
        QtWidgets.QFileDialog, "getSaveFileName", lambda *_: (next(names), "")
    )
    monkeypatch.setattr(
        QtWidgets.QMessageBox,
        "exec",
        lambda _self: QtWidgets.QMessageBox.StandardButton.Save,
    )
    real_save = canvas.save_points
    monkeypatch.setattr(
        canvas,
        "save_points",
        lambda name: False if name.endswith("locked.pnt") else real_save(name),
    )
    assert canvas.save() is True
    assert canvas.previous_file_name == str(outside / "copy.pnt")
    assert (outside / "copy.pnt").is_file()


def test_cancelled_save_retry_reports_failure(
    qtbot: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Cancelling after a failed save leaves no project path behind."""
    canvas: Canvas = Canvas()
    canvas.directory = str(tmp_path)
    monkeypatch.setattr(
        QtWidgets.QFileDialog,
        "getSaveFileName",
        lambda *_: (str(tmp_path / "locked.pnt"), ""),
    )
    monkeypatch.setattr(
        QtWidgets.QMessageBox,
        "exec",
        lambda _self: QtWidgets.QMessageBox.StandardButton.Cancel,
    )
    monkeypatch.setattr(canvas, "save_points", lambda _name: False)
    assert canvas.save() is False
    assert canvas.previous_file_name is None


@pytest.mark.parametrize("folder", ["Colony #3", "Rock 100%", "Stack [north]"])
def test_reopen_project_in_folder_with_url_characters(
    qtbot: Any, tmp_path: Path, folder: str
) -> None:
    """Folder names are paths, never URLs, when a project is reopened."""
    directory: Path = tmp_path / folder
    directory.mkdir()
    for name in ("a.jpg", "b.tiff", "notes.txt"):
        if name.endswith(".txt"):
            (directory / name).write_text("x", encoding="utf-8")
        else:
            Image.new("RGB", (40, 30)).save(directory / name)
    project: Path = directory / "survey.pnt"
    project.write_text(
        json.dumps(
            {
                "classes": [],
                "points": {},
                "colors": {},
                "metadata": {"survey_id": "", "coordinates": {}},
            }
        ),
        encoding="utf-8",
    )
    canvas: Canvas = Canvas()
    canvas.load_points(str(project))
    assert canvas.directory == str(directory)
    # .tiff is accepted alongside .tif.
    assert set(canvas.points) == {"a.jpg", "b.tiff"}


def test_import_metadata_keeps_classes_with_dots(
    qtbot: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Imported classes are added without hiding classes that hold dots."""
    canvas: Canvas = counting_canvas(monkeypatch)
    canvas.points["A.JPG"] = {"OTHER": [QtCore.QPointF(3, 4)]}
    messages: list[str] = []
    canvas.status_message.connect(messages.append)
    template: Path = tmp_path / "template.pnt"
    template.write_text(
        json.dumps({"classes": ["Murre"], "colors": {"Murre": [1, 2, 3]}}),
        encoding="utf-8",
    )
    canvas.import_metadata(str(template))
    assert canvas.classes == ["Murre", "OTHER"]
    assert canvas.colors["Murre"] == QtGui.QColor(1, 2, 3)
    assert canvas.colors["OTHER"] == QtGui.QColor("red")
    assert messages == ["Kept classes with existing points: OTHER"]


def test_exports_use_filename_order(
    qtbot: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Full-project exports list photos in filename order like the sidebar."""
    canvas: Canvas = counting_canvas(monkeypatch)
    canvas.points = {"C.JPG": {}, "A.JPG": {}, "B.JPG": {}}
    output: Path = tmp_path / "counts.csv"
    canvas.export_counts(str(output))
    with output.open(encoding="utf-8", newline="") as stream:
        rows: list[dict[str, str]] = list(csv.DictReader(stream))
    assert [row["image"] for row in rows] == ["A.JPG", "B.JPG", "C.JPG"]
