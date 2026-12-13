"""Selections remembered for the folders already visited."""

from __future__ import annotations

import os
from collections.abc import Iterable


class SelectionMemory:
    """Folder → selected paths and current row when it was left.

    Paths and folders are normalized: the same folder may come back written
    with other separators (shortcuts)."""

    def __init__(self) -> None:
        self._remembered: dict[str, tuple[set[str], str | None]] = {}

    def __len__(self) -> int:
        return len(self._remembered)

    def store(self, folder: str, selected: set[str], current: str | None) -> None:
        """Remember *selected* and *current* for *folder*; an empty selection
        drops any previous entry instead."""
        key = os.path.normpath(folder)
        self._remembered.pop(key, None)
        if not selected:
            return
        self._remembered[key] = (
            {os.path.normpath(p) for p in selected},
            os.path.normpath(current) if current else None,
        )

    def recall(self, folder: str, listed: Iterable[str]) -> tuple[set[str], str | None]:
        """Selection and current row remembered for *folder*, limited to the
        *listed* paths; nothing when no selected file is listed."""
        remembered = self._remembered.get(os.path.normpath(folder))
        if remembered is None:
            return set(), None
        listed = list(listed)
        paths, current_path = remembered
        selected = {p for p in listed if os.path.normpath(p) in paths}
        if not selected:
            return set(), None
        current = next((p for p in listed if os.path.normpath(p) == current_path), None)
        return selected, current

    def clear(self) -> None:
        """Forget every remembered selection."""
        self._remembered.clear()
