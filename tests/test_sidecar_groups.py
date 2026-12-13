"""Tests for SidecarGroups — sidecar groups of a listing, without widget."""

from __future__ import annotations

import pytest

from pbrenamer.ui.sidecar_groups import SidecarGroups


@pytest.fixture
def listing(tmp_path):
    for name in ("a.jpg", "a.xmp", "b.jpg", "x.xmp"):
        (tmp_path / name).write_text("x")
    return [(p.name, str(p)) for p in sorted(tmp_path.iterdir())]


def _p(listing, name):
    return next(path for n, path in listing if n == name)


class TestCompute:
    def test_not_needed(self, listing):
        groups = SidecarGroups()
        groups.compute(listing, needed=False, grouped=True)
        assert groups.listing is None
        assert groups.grouped is None
        assert groups.listed_sidecars(_p(listing, "a.jpg")) is None

    def test_needed_without_sidecar_mode(self, listing):
        groups = SidecarGroups()
        groups.compute(listing, needed=True, grouped=False)
        assert groups.listing is not None
        assert groups.grouped is None
        a, a_xmp = _p(listing, "a.jpg"), _p(listing, "a.xmp")
        assert groups.listed_sidecars(a) == [a_xmp]
        assert groups.base_of(a_xmp) == a_xmp
        assert not groups.is_follower(a_xmp)
        assert groups.followers() == {}
        assert groups.listed_orphans([p for _n, p in listing]) == set()

    def test_sidecar_mode(self, listing):
        groups = SidecarGroups()
        groups.compute(listing, needed=True, grouped=True)
        a, a_xmp, b = (_p(listing, n) for n in ("a.jpg", "a.xmp", "b.jpg"))
        assert groups.base_of(a_xmp) == a
        assert groups.is_follower(a_xmp)
        assert not groups.is_follower(a)
        assert groups.followers() == {a: [(a_xmp, "xmp")]}
        assert groups.group_of(a_xmp) == {a, a_xmp}
        assert groups.group_of(b) == {b}
        assert groups.expand([a_xmp, b]) == {a, a_xmp, b}
        listed = [p for _n, p in listing]
        assert groups.listed_orphans(listed) == {_p(listing, "x.xmp")}


class TestSidecarsMap:
    def test_from_listing(self, listing):
        groups = SidecarGroups()
        groups.compute(listing, needed=True, grouped=False)
        a, b = _p(listing, "a.jpg"), _p(listing, "b.jpg")
        assert groups.sidecars_map([a, b]) == {a: [_p(listing, "a.xmp")], b: []}

    def test_from_disk(self, listing):
        a, b = _p(listing, "a.jpg"), _p(listing, "b.jpg")
        assert SidecarGroups().sidecars_map([a, b]) == {
            a: [_p(listing, "a.xmp")],
            b: [],
        }


def test_orphans_in(listing, tmp_path):
    assert SidecarGroups.orphans_in(str(tmp_path)) == [_p(listing, "x.xmp")]


class TestSidecarModeOrder:
    def test_sidecars_follow_their_base(self, listing):
        groups = SidecarGroups()
        groups.compute(listing, needed=True, grouped=True)
        reversed_listing = list(reversed(listing))
        names = [n for n, _p in groups.grouped_order(reversed_listing)]
        assert names == ["x.xmp", "b.jpg", "a.jpg", "a.xmp"]


class TestLinkedSelection:
    @pytest.fixture
    def groups(self, listing):
        groups = SidecarGroups()
        groups.compute(listing, needed=True, grouped=True)
        return groups

    def test_plain_click_pulls_group(self, groups, listing):
        a, a_xmp, b = (_p(listing, n) for n in ("a.jpg", "a.xmp", "b.jpg"))
        assert groups.linked_selection({a_xmp}, {b}, toggling=False) == {a, a_xmp}

    def test_ctrl_click_deselects_whole_group(self, groups, listing):
        a, a_xmp, b = (_p(listing, n) for n in ("a.jpg", "a.xmp", "b.jpg"))
        assert groups.linked_selection({a, b}, {a, a_xmp, b}, toggling=True) == {b}

    def test_ctrl_click_adds_whole_group(self, groups, listing):
        a, a_xmp, b = (_p(listing, n) for n in ("a.jpg", "a.xmp", "b.jpg"))
        assert groups.linked_selection({a, b}, {b}, toggling=True) == {a, a_xmp, b}
