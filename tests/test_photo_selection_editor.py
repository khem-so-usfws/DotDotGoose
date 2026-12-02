"""Edit, restore, save, and reopen the working photo selection."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, cast

import pytest
from PIL import Image
from PyQt6 import QtCore, QtWidgets
from pytestqt.qtbot import QtBot

from ddg.canvas import Canvas
from ddg.central_widget import CentralWidget
from ddg.image_workspace import ImageWorkspace, nearest_photo
from ddg.main_window import MainWindow
from ddg.photo_selection import (
    EDITED_DESCRIPTION,
    PhotoSelection,
    build_selection_document,
    check_save_target,
    default_save_path,
    edited_selection,
    read_photo_selection,
    selection_from_project,
    selection_to_project,
    write_photo_selection,
)
from ddg.photo_selection_editor import PHOTO_COLUMN, PhotoSelectionEditor
from test_photo_selection import write_selection
from test_workspace_controls import window  # noqa: F401

PHOTOS: list[str] = ["a.png", "b.png", "c.png", "d.png", "e.png"]


def plan_selection(tmp_path: Path, chosen: list[str]) -> PhotoSelection:
    """Write and read a Tier 1 plan over every test photo.

    Args:
        tmp_path: Folder for the plan.
        chosen: Photos in the counting set.

    Returns:
        The imported selection.
    """
    indices: list[int] = [PHOTOS.index(name) for name in chosen]
    path: Path = write_selection(tmp_path / "selection-plan.json", PHOTOS, indices)
    return read_photo_selection(path)


def add_photos(widget: CentralWidget, tmp_path: Path) -> None:
    """Give the window fixture five photos.

    Args:
        widget: Central widget whose project receives the photos.
        tmp_path: Project folder.
    """
    for name in PHOTOS:
        if not (tmp_path / name).exists():
            Image.new("RGB", (1200, 800), (90, 100, 110)).save(tmp_path / name)
        widget.canvas.points.setdefault(name, {})


def open_editor(window: MainWindow, qtbot: QtBot) -> PhotoSelectionEditor:
    """Show the editor through the View menu action.

    Args:
        window: Main window fixture.
        qtbot: Qt interaction fixture.

    Returns:
        The visible editor.
    """
    window.edit_photo_selection_action.trigger()
    editor: PhotoSelectionEditor = window.photo_selection_editor
    qtbot.waitUntil(editor.isVisible)
    return editor


def row(editor: PhotoSelectionEditor, name: str) -> QtWidgets.QTreeWidgetItem:
    """Return the editor row for one photo.

    Args:
        editor: Visible editor.
        name: Photo filename.

    Returns:
        The matching list row.
    """
    items: list[QtWidgets.QTreeWidgetItem] = editor.photo_list.findItems(
        name, QtCore.Qt.MatchFlag.MatchExactly, PHOTO_COLUMN
    )
    assert len(items) == 1
    return items[0]


def set_checked(editor: PhotoSelectionEditor, name: str, checked: bool) -> None:
    """Click a photo's checkbox the way the analyst would.

    Args:
        editor: Visible editor.
        name: Photo filename.
        checked: Desired state.
    """
    row(editor, name).setCheckState(
        PHOTO_COLUMN,
        QtCore.Qt.CheckState.Checked if checked else QtCore.Qt.CheckState.Unchecked,
    )


# --------------------------------------------------------------------- model


def test_edit_and_return_to_original(tmp_path: Path) -> None:
    """An edit remembers its original and collapses back onto it exactly."""
    imported: PhotoSelection = plan_selection(tmp_path, ["b.png", "d.png"])
    edited: PhotoSelection | None = edited_selection(
        ["a.png", "b.png", "d.png"], imported
    )
    assert edited is not None
    assert edited.description == EDITED_DESCRIPTION
    assert edited.baseline is imported and edited.original is imported
    assert edited.source == imported.source
    again: PhotoSelection | None = edited_selection(["d.png", "b.png"], edited)
    assert again is imported
    from_all: PhotoSelection | None = edited_selection(["c.png"], None)
    assert from_all is not None and from_all.original is None


def test_document_round_trip_and_provenance(tmp_path: Path) -> None:
    """Saved files keep the shared schema, provenance, and the original."""
    imported: PhotoSelection = plan_selection(tmp_path, ["b.png", "d.png"])
    edited: PhotoSelection = cast(
        PhotoSelection, edited_selection(["a.png", "d.png"], imported)
    )
    target: Path = default_save_path(edited, str(tmp_path))
    assert target.name == "selection-plan-ddg-edited.json"
    saved: PhotoSelection = write_photo_selection(target, edited, PHOTOS, "1.9.4")
    assert saved.source == target and saved.original is imported

    document: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    assert document["schema_version"] == 1
    assert document["source_application"] == "DotDotGoose"
    assert document["source_version"] == "1.9.4"
    assert document["counting_set_source"] == "analyst"
    assert [photo["name"] for photo in document["photos"]] == PHOTOS
    assert document["counting_set"] == [0, 3]
    original: dict[str, Any] = document["original_selection"]
    assert original["path"] == "selection-plan.json"
    assert original["names"] == ["b.png", "d.png"]
    expected: str = hashlib.sha256(
        (tmp_path / "selection-plan.json").read_bytes()
    ).hexdigest()
    assert original["sha256"] == expected
    history: dict[str, Any] = document["modification_history"][0]
    assert history["added"] == ["a.png"] and history["removed"] == ["b.png"]
    assert not list(tmp_path.glob(".ddg-selection-*"))

    reloaded: PhotoSelection = read_photo_selection(target)
    assert reloaded.description == EDITED_DESCRIPTION
    assert reloaded.names == ("a.png", "d.png")
    assert reloaded.original is not None
    assert reloaded.original.names == imported.names
    assert reloaded.original.source == tmp_path / "selection-plan.json"


def test_document_rejects_photos_outside_project(tmp_path: Path) -> None:
    """Indices are only written for photos in the saved inventory."""
    stray: PhotoSelection = PhotoSelection(("z.png",), None, EDITED_DESCRIPTION)
    with pytest.raises(ValueError, match="z.png"):
        build_selection_document(stray, PHOTOS, "1.9.4", tmp_path / "out.json")


@pytest.mark.parametrize(
    "name", ["selection-plan.json", "Tier2-Selection.json", "run.json"]
)
def test_companion_outputs_are_never_targets(tmp_path: Path, name: str) -> None:
    """Companion files are refused even when they are not the original."""
    edited: PhotoSelection = PhotoSelection(("a.png",), None, EDITED_DESCRIPTION)
    with pytest.raises(ValueError, match="new name"):
        check_save_target(tmp_path / name, edited)


def test_original_file_is_never_a_target(tmp_path: Path) -> None:
    """The imported file cannot be overwritten under any name."""
    source: Path = write_selection(tmp_path / "kept.json", PHOTOS, [1])
    imported: PhotoSelection = read_photo_selection(source)
    edited: PhotoSelection = cast(
        PhotoSelection, edited_selection(["a.png", "b.png"], imported)
    )
    before: bytes = source.read_bytes()
    with pytest.raises(ValueError, match="original selection file"):
        write_photo_selection(source, edited, PHOTOS, "1.9.4")
    assert source.read_bytes() == before


def test_project_record_round_trip(tmp_path: Path) -> None:
    """The .pnt record restores the working selection and its original."""
    imported: PhotoSelection = plan_selection(tmp_path, ["b.png"])
    edited: PhotoSelection = cast(
        PhotoSelection, edited_selection(["b.png", "c.png"], imported)
    )
    restored: PhotoSelection = selection_from_project(
        json.loads(json.dumps(selection_to_project(edited)))
    )
    assert restored == edited
    with pytest.raises(ValueError):
        selection_from_project({"names": ["../x.png"]})


@pytest.mark.parametrize(
    ("photo", "used", "expected"),
    [
        ("c.png", set(), "d.png"),
        ("c.png", {"d.png"}, "e.png"),
        ("f.png", set(), "e.png"),
        ("z.png", {"e.png"}, "d.png"),
        ("c.png", {"b.png", "d.png", "e.png"}, "d.png"),
        (None, {"b.png"}, "d.png"),
    ],
)
def test_nearest_photo(photo: str | None, used: set[str], expected: str) -> None:
    """Replacements stay near the excluded photo in filename order."""
    assert nearest_photo(photo, ["b.png", "d.png", "e.png"], used) == expected


# ------------------------------------------------------------------------ UI


def test_editor_include_exclude_restore(
    window: MainWindow, qtbot: QtBot, tmp_path: Path  # noqa: F811
) -> None:
    """Checkbox edits apply live to pickers, the sidebar, and the indicator."""
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    add_photos(widget, tmp_path)
    widget.canvas.points["a.png"] = {"Bird": [QtCore.QPointF(5, 5)]}
    imported: PhotoSelection = plan_selection(tmp_path, ["b.png", "d.png"])
    assert widget.apply_photo_selection(imported)
    editor: PhotoSelectionEditor = open_editor(window, qtbot)

    assert editor.photo_list.topLevelItemCount() == len(PHOTOS)
    assert row(editor, "a.png").text(1) == "1"
    assert not editor.save_button.isEnabled()
    assert not window.restore_photo_selection_action.isEnabled()

    set_checked(editor, "a.png", True)
    selection: PhotoSelection | None = widget.canvas.photo_selection
    assert selection is not None and selection.names == ("a.png", "b.png", "d.png")
    assert selection.original is imported
    assert row(editor, "a.png").text(2) == "+"
    combo: QtWidgets.QComboBox = widget.current_pane.image_combo
    assert [combo.itemText(i) for i in range(combo.count())] == [
        "a.png",
        "b.png",
        "d.png",
    ]
    model = widget.point_widget.model
    assert model.rowCount() == 3
    assert window.photo_selection_label.text() == "Selected photos · 3 of 5"
    assert EDITED_DESCRIPTION in window.photo_selection_label.toolTip()
    assert "Changes 1 (+1 −0)" in editor.stats_label.text()
    assert window.restore_photo_selection_action.isEnabled()

    set_checked(editor, "d.png", False)
    assert row(editor, "d.png").text(2) == "−"
    assert "Imported 2" in editor.stats_label.text()

    window.restore_photo_selection_action.trigger()
    assert widget.canvas.photo_selection is imported
    assert row(editor, "a.png").checkState(PHOTO_COLUMN) == (
        QtCore.Qt.CheckState.Unchecked
    )


def test_bulk_actions_follow_filter_and_keep_one_photo(
    window: MainWindow, qtbot: QtBot, tmp_path: Path  # noqa: F811
) -> None:
    """Bulk buttons act on filtered rows and never empty the selection."""
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    add_photos(widget, tmp_path)
    editor: PhotoSelectionEditor = open_editor(window, qtbot)
    editor.filter_edit.setText("C.P")
    assert [
        editor.photo_list.topLevelItem(i).text(0)
        for i in range(editor.photo_list.topLevelItemCount())
        if not editor.photo_list.topLevelItem(i).isHidden()
    ] == ["c.png"]
    editor.exclude_button.click()
    selection: PhotoSelection | None = widget.canvas.photo_selection
    assert selection is not None
    assert selection.names == ("a.png", "b.png", "d.png", "e.png")
    assert selection.original is None

    editor.filter_edit.clear()
    editor.invert_button.click()
    selection = widget.canvas.photo_selection
    assert selection is not None and selection.names == ("c.png",)

    editor.exclude_button.click()
    assert widget.canvas.photo_selection == selection

    editor.include_button.click()
    # Every photo with no imported original means no filter at all.
    assert widget.canvas.photo_selection is None
    assert not window.photo_selection_label.isVisible()


def test_excluding_shown_photo_moves_pane_to_nearest(
    window: MainWindow, qtbot: QtBot, tmp_path: Path  # noqa: F811
) -> None:
    """A pane leaves an excluded photo for the next included one, not the top."""
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    add_photos(widget, tmp_path)
    workspace: ImageWorkspace = cast(ImageWorkspace, widget.image_workspace)
    workspace.refresh_images()
    widget.load_pane_image("current", "c.png")
    widget.load_pane_image("reference", "a.png")
    editor: PhotoSelectionEditor = open_editor(window, qtbot)
    set_checked(editor, "c.png", False)
    assert widget.canvas.current_image_name == "d.png"
    assert widget.reference_canvas.current_image_name == "a.png"


def test_preview_shows_excluded_photo_without_loading_it(
    window: MainWindow, qtbot: QtBot, tmp_path: Path  # noqa: F811
) -> None:
    """Excluded photos are previewed in the pane, never in an image pane."""
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    add_photos(widget, tmp_path)
    assert widget.apply_photo_selection(plan_selection(tmp_path, ["a.png"]))
    editor: PhotoSelectionEditor = open_editor(window, qtbot)
    shown: str | None = widget.canvas.current_image_name
    editor.photo_list.setCurrentItem(row(editor, "e.png"))
    pixmap = editor.preview.pixmap()
    assert pixmap is not None and not pixmap.isNull()
    editor._open_in_pane(row(editor, "e.png"), 0)
    assert widget.canvas.current_image_name == shown


def test_save_as_from_editor(
    window: MainWindow,  # noqa: F811
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Save As writes a new file and keeps the original untouched."""
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    add_photos(widget, tmp_path)
    imported: PhotoSelection = plan_selection(tmp_path, ["b.png"])
    original_bytes: bytes = cast(Path, imported.source).read_bytes()
    assert widget.apply_photo_selection(imported)
    editor: PhotoSelectionEditor = open_editor(window, qtbot)
    set_checked(editor, "e.png", True)
    suggested: list[str] = []

    def choose(*args: Any) -> tuple[str, str]:
        """Accept the suggested name."""
        suggested.append(args[2])
        return args[2], "*.json"

    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", choose)
    window.save_photo_selection_action.trigger()
    target: Path = tmp_path / "selection-plan-ddg-edited.json"
    assert suggested == [str(target)]
    assert target.is_file()
    assert cast(Path, imported.source).read_bytes() == original_bytes
    selection: PhotoSelection | None = widget.canvas.photo_selection
    assert selection is not None and selection.source == target
    assert selection.original is imported
    assert str(target) in window.photo_selection_label.toolTip()


def test_sidebar_keeps_expanded_rows(
    window: MainWindow, qtbot: QtBot, tmp_path: Path  # noqa: F811
) -> None:
    """Selection edits keep analyst-expanded rows in the count tree."""
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    add_photos(widget, tmp_path)
    widget.point_widget.display_count_tree()
    tree: QtWidgets.QTreeView = widget.point_widget.treeView
    model = widget.point_widget.model
    names: list[str] = [model.item(i).text() for i in range(model.rowCount())]
    tree.setExpanded(model.item(names.index("e.png")).index(), True)
    editor: PhotoSelectionEditor = open_editor(window, qtbot)
    set_checked(editor, "b.png", False)
    names = [model.item(i).text() for i in range(model.rowCount())]
    assert "b.png" not in names
    assert tree.isExpanded(model.item(names.index("e.png")).index())


def test_project_reopens_with_edited_selection(
    window: MainWindow, qtbot: QtBot, tmp_path: Path  # noqa: F811
) -> None:
    """The .pnt keeps the working selection, its original, and every photo."""
    widget: CentralWidget = cast(CentralWidget, window.centralWidget())
    canvas: Canvas = widget.canvas
    add_photos(widget, tmp_path)
    canvas.points["c.png"] = {"Bird": [QtCore.QPointF(1, 1)]}
    imported: PhotoSelection = plan_selection(tmp_path, ["b.png", "d.png"])
    assert widget.apply_photo_selection(imported)
    assert canvas.dirty
    editor: PhotoSelectionEditor = open_editor(window, qtbot)
    set_checked(editor, "b.png", False)
    project: Path = tmp_path / "survey.pnt"
    assert canvas.save_points(str(project))

    (tmp_path / "e.png").unlink()
    canvas.load_points(str(project))
    selection: PhotoSelection | None = canvas.photo_selection
    assert selection is not None and selection.names == ("d.png",)
    assert selection.original == imported
    assert canvas.points["c.png"]["Bird"] == [QtCore.QPointF(1, 1)]
    assert widget.current_pane.image_combo.count() == 1
    assert not canvas.dirty
    assert editor.restore_original()
    assert canvas.photo_selection == imported
