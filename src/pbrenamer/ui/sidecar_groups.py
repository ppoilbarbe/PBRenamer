"""Which sidecar belongs to which file of the listing; no widget."""

from __future__ import annotations

import os
from collections.abc import Iterable

import pbrenamer.settings as _cfg
from pbrenamer.core import filetools, sidecar


class SidecarGroups:
    """The sidecar groups of the last listing.

    :attr:`listing` holds the groups whenever something needs them (sidecar
    column, sidecar filter, sidecar mode); :attr:`grouped` holds the same
    groups only when sidecar mode was active for that listing, where a
    sidecar follows its base file (renaming, selection, drag and drop)."""

    def __init__(self) -> None:
        self._listing: sidecar.SidecarGroupResult | None = None
        self._grouped: sidecar.SidecarGroupResult | None = None

    @property
    def listing(self) -> sidecar.SidecarGroupResult | None:
        """Groups of the last listing, None when they were not computed."""
        return self._listing

    @property
    def grouped(self) -> sidecar.SidecarGroupResult | None:
        """Groups of the last listing in sidecar mode, else None."""
        return self._grouped

    def compute(
        self, entries: list[tuple[str, str]], needed: bool, grouped: bool
    ) -> None:
        """Group the listed *entries* when *needed*; *grouped* says whether
        sidecar mode is active."""
        if not needed:
            self._listing = self._grouped = None
            return
        self._listing = sidecar.build_sidecar_groups(entries, _cfg.get_sidecar_config())
        self._grouped = self._listing if grouped else None

    def followers(self) -> dict[str, list[tuple[str, str]]]:
        """Map each base path to the (path, suffix) of the sidecars that
        follow its new name; empty outside sidecar mode."""
        if self._grouped is None:
            return {}
        return sidecar.followers(self._grouped)

    def is_follower(self, path: str) -> bool:
        """True when *path* is a sidecar grouped with its base file (sidecar
        mode active): keyboard navigation skips it."""
        return self._grouped is not None and path in self._grouped.sidecar_of

    def listed_sidecars(self, path: str) -> list[str] | None:
        """Sidecars of the listed file *path* (empty if none), from the
        listing's groups; None when they are not computed."""
        if self._listing is None:
            return None
        return list(self._listing.groups.get(path, []))

    def sidecars_map(self, paths: list[str]) -> dict[str, list[str]]:
        """Sidecars of each file of *paths*: from the listing's groups when
        computed, else read from the disk."""
        if self._listing is not None:
            return {p: self.listed_sidecars(p) for p in paths}
        found = sidecar.sidecars_on_disk(paths, _cfg.get_sidecar_config())
        return {p: found.get(p, []) for p in paths}

    @staticmethod
    def orphans_in(folder: str) -> list[str]:
        """Sidecar files of *folder* that have no base file."""
        entries = filetools.get_file_listing(folder, 0)
        config = _cfg.get_sidecar_config()
        groups = sidecar.build_sidecar_groups(entries, config)
        return sidecar.orphan_sidecars(entries, groups, config)

    def listed_orphans(self, listed: Iterable[str]) -> set[str]:
        """Files of *listed* named like a sidecar that sidecar mode attached
        to no base file (empty outside sidecar mode)."""
        if self._grouped is None:
            return set()
        entries = [(os.path.basename(p), p) for p in listed]
        config = _cfg.get_sidecar_config()
        return set(sidecar.orphan_sidecars(entries, self._grouped, config))

    def base_of(self, path: str) -> str:
        """Base file of *path* when it is a sidecar in sidecar mode, else
        *path* itself."""
        if self._grouped is None:
            return path
        return self._grouped.sidecar_of.get(path, path)

    def group_of(self, path: str) -> set[str]:
        """Return {base, *sidecars} for the group *path* belongs to, or
        {path} if it belongs to no group (sidecar mode active)."""
        base = self._grouped.sidecar_of.get(path, path)
        return {base, *self._grouped.groups.get(base, [])}

    def expand(self, paths: Iterable[str]) -> set[str]:
        """*paths* plus every member of the sidecar groups they belong to."""
        expanded: set[str] = set()
        for path in paths:
            expanded |= self.group_of(path)
        return expanded

    def grouped_order(self, entries: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Sidecar mode: put each base file's sidecars right after it, sorted
        by name (hence by suffix); only the other entries keep the sort order
        of the listing."""
        result = self._grouped
        by_path = {path: (name, path) for name, path in entries}
        ordered: list[tuple[str, str]] = []
        for name, path in entries:
            if path in result.sidecar_of:
                continue
            ordered.append((name, path))
            sidecars = sorted(
                (p for p in result.groups.get(path, ()) if p in by_path),
                key=lambda p: os.path.basename(p),
            )
            ordered.extend(by_path[p] for p in sidecars)
        return ordered

    def linked_selection(
        self, new_selected: set[str], previous: set[str], toggling: bool
    ) -> set[str]:
        """The selection that keeps whole sidecar groups selected/deselected
        together, after Qt changed it from *previous* to *new_selected*.

        A plain click (no modifier) or Shift range-select *replaces* the
        whole selection with whatever Qt just computed — it is never a
        per-item toggle, even when the click lands on a file that was
        already selected as part of a group (re-clicking any member of an
        already-selected group must keep the whole group selected, just
        like re-clicking a lone, ungrouped file leaves it selected). In
        that case every newly selected file simply pulls its whole group
        in, with no reference to what was selected before.

        Only a genuine Ctrl+click (*toggling*) is a toggle of a single item
        against the existing selection. There, comparing against the
        selection left by the previous call (*previous*) is required:
        every newly *deselected* file pushes its whole group back out,
        even though other members of that group are still individually
        selected. Without tracking what changed, a Ctrl+click meant to
        deselect one member of an already-fully-selected group would be
        immediately undone: the remaining selected siblings would still
        resolve to the same group and re-select it whole.
        """
        if not toggling:
            return self.expand(new_selected)
        to_select = set(new_selected)
        for path in previous - new_selected:
            to_select -= self.group_of(path)
        return to_select | self.expand(new_selected - previous)
