"""Read, edit, and write photo selections shared with the Auto-DDG Cutline companion.

A selection is a filter over the project's photos. It never removes photos or
their data from the project. Filenames are the stable photo identifiers; JSON
indices are only meaningful relative to the ``photos`` list in the same file.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

# Description shown for selections changed in DotDotGoose.
EDITED_DESCRIPTION: str = "DDG-edited selection"
# Value written to ``source_application`` so files never claim companion output.
SOURCE_APPLICATION: str = "DotDotGoose"
# Companion output names that DotDotGoose must never overwrite.
PROTECTED_NAMES: frozenset[str] = frozenset(
    {"selection-plan.json", "tier2-selection.json", "run.json"}
)


@dataclass(frozen=True)
class PhotoSelection:
    """A filename-ordered subset and its source for display in DotDotGoose.

    Args:
        names: Selected original image basenames in filename order.
        source: JSON file the selection came from, or None when it was started
            from all project photos in DotDotGoose.
        description: Label distinguishing recommendations, checked inputs, and
            DotDotGoose edits.
        baseline: The imported selection this one was edited from, or None when
            the selection is unedited (or was started from all photos).
    """

    names: tuple[str, ...]
    source: Path | None
    description: str
    baseline: PhotoSelection | None = None

    @property
    def original(self) -> PhotoSelection | None:
        """Return the imported selection that Restore returns to.

        Returns:
            The baseline for an edited selection, otherwise this selection when
            it came from a file, or None when the original is all photos.
        """
        if self.baseline is not None:
            return self.baseline
        return self if self.description != EDITED_DESCRIPTION else None


def _validated_name(name: Any) -> str:
    """Return a photo basename or raise if it could address another path.

    Args:
        name: Candidate filename from external JSON.

    Returns:
        The unchanged filename.

    Raises:
        ValueError: If the value is not a plain, non-empty basename.
    """
    if (
        not isinstance(name, str)
        or not name.strip()
        or name in {".", ".."}
        or any(character in name for character in "/\\:\x00")
    ):
        raise ValueError("Selected photos must use original image filenames.")
    return name


def _validated_names(values: Iterable[Any]) -> tuple[str, ...]:
    """Validate a non-empty, duplicate-free list of photo basenames.

    Args:
        values: Candidate filenames.

    Returns:
        The names in filename order.

    Raises:
        ValueError: If any name is invalid, repeated, or the list is empty.
    """
    names: list[str] = [_validated_name(value) for value in values]
    if not names:
        raise ValueError("The JSON file does not select any photos.")
    if len(set(names)) != len(names):
        raise ValueError("The JSON file selects the same photo more than once.")
    return tuple(sorted(names))


def _read_baseline(document: dict[str, Any], path: Path) -> PhotoSelection | None:
    """Rebuild the original selection recorded in a DotDotGoose-written file.

    Args:
        document: Parsed selection document.
        path: The file being read, used to resolve a relative original path.

    Returns:
        The recorded original selection, or None when the edit started from
        all photos or the record is absent.

    Raises:
        ValueError: If a recorded original is malformed.
    """
    original: Any = document.get("original_selection")
    if original is None:
        return None
    if not isinstance(original, dict) or not isinstance(original.get("names"), list):
        raise ValueError("The original selection record is invalid.")
    source: Any = original.get("path")
    description: Any = original.get("description")
    return PhotoSelection(
        _validated_names(original["names"]),
        (path.parent / source) if isinstance(source, str) and source else None,
        description if isinstance(description, str) else "Imported selection",
    )


def read_photo_selection(path: Path) -> PhotoSelection:
    """Read a companion selection plan, refinement snapshot, or DDG edit.

    Args:
        path: Path to the selection JSON file.

    Returns:
        A normalized selection in filename order.

    Raises:
        OSError: If the file cannot be opened.
        ValueError: If the JSON or its photo selection is invalid.
    """
    with path.open(encoding="utf-8-sig") as stream:
        document: Any = json.load(stream)
    if not isinstance(document, dict):
        raise ValueError("Choose a selection-plan.json or tier2-selection.json file.")
    version: Any = document.get("schema_version", 1)
    if type(version) is not int or version != 1:
        raise ValueError("This photo selection uses an unsupported schema version.")
    photos: Any = document.get("photos")
    if not isinstance(photos, list):
        raise ValueError("The selection JSON has no photo list.")

    selected: list[Any]
    description: str
    baseline: PhotoSelection | None = None
    if "counting_set" in document:
        indices: Any = document["counting_set"]
        if not isinstance(indices, list) or any(
            type(index) is not int or not 0 <= index < len(photos) for index in indices
        ):
            raise ValueError("The counting set contains an invalid photo index.")
        selected = [photos[index] for index in indices]
        if document.get("source_application") == SOURCE_APPLICATION:
            description = EDITED_DESCRIPTION
            baseline = _read_baseline(document, path)
        elif document.get("refinement") is True:
            description = "Refined counting set"
        else:
            description = "Tier 1 recommendation"
    elif "photo_indices" in document:
        indices = document["photo_indices"]
        if (
            not isinstance(indices, list)
            or len(indices) != len(photos)
            or any(type(index) is not int or index < 0 for index in indices)
            or len(set(indices)) != len(indices)
        ):
            raise ValueError("The refinement selection has invalid photo indices.")
        # The Tier 2 indices refer to the original Tier 1 plan. This snapshot
        # already contains exactly the checked photo records in its own list.
        selected = photos
        description = "Tier 2 checked photos"
    else:
        raise ValueError("Choose a selection-plan.json or tier2-selection.json file.")

    names: tuple[str, ...] = _validated_names(
        record.get("name") if isinstance(record, dict) else None for record in selected
    )
    return PhotoSelection(names, path, description, baseline)


def edited_selection(
    names: Iterable[str], current: PhotoSelection | None
) -> PhotoSelection | None:
    """Build the working selection after an edit in DotDotGoose.

    Args:
        names: Photos that should be included.
        current: Active selection before the edit, or None for all photos.

    Returns:
        The original selection itself when the edit returns to it exactly,
        otherwise a DDG-edited selection that remembers its original.
    """
    chosen: tuple[str, ...] = tuple(sorted(set(names)))
    original: PhotoSelection | None = current.original if current else None
    if original is not None and chosen == original.names:
        return original
    return PhotoSelection(
        chosen,
        original.source if original else None,
        EDITED_DESCRIPTION,
        original,
    )


def file_sha256(path: Path) -> str | None:
    """Return a file's SHA-256 digest, or None when it cannot be read.

    Args:
        path: File to hash.

    Returns:
        The lowercase hex digest or None.
    """
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def default_save_path(selection: PhotoSelection, project_directory: str) -> Path:
    """Suggest a new file next to the original selection.

    Args:
        selection: Selection being saved.
        project_directory: Project photo folder, used without an original file.

    Returns:
        ``<original stem>-ddg-edited.json`` or a project-folder default.
    """
    original: PhotoSelection | None = selection.original
    if original is not None and original.source is not None:
        return original.source.with_name(f"{original.source.stem}-ddg-edited.json")
    return Path(project_directory) / "photo-selection-ddg-edited.json"


def check_save_target(target: Path, selection: PhotoSelection) -> None:
    """Refuse destinations that would overwrite companion output.

    Args:
        target: Proposed destination file.
        selection: Selection being saved.

    Raises:
        ValueError: If the target is the original file or a companion output.
    """
    if target.name.casefold() in PROTECTED_NAMES:
        raise ValueError(
            f"Save the edited selection under a new name, not {target.name}."
        )
    sources: list[Path] = [
        item.source
        for item in (selection, selection.original)
        if item is not None and item.source is not None
    ]
    for source in sources:
        try:
            same: bool = target.resolve() == source.resolve()
        except OSError:
            same = False
        if same:
            raise ValueError(
                "Save the edited selection under a new name so the original "
                "selection file is kept."
            )


def build_selection_document(
    selection: PhotoSelection,
    project_names: Iterable[str],
    version: str,
    target: Path,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Describe a working selection in the shared selection-plan shape.

    Args:
        selection: Working selection to save.
        project_names: Every photo in the project, included or not.
        version: DotDotGoose version for provenance.
        target: Destination file, used to store the original path relatively.
        now: Timestamp override for tests.

    Returns:
        A schema 1 document whose ``counting_set`` indexes its own ``photos``.

    Raises:
        ValueError: If the selection names photos outside the project.
    """
    inventory: list[str] = sorted(set(project_names))
    position: dict[str, int] = {name: index for index, name in enumerate(inventory)}
    missing: list[str] = [name for name in selection.names if name not in position]
    if missing:
        raise ValueError(
            "Selected photos are missing from this project:\n" + "\n".join(missing)
        )
    stamp: str = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    original: PhotoSelection | None = selection.original
    original_names: set[str] = set(original.names if original else inventory)
    included: set[str] = set(selection.names)
    original_record: dict[str, Any] | None = None
    if original is not None:
        source: Path | None = original.source
        relative: str | None = None
        if source is not None:
            # Keep the link portable when the files move together.
            relative = os.path.relpath(source, target.parent)
        original_record = {
            "path": relative,
            "sha256": file_sha256(source) if source is not None else None,
            "description": original.description,
            "names": list(original.names),
        }
    return {
        "schema_version": 1,
        "description": EDITED_DESCRIPTION,
        "source_application": SOURCE_APPLICATION,
        "source_version": version,
        "created_at": stamp,
        "selection_method": "analyst review in DotDotGoose",
        "photo_index": "Zero-based index into photos.",
        "photos": [{"name": name} for name in inventory],
        "counting_set": [position[name] for name in selection.names],
        "counting_set_source": "analyst",
        "original_selection": original_record,
        "modification_history": [
            {
                "modified_at": stamp,
                "application": f"{SOURCE_APPLICATION} {version}",
                "added": sorted(included - original_names),
                "removed": sorted(original_names - included),
            }
        ],
    }


def write_photo_selection(
    target: Path,
    selection: PhotoSelection,
    project_names: Iterable[str],
    version: str,
) -> PhotoSelection:
    """Atomically write a working selection to a new JSON file.

    Args:
        target: Destination file.
        selection: Working selection to save.
        project_names: Every photo in the project.
        version: DotDotGoose version for provenance.

    Returns:
        The saved selection, now sourced from ``target`` and keeping its original.

    Raises:
        OSError: If the file cannot be written.
        ValueError: If the target is protected or the selection is invalid.
    """
    check_save_target(target, selection)
    document: dict[str, Any] = build_selection_document(
        selection, project_names, version, target
    )
    payload: str = json.dumps(document, indent=2) + "\n"
    # Write beside the target and swap in, so a failed save never leaves a
    # truncated file behind.
    handle: int
    temporary: str
    handle, temporary = tempfile.mkstemp(
        prefix=".ddg-selection-", suffix=".json", dir=target.parent
    )
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(payload)
        os.replace(temporary, target)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    return PhotoSelection(
        selection.names, target, EDITED_DESCRIPTION, selection.original
    )


def selection_to_project(selection: PhotoSelection) -> dict[str, Any]:
    """Serialize the working selection for the ``.pnt`` project file.

    Args:
        selection: Active selection.

    Returns:
        A JSON-compatible record, including the original selection.
    """
    original: PhotoSelection | None = selection.baseline
    return {
        "names": list(selection.names),
        "source": str(selection.source) if selection.source else None,
        "description": selection.description,
        "baseline": selection_to_project(original) if original else None,
    }


def selection_from_project(record: Any) -> PhotoSelection:
    """Rebuild a working selection stored in a ``.pnt`` project file.

    Args:
        record: Value of the project's ``photo_selection`` key.

    Returns:
        The stored selection with its original.

    Raises:
        ValueError: If the record is malformed.
    """
    if not isinstance(record, dict) or not isinstance(record.get("names"), list):
        raise ValueError("The saved photo selection is invalid.")
    source: Any = record.get("source")
    description: Any = record.get("description")
    baseline: Any = record.get("baseline")
    return PhotoSelection(
        _validated_names(record["names"]),
        Path(source) if isinstance(source, str) and source else None,
        description if isinstance(description, str) else EDITED_DESCRIPTION,
        selection_from_project(baseline) if baseline is not None else None,
    )
