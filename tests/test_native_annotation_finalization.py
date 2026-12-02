"""Regression tests for native-annotation v1 user-facing behavior."""

from __future__ import annotations

from typing import Any

from ddg.main_window import MainWindow
from ddg.shortcuts_window import KEYBOARD, MOUSE


def test_count_mode_status_uses_generic_point_wording(qtbot: Any) -> None:
    """Count Points states its name, and the reference uses generic point wording.

    Args:
        qtbot: Qt interaction fixture.
    """
    window: MainWindow = MainWindow()
    qtbot.addWidget(window)
    window.workspace_controls.refresh()

    message: str = window.statusBar().currentMessage()
    assert message.startswith("Count Points")
    assert "bird" not in message.lower()

    reference: str = " ".join(" ".join(row) for row in KEYBOARD + MOUSE)
    assert "Select points or items in a rectangle" in reference
    assert "C (hold) + drag" in reference
    assert "Z (hold) + drag" in reference
    assert "X (hold) + drag" in reference
    assert "bird" not in reference.lower()
