"""Tests for the headless CLI mode (--search / --saved activates no-GUI renaming)."""

import argparse
import sys

import pytest

import pbrenamer.__main__ as _main_mod
import pbrenamer.settings as _settings
from pbrenamer import profiles
from pbrenamer.__main__ import (
    _apply_sidecar_grouping,
    _build_parser,
    _detect_conflicts,
    _headless_run,
    _plan,
    _resolve_ns,
    _resolve_selection,
    _rule,
)
from pbrenamer.core import planner

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _ns(**kwargs) -> argparse.Namespace:
    """Build a Namespace with resolved headless defaults, overridable via kwargs."""
    defaults = dict(
        search="",
        replace="",
        mode="pattern",
        list="files",
        recurse=False,
        ext_mode="keep",
        sidecar_mode=False,
        filter_glob=None,
        sep="none",
        accent=False,
        dup=False,
        case="none",
        confirm=False,
        dry_run=False,
        select=None,
        directory=None,
        log_level=None,
        saved=None,
        schema=None,
        dest=None,
        fill_gaps=False,
        renumber=False,
        video_marker=None,
        video_marker_pos=None,
        event="",
    )
    defaults.update(kwargs)
    return argparse.Namespace(**defaults)


def _make_files(root, *names: str) -> list[str]:
    """Touch *names* under *root* and return their full paths."""
    paths = []
    for name in names:
        p = root / name
        p.touch()
        paths.append(str(p))
    return paths


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


class TestParser:
    def test_search_default_is_none(self):
        ns = _build_parser().parse_args([])
        assert ns.search is None

    def test_search_short_flag(self):
        ns = _build_parser().parse_args(["-s", "foo"])
        assert ns.search == "foo"

    def test_saved_default_is_none(self):
        ns = _build_parser().parse_args([])
        assert ns.saved is None

    def test_saved_flag(self):
        ns = _build_parser().parse_args(["--saved", "mypreset"])
        assert ns.saved == "mypreset"

    def test_replace_short_flag(self):
        ns = _build_parser().parse_args(["-s", "x", "-r", "y"])
        assert ns.replace == "y"

    def test_replace_raw_default_is_none(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.replace is None

    def test_mode_raw_default_is_none(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.mode is None

    def test_mode_regex(self):
        ns = _build_parser().parse_args(["-s", "x", "--mode", "regex"])
        assert ns.mode == "regex"

    def test_mode_plain(self):
        ns = _build_parser().parse_args(["-s", "x", "--mode", "plain"])
        assert ns.mode == "plain"

    def test_list_default_files(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.list == "files"

    def test_list_dirs(self):
        ns = _build_parser().parse_args(["-s", "x", "--list", "dirs"])
        assert ns.list == "dirs"

    def test_recurse_default_false(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.recurse is False

    def test_recurse_flag(self):
        ns = _build_parser().parse_args(["-s", "x", "--recurse"])
        assert ns.recurse is True

    def test_no_recurse_flag(self):
        ns = _build_parser().parse_args(["-s", "x", "--no-recurse"])
        assert ns.recurse is False

    def test_ext_mode_raw_default_is_none(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.ext_mode is None

    @pytest.mark.parametrize("mode", ["keep", "lower", "upper", "normalize", "modify"])
    def test_ext_mode_flag(self, mode):
        ns = _build_parser().parse_args(["-s", "x", "--ext-mode", mode])
        assert ns.ext_mode == mode

    def test_ext_mode_invalid_choice_rejected(self):
        with pytest.raises(SystemExit):
            _build_parser().parse_args(["-s", "x", "--ext-mode", "bogus"])

    def test_sidecar_mode_raw_default_is_none(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.sidecar_mode is None

    def test_sidecar_mode_flag(self):
        ns = _build_parser().parse_args(["-s", "x", "--sidecar-mode"])
        assert ns.sidecar_mode is True

    def test_no_sidecar_mode_flag(self):
        ns = _build_parser().parse_args(["-s", "x", "--no-sidecar-mode"])
        assert ns.sidecar_mode is False

    def test_filter_default_none(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.filter_glob is None

    def test_filter_value(self):
        ns = _build_parser().parse_args(["-s", "x", "--filter", "*.jpg"])
        assert ns.filter_glob == "*.jpg"

    def test_accent_raw_default_is_none(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.accent is None

    def test_accent_flag(self):
        ns = _build_parser().parse_args(["-s", "x", "--accent"])
        assert ns.accent is True

    def test_dup_raw_default_is_none(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.dup is None

    def test_dup_flag(self):
        ns = _build_parser().parse_args(["-s", "x", "--dup"])
        assert ns.dup is True

    def test_sep_raw_default_is_none(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.sep is None

    @pytest.mark.parametrize(
        "value",
        [
            "none",
            "space-underscore",
            "underscore-space",
            "space-dot",
            "dot-space",
            "space-dash",
            "dash-space",
        ],
    )
    def test_sep_values(self, value):
        ns = _build_parser().parse_args(["-s", "x", "--sep", value])
        assert ns.sep == value

    def test_sep_invalid_rejected(self):
        with pytest.raises(SystemExit):
            _build_parser().parse_args(["-s", "x", "--sep", "camel"])

    def test_case_raw_default_is_none(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.case is None

    @pytest.mark.parametrize("value", ["none", "upper", "lower", "capitalize", "title"])
    def test_case_values(self, value):
        ns = _build_parser().parse_args(["-s", "x", "--case", value])
        assert ns.case == value

    def test_confirm_default_false(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.confirm is False

    def test_confirm_flag(self):
        ns = _build_parser().parse_args(["-s", "x", "--confirm"])
        assert ns.confirm is True

    def test_dry_run_default_false(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.dry_run is False

    def test_dry_run_flag(self):
        ns = _build_parser().parse_args(["-s", "x", "--dry-run"])
        assert ns.dry_run is True

    def test_no_dry_run_flag(self):
        ns = _build_parser().parse_args(["-s", "x", "--no-dry-run"])
        assert ns.dry_run is False

    def test_select_default_none(self):
        ns = _build_parser().parse_args(["-s", "x"])
        assert ns.select is None

    def test_select_flag_appends(self):
        ns = _build_parser().parse_args(
            ["-s", "x", "--select", "a.jpg", "--select", "b.jpg"]
        )
        assert ns.select == ["a.jpg", "b.jpg"]

    def test_mode_invalid_rejected(self):
        with pytest.raises(SystemExit):
            _build_parser().parse_args(["-s", "x", "--mode", "wildcard"])

    def test_case_invalid_rejected(self):
        with pytest.raises(SystemExit):
            _build_parser().parse_args(["-s", "x", "--case", "camelcase"])

    def test_config_dir_default_is_none(self):
        ns = _build_parser().parse_args([])
        assert ns.config_dir is None

    def test_config_dir_flag(self, tmp_path):
        ns = _build_parser().parse_args(["--config-dir", str(tmp_path)])
        assert ns.config_dir == str(tmp_path)

    def test_config_dir_applies_to_settings(self, tmp_path, monkeypatch):
        monkeypatch.setattr(
            sys, "argv", ["pbrenamer", "--config-dir", str(tmp_path), "-s", "x"]
        )
        monkeypatch.setattr(_main_mod, "_headless_run", lambda ns: None)
        _main_mod.main()
        assert _settings._dirs.config_home == tmp_path


# ---------------------------------------------------------------------------
# _apply_postproc
# ---------------------------------------------------------------------------


def _apply_postproc(name, path, *, sep="none", accent, dup, case):
    """Post-process *name* with the rule built from the CLI options."""
    rule = _rule(_ns(sep=sep, accent=accent, dup=dup, case=case))
    return planner.apply_postproc(name, path, rule)


class TestApplyPostproc:
    def _path(self, name: str) -> str:
        return f"/fake/{name}"

    def test_no_ops_returns_unchanged(self):
        result = _apply_postproc(
            "hello", self._path("hello"), accent=False, dup=False, case="none"
        )
        assert result == "hello"

    def test_accent_strips_diacritics(self):
        result = _apply_postproc(
            "café", self._path("café"), accent=True, dup=False, case="none"
        )
        assert result == "cafe"

    def test_dup_collapses_separators(self):
        result = _apply_postproc(
            "foo--bar", self._path("foo--bar"), accent=False, dup=True, case="none"
        )
        assert result == "foo-bar"

    def test_case_upper(self):
        result = _apply_postproc(
            "hello", self._path("hello"), accent=False, dup=False, case="upper"
        )
        assert result == "HELLO"

    def test_case_lower(self):
        result = _apply_postproc(
            "HELLO", self._path("HELLO"), accent=False, dup=False, case="lower"
        )
        assert result == "hello"

    def test_case_capitalize(self):
        result = _apply_postproc(
            "hello world", self._path("x"), accent=False, dup=False, case="capitalize"
        )
        assert result == "Hello world"

    def test_case_title(self):
        result = _apply_postproc(
            "hello world", self._path("x"), accent=False, dup=False, case="title"
        )
        assert result == "Hello World"

    def test_all_ops_combined(self):
        # accent → dup → case; "café--lait" → "cafe-lait" → "Cafe-lait"
        result = _apply_postproc(
            "café--lait", self._path("x"), accent=True, dup=True, case="capitalize"
        )
        assert result == "Cafe-lait"

    def test_sep_space_to_underscore(self):
        result = _apply_postproc(
            "hello world",
            self._path("x"),
            sep="space-underscore",
            accent=False,
            dup=False,
            case="none",
        )
        assert result == "hello_world"

    def test_sep_space_to_dash(self):
        result = _apply_postproc(
            "hello world",
            self._path("x"),
            sep="space-dash",
            accent=False,
            dup=False,
            case="none",
        )
        assert result == "hello-world"

    def test_sep_none_unchanged(self):
        result = _apply_postproc(
            "hello world",
            self._path("x"),
            sep="none",
            accent=False,
            dup=False,
            case="none",
        )
        assert result == "hello world"


# ---------------------------------------------------------------------------
# _resolve_ns
# ---------------------------------------------------------------------------


class TestResolveNs:
    def _raw_ns(self, **kwargs) -> argparse.Namespace:
        """Namespace with None for unset save-overridable fields."""
        defaults = dict(
            search=None,
            saved=None,
            replace=None,
            mode=None,
            list="files",
            recurse=False,
            ext_mode=None,
            sidecar_mode=None,
            filter_glob=None,
            sep=None,
            accent=None,
            dup=None,
            case=None,
            confirm=False,
            directory=None,
            log_level=None,
            schema=None,
            dest=None,
            fill_gaps=False,
            renumber=False,
            video_marker=None,
            video_marker_pos=None,
            event=None,
        )
        defaults.update(kwargs)
        return argparse.Namespace(**defaults)

    def test_event(self):
        ns = self._raw_ns(search="foo")
        _resolve_ns(ns)
        assert ns.event == ""
        ns = self._raw_ns(search="foo", event="Sarah birthday")
        _resolve_ns(ns)
        assert ns.event == "Sarah birthday"

    @pytest.mark.parametrize("event", ["a/b", "a\\b"])
    def test_event_with_separator_exits(self, event, capsys):
        with pytest.raises(SystemExit):
            _resolve_ns(self._raw_ns(search="foo", event=event))
        assert "directory separator" in capsys.readouterr().err

    def test_event_refused_with_schema(self, tmp_path):
        ns = self._raw_ns(schema="A,#", dest=str(tmp_path), event="x")
        with pytest.raises(SystemExit):
            _resolve_ns(ns)

    def test_search_sets_hardcoded_defaults(self):
        ns = self._raw_ns(search="foo")
        _resolve_ns(ns)
        assert ns.replace == ""
        assert ns.mode == "pattern"
        assert ns.sep == "none"
        assert ns.accent is False
        assert ns.dup is False
        assert ns.case == "none"
        assert ns.ext_mode == "keep"

    def test_explicit_cli_flags_preserved(self):
        ns = self._raw_ns(
            search="foo", replace="bar", mode="regex", ext_mode="modify", accent=True
        )
        _resolve_ns(ns)
        assert ns.replace == "bar"
        assert ns.mode == "regex"
        assert ns.ext_mode == "modify"
        assert ns.accent is True

    def test_no_search_no_saved_exits(self):
        ns = self._raw_ns()
        with pytest.raises(SystemExit):
            _resolve_ns(ns)

    def _make_presets(self, tmp_path, saves: dict):
        from pbrenamer.ui.presets import PatternPresets

        p = PatternPresets(tmp_path / "patterns")
        for name, cfg in saves.items():
            p.set_save(name, cfg)
        return p

    def test_saved_not_found_exits(self, tmp_path, monkeypatch):
        from pbrenamer.ui import presets as _presets

        empty = self._make_presets(tmp_path, {})
        monkeypatch.setattr(_presets, "PatternPresets", lambda: empty)
        ns = self._raw_ns(saved="ghost")
        with pytest.raises(SystemExit):
            _resolve_ns(ns)

    def test_saved_loads_config(self, tmp_path, monkeypatch):
        from pbrenamer.ui import presets as _presets

        p = self._make_presets(
            tmp_path,
            {
                "mypreset": {
                    "search_pattern": "{X}",
                    "search_mode": "pattern",
                    "replace_pattern": "{1}",
                    "separator": 1,  # space-underscore
                    "remove_accents": True,
                    "remove_duplicates": False,
                    "case": 2,  # lowercase
                    "keep_extension": False,  # legacy bool, migrated to "modify"
                }
            },
        )
        monkeypatch.setattr(_presets, "PatternPresets", lambda: p)
        ns = self._raw_ns(saved="mypreset")
        _resolve_ns(ns)
        assert ns.search == "{X}"
        assert ns.mode == "pattern"
        assert ns.replace == "{1}"
        assert ns.sep == "space-underscore"
        assert ns.accent is True
        assert ns.dup is False
        assert ns.case == "lower"
        assert ns.ext_mode == "modify"

    def test_saved_loads_extension_mode(self, tmp_path, monkeypatch):
        from pbrenamer.ui import presets as _presets

        p = self._make_presets(
            tmp_path,
            {
                "mypreset": {
                    "search_pattern": "{X}",
                    "extension_mode": "normalize",
                }
            },
        )
        monkeypatch.setattr(_presets, "PatternPresets", lambda: p)
        ns = self._raw_ns(saved="mypreset")
        _resolve_ns(ns)
        assert ns.ext_mode == "normalize"

    def test_saved_loads_sidecar_mode(self, tmp_path, monkeypatch):
        from pbrenamer.ui import presets as _presets

        p = self._make_presets(
            tmp_path,
            {"mypreset": {"search_pattern": "{X}", "sidecar_mode": True}},
        )
        monkeypatch.setattr(_presets, "PatternPresets", lambda: p)
        ns = self._raw_ns(saved="mypreset")
        _resolve_ns(ns)
        assert ns.sidecar_mode is True

    def test_sidecar_mode_defaults_to_false(self):
        ns = self._raw_ns(search="foo")
        _resolve_ns(ns)
        assert ns.sidecar_mode is False

    @pytest.mark.parametrize("mode", ["keep", "lower", "upper", "normalize", "modify"])
    def test_sidecar_mode_allowed_with_any_ext_mode(self, mode):
        ns = self._raw_ns(search="foo", ext_mode=mode, sidecar_mode=True)
        _resolve_ns(ns)
        assert ns.sidecar_mode is True

    def test_cli_overrides_saved_field(self, tmp_path, monkeypatch):
        from pbrenamer.ui import presets as _presets

        p = self._make_presets(
            tmp_path,
            {
                "p": {
                    "search_pattern": "original",
                    "replace_pattern": "from_save",
                    "case": 1,
                }
            },
        )
        monkeypatch.setattr(_presets, "PatternPresets", lambda: p)
        # --replace overrides the save's replace_pattern; --case overrides case
        ns = self._raw_ns(saved="p", replace="from_cli", case="upper")
        _resolve_ns(ns)
        assert ns.search == "original"
        assert ns.replace == "from_cli"
        assert ns.case == "upper"

    def test_saved_case_insensitive_reaches_the_rule(self, tmp_path, monkeypatch):
        from pbrenamer.ui import presets as _presets

        p = self._make_presets(
            tmp_path,
            {"p": {"search_pattern": "photo", "case_insensitive": True}},
        )
        monkeypatch.setattr(_presets, "PatternPresets", lambda: p)
        ns = self._raw_ns(saved="p")
        _resolve_ns(ns)
        assert ns.case_insensitive is True
        assert _rule(ns).case_insensitive is True

    def test_saved_case_insensitive_renames(self, tmp_path, monkeypatch, capsys):
        from pbrenamer.ui import presets as _presets

        p = self._make_presets(
            tmp_path,
            {
                "p": {
                    "search_pattern": "photo",
                    "search_mode": "plain",
                    "case_insensitive": True,
                    "replace_pattern": "img",
                }
            },
        )
        monkeypatch.setattr(_presets, "PatternPresets", lambda: p)
        folder = tmp_path / "files"
        folder.mkdir()
        (folder / "Photo.jpg").touch()
        ns = self._raw_ns(saved="p", directory=str(folder), dry_run=True, select=None)
        _resolve_ns(ns)
        _headless_run(ns)
        assert "img.jpg" in capsys.readouterr().out

    def test_search_flag_is_case_sensitive(self):
        ns = self._raw_ns(search="foo")
        _resolve_ns(ns)
        assert _rule(ns).case_insensitive is False

    def test_saved_filter_restricts_listing(self, tmp_path, monkeypatch):
        from pbrenamer.ui import presets as _presets

        p = self._make_presets(
            tmp_path, {"p": {"search_pattern": "x", "filter": "*.jpg"}}
        )
        monkeypatch.setattr(_presets, "PatternPresets", lambda: p)
        ns = self._raw_ns(saved="p")
        _resolve_ns(ns)
        assert ns.filter_glob == "*.jpg"
        ns = self._raw_ns(saved="p", filter_glob="*.png")
        _resolve_ns(ns)
        assert ns.filter_glob == "*.png"

    def test_damaged_save_falls_back_to_defaults(self, tmp_path, monkeypatch):
        from pbrenamer.ui import presets as _presets

        p = self._make_presets(
            tmp_path,
            {"p": {"search_pattern": "x", "separator": "x", "case": None}},
        )
        monkeypatch.setattr(_presets, "PatternPresets", lambda: p)
        ns = self._raw_ns(saved="p")
        _resolve_ns(ns)
        assert ns.sep == "none"
        assert ns.case == "none"

    def test_out_of_range_index_means_none(self, tmp_path, monkeypatch):
        from pbrenamer.ui import presets as _presets

        p = self._make_presets(
            tmp_path, {"p": {"search_pattern": "x", "separator": 99, "case": -1}}
        )
        monkeypatch.setattr(_presets, "PatternPresets", lambda: p)
        ns = self._raw_ns(saved="p")
        _resolve_ns(ns)
        assert ns.sep == "none"
        assert ns.case == "none"

    def test_saved_search_can_be_overridden_by_search_flag(self, tmp_path, monkeypatch):
        from pbrenamer.ui import presets as _presets

        p = self._make_presets(tmp_path, {"p": {"search_pattern": "from_save"}})
        monkeypatch.setattr(_presets, "PatternPresets", lambda: p)
        ns = self._raw_ns(saved="p", search="from_cli")
        _resolve_ns(ns)
        assert ns.search == "from_cli"


# ---------------------------------------------------------------------------
# _plan
# ---------------------------------------------------------------------------


class TestPlan:
    def test_plain_rename(self, tmp_path):
        _make_files(tmp_path, "foo_bar.txt", "baz_qux.txt")
        entries = [(f, str(tmp_path / f)) for f in ["foo_bar.txt", "baz_qux.txt"]]
        ns = _ns(search="_", replace="-", mode="plain")
        result = _plan(entries, ns)
        names = {orig: new for _, orig, new in result}
        assert names["foo_bar.txt"] == "foo-bar.txt"
        assert names["baz_qux.txt"] == "baz-qux.txt"

    def test_regex_rename(self, tmp_path):
        # Capture groups are referenced as {1}, {2}… in the replacement syntax
        _make_files(tmp_path, "img001.jpg", "img002.jpg")
        entries = [(f, str(tmp_path / f)) for f in ["img001.jpg", "img002.jpg"]]
        ns = _ns(search=r"img(\d+)", replace="photo_{1}", mode="regex")
        result = _plan(entries, ns)
        names = {orig: new for _, orig, new in result}
        assert names["img001.jpg"] == "photo_001.jpg"
        assert names["img002.jpg"] == "photo_002.jpg"

    def test_pattern_counter(self, tmp_path):
        # {L} captures letters in the search; {1} back-references the capture,
        # {num} inserts the per-batch file counter (1-based)
        _make_files(tmp_path, "alpha.txt", "beta.txt")
        entries = [(f, str(tmp_path / f)) for f in ["alpha.txt", "beta.txt"]]
        ns = _ns(search="{L}", replace="{1}_{num}", mode="pattern")
        result = _plan(entries, ns)
        names = {orig: new for _, orig, new in result}
        assert names["alpha.txt"] == "alpha_1.txt"
        assert names["beta.txt"] == "beta_2.txt"

    def test_no_match_returns_none(self, tmp_path):
        _make_files(tmp_path, "hello.txt")
        entries = [("hello.txt", str(tmp_path / "hello.txt"))]
        ns = _ns(search="xyz", replace="abc", mode="plain")
        result = _plan(entries, ns)
        assert result[0][2] is None

    def test_keep_ext_preserves_extension(self, tmp_path):
        _make_files(tmp_path, "my_file.txt")
        entries = [("my_file.txt", str(tmp_path / "my_file.txt"))]
        ns = _ns(search="_", replace="-", mode="plain", ext_mode="keep")
        result = _plan(entries, ns)
        assert result[0][2] == "my-file.txt"

    def test_modify_mode_includes_extension_in_search(self, tmp_path):
        # With ext_mode="modify" the full filename (incl. extension) is the
        # stem, so a search that touches the extension part works too.
        _make_files(tmp_path, "report.docx")
        entries = [("report.docx", str(tmp_path / "report.docx"))]
        ns = _ns(search=".docx", replace=".txt", mode="plain", ext_mode="modify")
        result = _plan(entries, ns)
        assert result[0][2] == "report.txt"

    def test_lower_mode_lowercases_extension(self, tmp_path):
        _make_files(tmp_path, "my_file.TXT")
        entries = [("my_file.TXT", str(tmp_path / "my_file.TXT"))]
        ns = _ns(search="_", replace="-", mode="plain", ext_mode="lower")
        result = _plan(entries, ns)
        assert result[0][2] == "my-file.txt"

    def test_upper_mode_uppercases_extension(self, tmp_path):
        _make_files(tmp_path, "my_file.txt")
        entries = [("my_file.txt", str(tmp_path / "my_file.txt"))]
        ns = _ns(search="_", replace="-", mode="plain", ext_mode="upper")
        result = _plan(entries, ns)
        assert result[0][2] == "my-file.TXT"

    def test_normalize_mode_maps_extension_via_table(self, tmp_path, monkeypatch):
        _make_files(tmp_path, "my_file.jpeg")
        entries = [("my_file.jpeg", str(tmp_path / "my_file.jpeg"))]
        monkeypatch.setattr(
            _settings, "get_extension_normalization_map", lambda: {"jpeg": "jpg"}
        )
        ns = _ns(search="_", replace="-", mode="plain", ext_mode="normalize")
        result = _plan(entries, ns)
        assert result[0][2] == "my-file.jpg"

    def test_normalize_mode_unmapped_extension_unchanged(self, tmp_path, monkeypatch):
        _make_files(tmp_path, "my_file.png")
        entries = [("my_file.png", str(tmp_path / "my_file.png"))]
        monkeypatch.setattr(
            _settings, "get_extension_normalization_map", lambda: {"jpeg": "jpg"}
        )
        ns = _ns(search="_", replace="-", mode="plain", ext_mode="normalize")
        result = _plan(entries, ns)
        assert result[0][2] == "my-file.png"

    def test_event(self, tmp_path):
        _make_files(tmp_path, "IMG_1.jpg")
        entries = [("IMG_1.jpg", str(tmp_path / "IMG_1.jpg"))]
        ns = _ns(search="IMG_{#}", replace="{event} {1}", event="Sarah birthday")
        assert _plan(entries, ns)[0][2] == "Sarah birthday 1.jpg"

    def test_normalize_mode_uses_configured_case(self, tmp_path):
        _make_files(tmp_path, "a_1.jpeg", "b_2.png")
        entries = [(n, str(tmp_path / n)) for n in ("a_1.jpeg", "b_2.png")]
        _settings.set_extension_normalization([("jpeg", "jpg")])
        _settings.set_extension_normalization_case("upper")
        ns = _ns(search="_", replace="-", mode="plain", ext_mode="normalize")
        assert [r[2] for r in _plan(entries, ns)] == ["a-1.JPG", "b-2.PNG"]

    def test_postproc_applied(self, tmp_path):
        _make_files(tmp_path, "café.txt")
        entries = [("café.txt", str(tmp_path / "café.txt"))]
        ns = _ns(search="café", replace="cafe", mode="plain", accent=True, case="upper")
        result = _plan(entries, ns)
        assert result[0][2] == "CAFE.txt"

    def test_invalid_replacement_syntax_exits(self, tmp_path):
        _make_files(tmp_path, "a.txt")
        entries = [("a.txt", str(tmp_path / "a.txt"))]
        ns = _ns(search="a", replace="{unclosed", mode="pattern")
        with pytest.raises(SystemExit):
            _plan(entries, ns)

    def test_newnum_assigns_sequential_numbers(self, tmp_path):
        _make_files(tmp_path, "alpha.txt", "beta.txt")
        entries = [
            ("alpha.txt", str(tmp_path / "alpha.txt")),
            ("beta.txt", str(tmp_path / "beta.txt")),
        ]
        ns = _ns(search="{L}", replace="{newnum}", mode="pattern")
        result = _plan(entries, ns)
        names = {orig: new for _, orig, new in result}
        assert names["alpha.txt"] == "1.txt"
        assert names["beta.txt"] == "2.txt"

    def test_field_resolution_error_yields_no_new_name(self, tmp_path):
        # {im:artist} cannot be resolved for a plain text file → new_name stays None
        _make_files(tmp_path, "doc.txt")
        entries = [("doc.txt", str(tmp_path / "doc.txt"))]
        ns = _ns(search="{L}", replace="{im:artist}", mode="pattern")
        result = _plan(entries, ns)
        assert result[0][2] is None

    def test_newnum_with_valid_integer_start(self, tmp_path):
        # {newnum::5} → seg.default="5" → start=5
        _make_files(tmp_path, "a.txt", "b.txt")
        entries = [
            ("a.txt", str(tmp_path / "a.txt")),
            ("b.txt", str(tmp_path / "b.txt")),
        ]
        ns = _ns(search="{L}", replace="{newnum::5}", mode="pattern")
        result = _plan(entries, ns)
        names = {orig: new for _, orig, new in result}
        assert names["a.txt"] == "5.txt"
        assert names["b.txt"] == "6.txt"

    def test_newnum_with_non_integer_start_falls_back_to_one(self, tmp_path):
        # {newnum::abc} → int("abc") raises ValueError → start stays 1
        _make_files(tmp_path, "a.txt")
        entries = [("a.txt", str(tmp_path / "a.txt"))]
        ns = _ns(search="{L}", replace="{newnum::abc}", mode="pattern")
        result = _plan(entries, ns)
        assert result[0][2] == "1.txt"

    def test_newnum_no_match_yields_no_new_name(self, tmp_path):
        # {D} matches digit sequences; "abc" has none → raw=None inside newnum loop
        _make_files(tmp_path, "abc.txt")
        entries = [("abc.txt", str(tmp_path / "abc.txt"))]
        ns = _ns(search="{D}", replace="{newnum}", mode="pattern")
        result = _plan(entries, ns)
        assert result[0][2] is None

    def test_newnum_field_error_in_loop_yields_no_new_name(self, tmp_path):
        # {im:artist} inside newnum template → FieldResolutionError in the while loop
        _make_files(tmp_path, "doc.txt")
        entries = [("doc.txt", str(tmp_path / "doc.txt"))]
        ns = _ns(search="{L}", replace="{newnum}_{im:artist}", mode="pattern")
        result = _plan(entries, ns)
        assert result[0][2] is None

    def test_newnum_collision_increments_counter(self, tmp_path):
        # "1.txt" already exists → first candidate blocked → k+=1 → assigned "2.txt"
        _make_files(tmp_path, "abc.txt")
        (tmp_path / "1.txt").write_text("existing")
        entries = [("abc.txt", str(tmp_path / "abc.txt"))]
        ns = _ns(search="{L}", replace="{newnum}", mode="pattern")
        result = _plan(entries, ns)
        assert result[0][2] == "2.txt"


# ---------------------------------------------------------------------------
# _apply_sidecar_grouping
# ---------------------------------------------------------------------------


class TestApplySidecarGrouping:
    def test_sidecar_follows_base_new_stem(self, tmp_path):
        _make_files(tmp_path, "img.jpg", "img.xmp")
        entries = [
            ("img.jpg", str(tmp_path / "img.jpg")),
            ("img.xmp", str(tmp_path / "img.xmp")),
        ]
        ns = _ns(search="img", replace="photo", mode="plain", sidecar_mode=True)
        plan = _apply_sidecar_grouping(_plan(entries, ns), entries)
        names = {name: new for _, name, new in plan}
        assert names["img.jpg"] == "photo.jpg"
        assert names["img.xmp"] == "photo.xmp"

    def test_sidecar_blank_when_base_has_no_new_name(self, tmp_path):
        _make_files(tmp_path, "img.jpg", "img.xmp")
        entries = [
            ("img.jpg", str(tmp_path / "img.jpg")),
            ("img.xmp", str(tmp_path / "img.xmp")),
        ]
        ns = _ns(search="nomatch", replace="x", mode="plain", sidecar_mode=True)
        plan = _apply_sidecar_grouping(_plan(entries, ns), entries)
        names = {name: new for _, name, new in plan}
        assert names["img.jpg"] is None
        assert names["img.xmp"] is None

    def test_ambiguous_group_dropped_with_warning(self, tmp_path, capsys):
        _settings.set_sidecar_suffixes("image", ["xmp", "info.json", "xml"])
        _make_files(tmp_path, "xxx.jpg", "xxx.png", "xxx.xml")
        entries = [
            ("xxx.jpg", str(tmp_path / "xxx.jpg")),
            ("xxx.png", str(tmp_path / "xxx.png")),
            ("xxx.xml", str(tmp_path / "xxx.xml")),
        ]
        ns = _ns(search="xxx", replace="yyy", mode="plain", sidecar_mode=True)
        plan = _apply_sidecar_grouping(_plan(entries, ns), entries)
        names = {name: new for _, name, new in plan}
        assert names["xxx.jpg"] is None
        assert names["xxx.png"] is None
        assert names["xxx.xml"] is None
        captured = capsys.readouterr()
        assert "warning" in captured.err
        assert "xxx.xml" in captured.err


# ---------------------------------------------------------------------------
# _detect_conflicts
# ---------------------------------------------------------------------------


class TestDetectConflicts:
    def test_no_conflict(self, tmp_path):
        a = str(tmp_path / "a.txt")
        b = str(tmp_path / "b.txt")
        plan = [(a, "a.txt", "x.txt"), (b, "b.txt", "y.txt")]
        assert _detect_conflicts(plan) == set()

    def test_duplicate_targets_are_conflicts(self, tmp_path):
        a = str(tmp_path / "a.txt")
        b = str(tmp_path / "b.txt")
        (tmp_path / "a.txt").touch()
        (tmp_path / "b.txt").touch()
        plan = [(a, "a.txt", "same.txt"), (b, "b.txt", "same.txt")]
        conflicts = _detect_conflicts(plan)
        assert conflicts == {0, 1}

    def test_existing_target_is_conflict(self, tmp_path):
        a = str(tmp_path / "a.txt")
        existing = tmp_path / "taken.txt"
        (tmp_path / "a.txt").touch()
        existing.touch()
        plan = [(a, "a.txt", "taken.txt")]
        conflicts = _detect_conflicts(plan)
        assert 0 in conflicts

    def test_rename_to_same_name_not_a_conflict(self, tmp_path):
        a = str(tmp_path / "a.txt")
        (tmp_path / "a.txt").touch()
        plan = [(a, "a.txt", "a.txt")]
        assert _detect_conflicts(plan) == set()

    def test_no_new_name_ignored(self, tmp_path):
        a = str(tmp_path / "a.txt")
        (tmp_path / "a.txt").touch()
        plan = [(a, "a.txt", None)]
        assert _detect_conflicts(plan) == set()


# ---------------------------------------------------------------------------
# _resolve_selection
# ---------------------------------------------------------------------------


class TestResolveSelection:
    def test_no_select_returns_none(self, tmp_path):
        _make_files(tmp_path, "a.txt")
        entries = [("a.txt", str(tmp_path / "a.txt"))]
        ns = _ns(select=None)
        assert _resolve_selection(entries, ns) is None

    def test_select_matches_single_file(self, tmp_path):
        a, b = _make_files(tmp_path, "a.txt", "b.txt")
        entries = [("a.txt", a), ("b.txt", b)]
        ns = _ns(select=["a.txt"])
        assert _resolve_selection(entries, ns) == {a}

    def test_select_glob_matches_multiple(self, tmp_path):
        a, b, c = _make_files(tmp_path, "a.jpg", "b.jpg", "c.png")
        entries = [("a.jpg", a), ("b.jpg", b), ("c.png", c)]
        ns = _ns(select=["*.jpg"])
        assert _resolve_selection(entries, ns) == {a, b}

    def test_select_flags_accumulate(self, tmp_path):
        a, b, c = _make_files(tmp_path, "a.txt", "b.txt", "c.txt")
        entries = [("a.txt", a), ("b.txt", b), ("c.txt", c)]
        ns = _ns(select=["a.txt", "b.txt"])
        assert _resolve_selection(entries, ns) == {a, b}

    def test_select_no_match_warns_and_returns_empty(self, tmp_path, capsys):
        a = _make_files(tmp_path, "a.txt")[0]
        entries = [("a.txt", a)]
        ns = _ns(select=["nope.txt"])
        assert _resolve_selection(entries, ns) == set()
        assert "matched no entry" in capsys.readouterr().err

    def test_select_base_expands_to_sidecar(self, tmp_path):
        jpg, xmp = _make_files(tmp_path, "img.jpg", "img.xmp")
        entries = [("img.jpg", jpg), ("img.xmp", xmp)]
        ns = _ns(select=["img.jpg"], sidecar_mode=True)
        assert _resolve_selection(entries, ns) == {jpg, xmp}

    def test_select_sidecar_expands_to_base(self, tmp_path):
        jpg, xmp = _make_files(tmp_path, "img.jpg", "img.xmp")
        entries = [("img.jpg", jpg), ("img.xmp", xmp)]
        ns = _ns(select=["img.xmp"], sidecar_mode=True)
        assert _resolve_selection(entries, ns) == {jpg, xmp}

    def test_select_no_expansion_without_sidecar_mode(self, tmp_path):
        jpg, xmp = _make_files(tmp_path, "img.jpg", "img.xmp")
        entries = [("img.jpg", jpg), ("img.xmp", xmp)]
        ns = _ns(select=["img.jpg"], sidecar_mode=False)
        assert _resolve_selection(entries, ns) == {jpg}

    def test_select_ambiguous_sidecar_selects_itself_only(self, tmp_path):
        _settings.set_sidecar_suffixes("image", ["xmp", "info.json", "xml"])
        jpg, png, xml = _make_files(tmp_path, "xxx.jpg", "xxx.png", "xxx.xml")
        entries = [("xxx.jpg", jpg), ("xxx.png", png), ("xxx.xml", xml)]
        ns = _ns(select=["xxx.xml"], sidecar_mode=True)
        assert _resolve_selection(entries, ns) == {xml}


class TestResolveSelectionStartFile:
    def test_start_file_selected_alone(self, tmp_path):
        a, b = _make_files(tmp_path, "a.txt", "b.txt")
        entries = [("a.txt", a), ("b.txt", b)]
        assert _resolve_selection(entries, _ns(), a) == {a}

    def test_unlisted_start_file_selects_nothing(self, tmp_path, capsys):
        a, b = _make_files(tmp_path, "a.txt", "b.jpg")
        entries = [("a.txt", a)]  # b.jpg filtered out
        assert _resolve_selection(entries, _ns(), b) == set()
        assert "is not listed" in capsys.readouterr().err

    def test_select_matching_start_file_keeps_it(self, tmp_path):
        a, b = _make_files(tmp_path, "a.txt", "b.txt")
        entries = [("a.txt", a), ("b.txt", b)]
        assert _resolve_selection(entries, _ns(select=["*.txt"]), a) == {a}

    def test_select_not_matching_start_file_selects_nothing(self, tmp_path, capsys):
        a, b = _make_files(tmp_path, "a.txt", "b.txt")
        entries = [("a.txt", a), ("b.txt", b)]
        assert _resolve_selection(entries, _ns(select=["b.txt"]), a) == set()
        assert "does not match" in capsys.readouterr().err

    def test_start_file_expands_to_sidecar(self, tmp_path):
        jpg, xmp, other = _make_files(tmp_path, "img.jpg", "img.xmp", "o.jpg")
        entries = [("img.jpg", jpg), ("img.xmp", xmp), ("o.jpg", other)]
        ns = _ns(sidecar_mode=True)
        assert _resolve_selection(entries, ns, xmp) == {jpg, xmp}


# ---------------------------------------------------------------------------
# _headless_run (integration)
# ---------------------------------------------------------------------------


class TestHeadlessRun:
    def test_basic_rename_no_confirm(self, tmp_path, capsys):
        _make_files(tmp_path, "foo_bar.txt", "baz_qux.txt")
        ns = _ns(search="_", replace="-", mode="plain", directory=str(tmp_path))
        _headless_run(ns)
        out = capsys.readouterr().out
        assert "foo-bar.txt" in out
        assert "baz-qux.txt" in out
        assert (tmp_path / "foo-bar.txt").exists()
        assert (tmp_path / "baz-qux.txt").exists()

    def test_no_match_prints_nothing_renamed(self, tmp_path, capsys):
        _make_files(tmp_path, "hello.txt")
        ns = _ns(search="xyz", replace="abc", mode="plain", directory=str(tmp_path))
        _headless_run(ns)
        out = capsys.readouterr().out
        assert "No files" in out

    def test_empty_directory_prints_no_entries(self, tmp_path, capsys):
        ns = _ns(search="x", replace="y", mode="plain", directory=str(tmp_path))
        _headless_run(ns)
        assert "No entries" in capsys.readouterr().out

    def test_confirm_yes_renames(self, tmp_path, capsys, monkeypatch):
        _make_files(tmp_path, "old.txt")
        monkeypatch.setattr("builtins.input", lambda _: "y")
        ns = _ns(
            search="old",
            replace="new",
            mode="plain",
            confirm=True,
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "new.txt").exists()
        assert not (tmp_path / "old.txt").exists()

    def test_confirm_no_aborts(self, tmp_path, capsys, monkeypatch):
        _make_files(tmp_path, "old.txt")
        monkeypatch.setattr("builtins.input", lambda _: "n")
        ns = _ns(
            search="old",
            replace="new",
            mode="plain",
            confirm=True,
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "old.txt").exists()
        assert not (tmp_path / "new.txt").exists()
        assert "Aborted" in capsys.readouterr().out

    def test_confirm_shows_preview_table(self, tmp_path, capsys, monkeypatch):
        _make_files(tmp_path, "foo_bar.txt")
        monkeypatch.setattr("builtins.input", lambda _: "n")
        ns = _ns(
            search="_", replace="-", mode="plain", confirm=True, directory=str(tmp_path)
        )
        _headless_run(ns)
        out = capsys.readouterr().out
        assert "foo_bar.txt" in out
        assert "foo-bar.txt" in out

    def test_filter_glob_restricts_listing(self, tmp_path, capsys):
        _make_files(tmp_path, "photo.jpg", "doc.txt")
        ns = _ns(
            search="photo",
            replace="image",
            mode="plain",
            filter_glob="*.jpg",
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "image.jpg").exists()
        assert (tmp_path / "doc.txt").exists()

    def test_recurse_renames_in_subdirs(self, tmp_path, capsys):
        sub = tmp_path / "sub"
        sub.mkdir()
        (sub / "foo_bar.txt").touch()
        ns = _ns(
            search="_", replace="-", mode="plain", recurse=True, directory=str(tmp_path)
        )
        _headless_run(ns)
        assert (sub / "foo-bar.txt").exists()

    def test_accent_strips_diacritics(self, tmp_path, capsys):
        (tmp_path / "café.txt").touch()
        ns = _ns(
            search="café",
            replace="cafe_raw",
            mode="plain",
            accent=True,
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "cafe_raw.txt").exists()

    def test_case_upper(self, tmp_path, capsys):
        _make_files(tmp_path, "hello.txt")
        ns = _ns(
            search="hello",
            replace="world",
            mode="plain",
            case="upper",
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "WORLD.txt").exists()

    def test_dup_collapses_separators(self, tmp_path, capsys):
        _make_files(tmp_path, "foo--bar.txt")
        ns = _ns(
            search="foo", replace="baz", mode="plain", dup=True, directory=str(tmp_path)
        )
        _headless_run(ns)
        assert (tmp_path / "baz-bar.txt").exists()

    def test_list_dirs_only(self, tmp_path, capsys):
        _make_files(tmp_path, "file.txt")
        (tmp_path / "mydir").mkdir()
        ns = _ns(
            search="mydir",
            replace="renamed_dir",
            mode="plain",
            list="dirs",
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "renamed_dir").exists()
        assert (tmp_path / "file.txt").exists()

    def test_conflict_renames_nothing(self, tmp_path, capsys):
        _make_files(tmp_path, "a_x.txt", "b_x.txt", "a_y.txt")
        # a_x and b_x would both become "x.txt"; a_y alone is fine.
        ns = _ns(search=r"^[ab]_", replace="", mode="regex", directory=str(tmp_path))
        with pytest.raises(SystemExit) as exc_info:
            _headless_run(ns)
        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert "conflict: a_x.txt → x.txt" in err
        assert "2 conflict(s): nothing renamed" in err
        assert sorted(p.name for p in tmp_path.iterdir()) == [
            "a_x.txt",
            "a_y.txt",
            "b_x.txt",
        ]

    def test_conflict_aborts_before_confirmation(self, tmp_path, capsys, monkeypatch):
        _make_files(tmp_path, "a_x.txt", "b_x.txt")
        monkeypatch.setattr("builtins.input", lambda _: pytest.fail("asked"))
        ns = _ns(
            search=r"^[ab]_",
            replace="",
            mode="regex",
            confirm=True,
            directory=str(tmp_path),
        )
        with pytest.raises(SystemExit):
            _headless_run(ns)
        assert "nothing renamed" in capsys.readouterr().err

    def test_creates_sub_directories(self, tmp_path, capsys):
        (tmp_path / "old").mkdir()
        _make_files(tmp_path / "old", "a.txt")
        ns = _ns(
            search="{X}",
            replace="new/{0}",
            mode="pattern",
            recurse=True,
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "old" / "new" / "a.txt").exists()

    def test_modify_mode_renames_full_filename(self, tmp_path, capsys):
        _make_files(tmp_path, "data_v1.csv")
        ns = _ns(
            search="_",
            replace="-",
            mode="plain",
            ext_mode="modify",
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "data-v1.csv").exists()

    def test_regex_mode(self, tmp_path, capsys):
        _make_files(tmp_path, "img001.jpg", "img042.jpg")
        ns = _ns(
            search=r"img(\d+)",
            replace="photo_{1}",
            mode="regex",
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "photo_001.jpg").exists()
        assert (tmp_path / "photo_042.jpg").exists()

    def test_uses_cwd_when_no_directory(self, tmp_path, capsys, monkeypatch):
        _make_files(tmp_path, "old_name.txt")
        monkeypatch.chdir(tmp_path)
        ns = _ns(search="old", replace="new", mode="plain", directory=None)
        _headless_run(ns)
        assert (tmp_path / "new_name.txt").exists()

    def test_rename_failure_exits_with_error(self, tmp_path, capsys, monkeypatch):
        _make_files(tmp_path, "foo.txt")
        from pbrenamer.core import filetools as _ft

        def _fail(*_a):
            raise OSError("permission denied")

        monkeypatch.setattr(_ft.shutil, "move", _fail)
        ns = _ns(search="foo", replace="bar", mode="plain", directory=str(tmp_path))
        with pytest.raises(SystemExit) as exc_info:
            _headless_run(ns)
        assert exc_info.value.code == 1
        err = capsys.readouterr().err
        assert "permission denied" in err
        assert "nothing renamed" in err
        assert (tmp_path / "foo.txt").exists()

    def test_sidecar_mode_renames_base_and_sidecar_together(self, tmp_path, capsys):
        _make_files(tmp_path, "img.jpg", "img.xmp")
        ns = _ns(
            search="img",
            replace="photo",
            mode="plain",
            sidecar_mode=True,
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "photo.jpg").exists()
        assert (tmp_path / "photo.xmp").exists()
        assert not (tmp_path / "img.jpg").exists()
        assert not (tmp_path / "img.xmp").exists()


# ---------------------------------------------------------------------------
# --dry-run
# ---------------------------------------------------------------------------


class TestDryRun:
    def test_dry_run_does_not_rename(self, tmp_path, capsys):
        _make_files(tmp_path, "foo_bar.txt")
        ns = _ns(
            search="_", replace="-", mode="plain", dry_run=True, directory=str(tmp_path)
        )
        _headless_run(ns)
        assert (tmp_path / "foo_bar.txt").exists()
        assert not (tmp_path / "foo-bar.txt").exists()

    def test_dry_run_prints_mv_command(self, tmp_path, capsys):
        import shlex

        _make_files(tmp_path, "foo bar.txt")
        ns = _ns(
            search=" ", replace="-", mode="plain", dry_run=True, directory=str(tmp_path)
        )
        _headless_run(ns)
        out = capsys.readouterr().out
        old_path = tmp_path / "foo bar.txt"
        new_path = tmp_path / "foo-bar.txt"
        assert f"mv -- {shlex.quote(str(old_path))} {shlex.quote(str(new_path))}" in out

    def test_dry_run_ignores_confirm_prompt(self, tmp_path, capsys, monkeypatch):
        _make_files(tmp_path, "foo_bar.txt")

        def _fail_if_called(_):
            raise AssertionError("input() should not be called in --dry-run")

        monkeypatch.setattr("builtins.input", _fail_if_called)
        ns = _ns(
            search="_",
            replace="-",
            mode="plain",
            dry_run=True,
            confirm=True,
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "foo_bar.txt").exists()

    def test_dry_run_flags_conflicts(self, tmp_path, capsys):
        _make_files(tmp_path, "a_x.txt", "b_x.txt")
        # Both would rename to "x.txt" — conflict
        ns = _ns(
            search=r"^[ab]_",
            replace="",
            mode="regex",
            dry_run=True,
            directory=str(tmp_path),
        )
        with pytest.raises(SystemExit) as exc_info:
            _headless_run(ns)
        assert exc_info.value.code == 1
        out = capsys.readouterr().out
        assert "# CONFLICT: a_x.txt" in out
        assert "nothing would be renamed" in out
        assert (tmp_path / "a_x.txt").exists()
        assert (tmp_path / "b_x.txt").exists()

    def test_dry_run_no_changes(self, tmp_path, capsys):
        _make_files(tmp_path, "hello.txt")
        ns = _ns(
            search="xyz",
            replace="abc",
            mode="plain",
            dry_run=True,
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert "No files" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# --select
# ---------------------------------------------------------------------------


class TestSelect:
    def test_missing_path_is_an_error(self, tmp_path, capsys):
        ns = _ns(search="_", replace="-", directory=str(tmp_path / "nope.txt"))
        with pytest.raises(SystemExit) as exc:
            _headless_run(ns)
        assert exc.value.code == 1
        assert "does not exist" in capsys.readouterr().err

    def test_file_path_renames_only_that_file(self, tmp_path, capsys):
        a = _make_files(tmp_path, "foo_bar.txt", "baz_qux.txt")[0]
        ns = _ns(search="_", replace="-", mode="plain", directory=a)
        _headless_run(ns)
        assert (tmp_path / "foo-bar.txt").exists()
        assert (tmp_path / "baz_qux.txt").exists()

    def test_file_path_and_select_intersect(self, tmp_path, capsys):
        a = _make_files(tmp_path, "foo_bar.txt", "baz_qux.txt")[0]
        ns = _ns(search="_", replace="-", mode="plain", select=["baz*"], directory=a)
        _headless_run(ns)
        assert "No files" in capsys.readouterr().out
        assert (tmp_path / "foo_bar.txt").exists()
        assert (tmp_path / "baz_qux.txt").exists()

    def test_unlisted_file_path_renames_nothing(self, tmp_path, capsys):
        _make_files(tmp_path, "foo_bar.txt", "baz_qux.jpg")
        ns = _ns(
            search="_",
            replace="-",
            mode="plain",
            filter_glob="*.jpg",
            directory=str(tmp_path / "foo_bar.txt"),
        )
        _headless_run(ns)
        assert "No files" in capsys.readouterr().out
        assert (tmp_path / "foo_bar.txt").exists()
        assert (tmp_path / "baz_qux.jpg").exists()

    def test_select_restricts_rename_to_matched_file(self, tmp_path, capsys):
        _make_files(tmp_path, "foo_bar.txt", "baz_qux.txt")
        ns = _ns(
            search="_",
            replace="-",
            mode="plain",
            select=["foo_bar.txt"],
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "foo-bar.txt").exists()
        assert (tmp_path / "baz_qux.txt").exists()
        assert not (tmp_path / "baz-qux.txt").exists()

    def test_select_glob_matches_multiple_files(self, tmp_path, capsys):
        _make_files(tmp_path, "a_1.jpg", "b_2.jpg", "c_3.png")
        ns = _ns(
            search="_",
            replace="-",
            mode="plain",
            select=["*.jpg"],
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "a-1.jpg").exists()
        assert (tmp_path / "b-2.jpg").exists()
        assert (tmp_path / "c_3.png").exists()

    def test_select_flags_accumulate(self, tmp_path, capsys):
        _make_files(tmp_path, "a_1.txt", "b_2.txt", "c_3.txt")
        ns = _ns(
            search="_",
            replace="-",
            mode="plain",
            select=["a_1.txt", "b_2.txt"],
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "a-1.txt").exists()
        assert (tmp_path / "b-2.txt").exists()
        assert (tmp_path / "c_3.txt").exists()

    def test_select_expands_sidecar_group(self, tmp_path, capsys):
        _make_files(tmp_path, "img_1.jpg", "img_1.xmp", "other_2.jpg")
        ns = _ns(
            search="_",
            replace="-",
            mode="plain",
            select=["img_1.jpg"],
            sidecar_mode=True,
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "img-1.jpg").exists()
        assert (tmp_path / "img-1.xmp").exists()
        assert (tmp_path / "other_2.jpg").exists()

    def test_select_no_match_renames_nothing(self, tmp_path, capsys):
        _make_files(tmp_path, "foo_bar.txt")
        ns = _ns(
            search="_",
            replace="-",
            mode="plain",
            select=["nope.txt"],
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert "No files" in capsys.readouterr().out
        assert (tmp_path / "foo_bar.txt").exists()

    def test_select_ambiguous_sidecar_still_flagged(self, tmp_path, capsys):
        _settings.set_sidecar_suffixes("image", ["xmp", "info.json", "xml"])
        _make_files(tmp_path, "xxx.jpg", "xxx.png", "xxx.xml")
        ns = _ns(
            search="xxx",
            replace="yyy",
            mode="plain",
            select=["xxx.xml"],
            sidecar_mode=True,
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert "warning" in capsys.readouterr().err
        assert (tmp_path / "xxx.xml").exists()
        assert not (tmp_path / "yyy.xml").exists()

    def test_select_unrelated_file_unaffected_by_ambiguous_group(
        self, tmp_path, capsys
    ):
        _settings.set_sidecar_suffixes("image", ["xmp", "info.json", "xml"])
        _make_files(tmp_path, "xxx.jpg", "xxx.png", "xxx.xml", "yyy.jpg")
        ns = _ns(
            search="yyy",
            replace="zzz",
            mode="plain",
            select=["yyy.jpg"],
            sidecar_mode=True,
            directory=str(tmp_path),
        )
        _headless_run(ns)
        assert (tmp_path / "zzz.jpg").exists()
        assert (tmp_path / "xxx.jpg").exists()
        assert (tmp_path / "xxx.png").exists()
        assert (tmp_path / "xxx.xml").exists()


# ---------------------------------------------------------------------------
# --help-search / --help-replace
# ---------------------------------------------------------------------------


class TestHelpExport:
    def test_help_search_default_is_false(self):
        ns = _build_parser().parse_args([])
        assert ns.help_search is False

    def test_help_replace_default_is_false(self):
        ns = _build_parser().parse_args([])
        assert ns.help_replace is False

    def test_help_search_flag(self):
        ns = _build_parser().parse_args(["--help-search"])
        assert ns.help_search is True

    def test_help_replace_flag(self):
        ns = _build_parser().parse_args(["--help-replace"])
        assert ns.help_replace is True

    def test_help_search_outputs_html(self, capsys, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["pbrenamer", "--help-search"])
        from pbrenamer.__main__ import main

        main()
        out = capsys.readouterr().out
        assert "<html>" in out
        assert "Search patterns" in out

    def test_help_replace_outputs_html(self, capsys, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["pbrenamer", "--help-replace"])
        from pbrenamer.__main__ import main

        main()
        out = capsys.readouterr().out
        assert "<html>" in out
        assert "Replacement fields" in out

    def test_both_flags_output_both(self, capsys, monkeypatch):
        monkeypatch.setattr(
            sys, "argv", ["pbrenamer", "--help-search", "--help-replace"]
        )
        from pbrenamer.__main__ import main

        main()
        out = capsys.readouterr().out
        assert "Search patterns" in out
        assert "Replacement fields" in out


# ---------------------------------------------------------------------------
# --install-desktop-entry
# ---------------------------------------------------------------------------


class TestInstallDesktopEntryFlag:
    def test_default_is_false(self):
        ns = _build_parser().parse_args([])
        assert ns.install_desktop_entry is False

    def test_flag_sets_true(self):
        ns = _build_parser().parse_args(["--install-desktop-entry"])
        assert ns.install_desktop_entry is True

    def test_main_prints_message_and_exits_zero_on_success(self, capsys, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["pbrenamer", "--install-desktop-entry"])
        monkeypatch.setattr(
            "pbrenamer.platform.desktop.install_desktop_entry",
            lambda: (True, "Desktop entry installed: /fake/path.desktop"),
        )
        with pytest.raises(SystemExit) as exc_info:
            _main_mod.main()
        assert exc_info.value.code == 0
        assert "Desktop entry installed" in capsys.readouterr().out

    def test_main_prints_error_and_exits_one_on_failure(self, capsys, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["pbrenamer", "--install-desktop-entry"])
        monkeypatch.setattr(
            "pbrenamer.platform.desktop.install_desktop_entry",
            lambda: (False, "error: could not locate the 'pbrenamer' executable"),
        )
        with pytest.raises(SystemExit) as exc_info:
            _main_mod.main()
        assert exc_info.value.code == 1
        assert "could not locate" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# --uninstall-desktop-entry
# ---------------------------------------------------------------------------


class TestUninstallDesktopEntryFlag:
    def test_default_is_false(self):
        ns = _build_parser().parse_args([])
        assert ns.uninstall_desktop_entry is False

    def test_flag_sets_true(self):
        ns = _build_parser().parse_args(["--uninstall-desktop-entry"])
        assert ns.uninstall_desktop_entry is True

    def test_mutually_exclusive_with_install(self):
        with pytest.raises(SystemExit):
            _build_parser().parse_args(
                ["--install-desktop-entry", "--uninstall-desktop-entry"]
            )

    def test_main_prints_message_and_exits_zero_on_success(self, capsys, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["pbrenamer", "--uninstall-desktop-entry"])
        monkeypatch.setattr(
            "pbrenamer.platform.desktop.uninstall_desktop_entry",
            lambda: (True, "Desktop entry removed: /fake/path.desktop"),
        )
        with pytest.raises(SystemExit) as exc_info:
            _main_mod.main()
        assert exc_info.value.code == 0
        assert "Desktop entry removed" in capsys.readouterr().out

    def test_main_prints_error_and_exits_one_on_failure(self, capsys, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["pbrenamer", "--uninstall-desktop-entry"])
        monkeypatch.setattr(
            "pbrenamer.platform.desktop.uninstall_desktop_entry",
            lambda: (False, "error: only supported on Linux"),
        )
        with pytest.raises(SystemExit) as exc_info:
            _main_mod.main()
        assert exc_info.value.code == 1
        assert "only supported on Linux" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# main() headless dispatch
# ---------------------------------------------------------------------------


class TestMainDispatch:
    def test_main_dispatches_headless_with_search_flag(self, tmp_path, monkeypatch):
        (tmp_path / "old_name.txt").touch()
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "pbrenamer",
                str(tmp_path),
                "--search",
                "old",
                "--replace",
                "new",
                "--mode",
                "plain",
            ],
        )
        from pbrenamer.__main__ import main

        main()
        assert (tmp_path / "new_name.txt").exists()

    def test_main_sets_log_level_when_flag_given(self, tmp_path, monkeypatch):
        import logging

        (tmp_path / "old.txt").touch()
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "pbrenamer",
                str(tmp_path),
                "--search",
                "old",
                "--replace",
                "new",
                "--mode",
                "plain",
                "--verbose",
            ],
        )
        from pbrenamer.__main__ import main

        main()
        assert (tmp_path / "new.txt").exists()
        assert logging.getLogger().level == logging.INFO


# ---------------------------------------------------------------------------
# --auto-update
# ---------------------------------------------------------------------------


class TestAutoUpdateFlag:
    def test_not_offered_when_not_frozen(self):
        parser = _build_parser(frozen=False)
        assert not hasattr(parser.parse_args([]), "auto_update")
        with pytest.raises(SystemExit):
            parser.parse_args(["--auto-update"])

    def test_default_is_false_when_frozen(self):
        ns = _build_parser(frozen=True).parse_args([])
        assert ns.auto_update is False

    def test_flag_sets_true_when_frozen(self):
        ns = _build_parser(frozen=True).parse_args(["--auto-update"])
        assert ns.auto_update is True

    def test_main_rejects_flag_when_not_frozen(self, capsys, monkeypatch):
        monkeypatch.setattr(sys, "frozen", False, raising=False)
        monkeypatch.setattr(sys, "argv", ["pbrenamer", "--auto-update"])
        with pytest.raises(SystemExit) as exc_info:
            _main_mod.main()
        assert exc_info.value.code == 2
        assert "unrecognized arguments" in capsys.readouterr().err

    def test_main_prints_message_and_exits_zero_on_success(self, capsys, monkeypatch):
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "argv", ["pbrenamer", "--auto-update"])
        monkeypatch.setattr(
            "pbrenamer.platform.auto_update.perform_auto_update",
            lambda: (True, "Updated to version 1.8.0. Restart PBRenamer to use it."),
        )
        with pytest.raises(SystemExit) as exc_info:
            _main_mod.main()
        assert exc_info.value.code == 0
        assert "Updated to version 1.8.0" in capsys.readouterr().out

    def test_main_prints_error_and_exits_one_on_failure(self, capsys, monkeypatch):
        monkeypatch.setattr(sys, "frozen", True, raising=False)
        monkeypatch.setattr(sys, "argv", ["pbrenamer", "--auto-update"])
        monkeypatch.setattr(
            "pbrenamer.platform.auto_update.perform_auto_update",
            lambda: (False, "error: --auto-update is only available in ..."),
        )
        with pytest.raises(SystemExit) as exc_info:
            _main_mod.main()
        assert exc_info.value.code == 1
        assert "only available in" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# --schema, --dest, --fill-gaps, --renumber
# ---------------------------------------------------------------------------


def _main(monkeypatch, *args) -> int:
    """Run main() with *args*; return the exit code (0 when it returns)."""
    from pbrenamer.__main__ import main

    monkeypatch.setattr(sys, "argv", ["pbrenamer", *map(str, args)])
    try:
        main()
    except SystemExit as exc:
        return exc.code
    return 0


def _tree(root) -> list[str]:
    """Relative paths of every file under *root*, sorted."""
    return sorted(
        str(p.relative_to(root)).replace("\\", "/")
        for p in root.rglob("*")
        if p.is_file()
    )


class TestSchemaParser:
    def test_defaults(self):
        ns = _build_parser().parse_args([])
        assert (ns.schema, ns.dest, ns.fill_gaps, ns.renumber) == (
            None,
            None,
            None,
            False,
        )
        assert ns.video_marker is None and ns.video_marker_pos is None

    def test_values(self):
        ns = _build_parser().parse_args(
            [
                "--schema",
                "A,,###",
                "--dest",
                "/d",
                "--fill-gaps",
                "--renumber",
                "--video-marker",
                "VID",
                "--video-marker-pos",
                "2",
            ]
        )
        assert ns.schema == "A,,###" and ns.dest == "/d"
        assert ns.fill_gaps and ns.renumber
        assert (ns.video_marker, ns.video_marker_pos) == ("VID", 2)

    @pytest.mark.parametrize("other", [["--search", "x"], ["--saved", "x"]])
    def test_schema_excludes_search_and_saved(self, other):
        with pytest.raises(SystemExit):
            _build_parser().parse_args(["--schema", "A", *other])


class TestSchemaResolveNs:
    def _raw(self, **kw):
        return TestResolveNs()._raw_ns(**kw)

    def test_schema_defaults(self, tmp_path):
        ns = self._raw(schema="A,#", dest=str(tmp_path))
        _resolve_ns(ns)
        assert ns.sidecar_mode is True and ns.ext_mode == "lower"
        assert (ns.video_marker, ns.video_marker_pos) == ("", 0)

    def test_dest_made_absolute(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        ns = self._raw(schema="A", dest="out")
        _resolve_ns(ns)
        assert ns.dest == str(tmp_path / "out")

    def test_dest_required(self, capsys):
        with pytest.raises(SystemExit) as exc:
            _resolve_ns(self._raw(schema="A"))
        assert exc.value.code == 1
        assert "requires --dest" in capsys.readouterr().err

    def test_renumber_needs_no_dest(self):
        ns = self._raw(schema="A,#", renumber=True)
        _resolve_ns(ns)
        assert ns.dest is None

    def test_renumber_warns_dest_ignored(self, tmp_path, capsys):
        _resolve_ns(self._raw(schema="A,#", renumber=True, dest=str(tmp_path)))
        assert "--dest is ignored" in capsys.readouterr().err

    @pytest.mark.parametrize(
        ("attr", "value", "flag"),
        [
            ("replace", "x", "--replace"),
            ("mode", "regex", "--mode"),
            ("sep", "none", "--sep"),
            ("case", "upper", "--case"),
            ("accent", True, "--accent"),
            ("dup", False, "--dup"),
        ],
    )
    def test_pattern_options_rejected(self, tmp_path, capsys, attr, value, flag):
        ns = self._raw(schema="A", dest=str(tmp_path), **{attr: value})
        with pytest.raises(SystemExit):
            _resolve_ns(ns)
        assert f"{flag} cannot be used with --schema" in capsys.readouterr().err

    @pytest.mark.parametrize("value", [True, False])
    def test_sidecar_mode_flag_accepted(self, tmp_path, value):
        ns = self._raw(schema="A", dest=str(tmp_path), sidecar_mode=value)
        _resolve_ns(ns)
        assert ns.sidecar_mode is value

    @pytest.mark.parametrize("mode", ["keep", "upper", "normalize"])
    def test_ext_mode_accepted(self, tmp_path, mode):
        ns = self._raw(schema="A", dest=str(tmp_path), ext_mode=mode)
        _resolve_ns(ns)
        assert ns.ext_mode == mode

    def test_ext_mode_modify_rejected(self, tmp_path, capsys):
        ns = self._raw(schema="A", dest=str(tmp_path), ext_mode="modify")
        with pytest.raises(SystemExit):
            _resolve_ns(ns)
        assert "--ext-mode modify cannot be used" in capsys.readouterr().err

    def test_defaults_from_profile(self, tmp_path):
        profiles.set_schema(extension_mode="upper", sidecar_mode=False)
        ns = self._raw(schema="A", dest=str(tmp_path))
        _resolve_ns(ns)
        assert (ns.ext_mode, ns.sidecar_mode) == ("upper", False)

    def test_invalid_schema_reported(self, tmp_path, capsys):
        with pytest.raises(SystemExit):
            _resolve_ns(self._raw(schema="A_B", dest=str(tmp_path)))
        assert "invalid schema" in capsys.readouterr().err

    @pytest.mark.parametrize(
        ("attr", "value"), [("video_marker", "V"), ("video_marker_pos", 1)]
    )
    def test_marker_options_require_schema(self, capsys, attr, value):
        with pytest.raises(SystemExit):
            _resolve_ns(self._raw(search="x", **{attr: value}))
        assert "requires --schema" in capsys.readouterr().err

    def test_pattern_mode_rule_options(self, tmp_path):
        ns = self._raw(search="x", dest=str(tmp_path), fill_gaps=True, renumber=True)
        _resolve_ns(ns)
        rule = _rule(ns)
        assert rule.dest_root == str(tmp_path)
        assert rule.fill_gaps and rule.renumber


class TestSchemaRun:
    def test_dry_run_touches_nothing(self, tmp_path, monkeypatch, capsys):
        src = tmp_path / "src"
        src.mkdir()
        _make_files(src, "a.JPG", "a.xmp")
        dest = tmp_path / "out"
        code = _main(
            monkeypatch, src, "--schema", "Trip,,Paris,###", "--dest", dest, "--dry-run"
        )
        assert code == 0
        out = capsys.readouterr().out
        target = dest / "Trip" / "Paris" / "Trip_Paris_001"
        assert f"{target}.jpg" in out and f"{target}.xmp" in out
        assert _tree(src) == ["a.JPG", "a.xmp"] and not dest.exists()

    def test_dry_run_lists_only_moved_files(self, tmp_path, monkeypatch, capsys):
        # Files already in place: those keeping their name are not listed.
        dest = tmp_path / "out"
        folder = dest / "A"
        folder.mkdir(parents=True)
        _make_files(folder, "A_2.jpg", "A_5.jpg")
        _make_files(dest, "A_3.txt")  # unrelated
        code = _main(
            monkeypatch,
            folder,
            "--schema",
            "A,#",
            "--dest",
            dest,
            "--no-fill-gaps",
            "--select",
            "A_2.jpg",
            "--dry-run",
        )
        assert code == 0
        out = capsys.readouterr().out
        assert f"{folder / 'A_2.jpg'} {folder / 'A_1.jpg'}" in out
        assert "A_5.jpg" not in out
        assert "1 file(s) would be renamed" in out

    def test_rename_with_sidecars_markers_and_counters(
        self, tmp_path, monkeypatch, capsys
    ):
        src = tmp_path / "src"
        src.mkdir()
        _make_files(src, "a.jpg", "a.xmp", "b.mp4", "c.png")
        dest = tmp_path / "out"
        (dest / "A").mkdir(parents=True)
        _make_files(dest / "A", "A_007.jpg")
        args = ("--schema", "A,###", "--dest", dest, "--video-marker", "VID")
        code = _main(monkeypatch, src, *args, "--video-marker-pos", "1")
        assert code == 0
        assert "4 file(s) renamed" in capsys.readouterr().out
        assert _tree(dest) == [
            "A/A_007.jpg",
            "A/A_008.jpg",
            "A/A_008.xmp",
            "A/A_009.png",
            "A/A_VID_001.mp4",
        ]
        assert _tree(src) == []
        assert src.is_dir()  # pruning is off by default

    @staticmethod
    def _prune(on_rename, parents=False):
        from pbrenamer import profiles

        data = profiles.load()
        data["files"].update(prune_dirs_on_rename=on_rename, prune_parent_dirs=parents)
        profiles.save(data)

    def test_source_sub_directory_pruned(self, tmp_path, monkeypatch):
        self._prune(True)
        src = tmp_path / "src"
        (src / "sub").mkdir(parents=True)
        _make_files(src / "sub", "a.jpg")
        dest = tmp_path / "out"
        code = _main(monkeypatch, src, "--recurse", "--schema", "A,#", "--dest", dest)
        assert code == 0
        assert _tree(dest) == ["A/A_1.jpg"]
        assert not (src / "sub").exists()
        assert src.is_dir()  # not a folder of the renamed files

    def test_listed_directory_pruned(self, tmp_path, monkeypatch):
        self._prune(True)
        src = tmp_path / "src"
        src.mkdir()
        _make_files(src, "a.jpg")
        dest = tmp_path / "out"
        code = _main(monkeypatch, src, "--schema", "A,#", "--dest", dest)
        assert code == 0
        assert _tree(dest) == ["A/A_1.jpg"]
        assert not src.exists()

    @pytest.mark.parametrize(("parents", "kept"), [(False, True), (True, False)])
    def test_source_parent_pruned_on_request(
        self, tmp_path, monkeypatch, parents, kept
    ):
        self._prune(True, parents)
        src = tmp_path / "src"
        (src / "sub" / "deep").mkdir(parents=True)
        _make_files(src / "sub" / "deep", "a.jpg")
        dest = tmp_path / "out"
        code = _main(monkeypatch, src, "--recurse", "--schema", "A,#", "--dest", dest)
        assert code == 0
        assert not (src / "sub" / "deep").exists()
        assert (src / "sub").exists() is kept
        assert src.exists() is kept

    def test_source_sub_directory_kept_by_default(self, tmp_path, monkeypatch):
        src = tmp_path / "src"
        (src / "sub").mkdir(parents=True)
        _make_files(src / "sub", "a.jpg")
        dest = tmp_path / "out"
        code = _main(monkeypatch, src, "--recurse", "--schema", "A,#", "--dest", dest)
        assert code == 0
        assert (src / "sub").is_dir()

    def test_second_batch_continues_numbering(self, tmp_path, monkeypatch):
        dest = tmp_path / "out"
        for batch in ("one", "two"):
            src = tmp_path / batch
            src.mkdir()
            _make_files(src, "x.jpg", "y.jpg")
            assert _main(monkeypatch, src, "--schema", "A,##", "--dest", dest) == 0
        assert _tree(dest) == ["A/A_01.jpg", "A/A_02.jpg", "A/A_03.jpg", "A/A_04.jpg"]

    def test_fill_gaps(self, tmp_path, monkeypatch):
        src = tmp_path / "src"
        src.mkdir()
        _make_files(src, "x.jpg")
        dest = tmp_path / "out"
        (dest / "A").mkdir(parents=True)
        _make_files(dest / "A", "A_1.jpg", "A_3.jpg")
        args = ("--schema", "A,#", "--dest", dest, "--fill-gaps")
        assert _main(monkeypatch, src, *args) == 0
        assert _tree(dest) == ["A/A_1.jpg", "A/A_2.jpg", "A/A_3.jpg"]

    def test_conflict_renames_nothing(self, tmp_path, monkeypatch, capsys):
        src = tmp_path / "src"
        src.mkdir()
        _make_files(src, "x.jpg", "y.jpg")
        dest = tmp_path / "out"
        code = _main(monkeypatch, src, "--schema", "A", "--dest", dest)
        assert code == 1
        assert "nothing renamed" in capsys.readouterr().err
        assert _tree(src) == ["x.jpg", "y.jpg"] and not dest.exists()

    def test_select(self, tmp_path, monkeypatch):
        src = tmp_path / "src"
        src.mkdir()
        _make_files(src, "x.jpg", "x.xmp", "y.jpg")
        dest = tmp_path / "out"
        args = ("--schema", "A,#", "--dest", dest, "--select", "x.jpg")
        assert _main(monkeypatch, src, *args) == 0
        assert _tree(dest) == ["A/A_1.jpg", "A/A_1.xmp"]
        assert _tree(src) == ["y.jpg"]

    def test_renumber_in_place(self, tmp_path, monkeypatch, capsys):
        _make_files(tmp_path, "A_05.jpg", "A_05.xmp", "A_09.jpg", "A_01.mp4")
        args = ("--schema", "A,##", "--renumber")
        assert _main(monkeypatch, tmp_path, *args) == 0
        assert _tree(tmp_path) == ["A_01.jpg", "A_01.mp4", "A_01.xmp", "A_02.jpg"]

    def test_renumber_already_numbered(self, tmp_path, monkeypatch, capsys):
        _make_files(tmp_path, "A_1.jpg", "A_2.jpg")
        assert _main(monkeypatch, tmp_path, "--schema", "A,#", "--renumber") == 0
        assert "No files would be renamed" in capsys.readouterr().out

    def test_renumber_without_counter(self, tmp_path, monkeypatch, capsys):
        _make_files(tmp_path, "x.jpg")
        assert _main(monkeypatch, tmp_path, "--schema", "A", "--renumber") == 1
        assert "no numeric field" in capsys.readouterr().err

    def test_pattern_mode_dest_field(self, tmp_path, monkeypatch):
        src = tmp_path / "src"
        src.mkdir()
        _make_files(src, "x.txt")
        dest = tmp_path / "out"
        args = ("--search", "{X}", "--replace", "{dest}/sub/{1}_{newnum}")
        assert _main(monkeypatch, src, *args, "--dest", dest) == 0
        assert _tree(dest) == ["sub/x_1.txt"]


# ---------------------------------------------------------------------------
# --profile
# ---------------------------------------------------------------------------


class TestProfileOption:
    @pytest.fixture
    def src(self, tmp_path):
        src = tmp_path / "src"
        src.mkdir()
        _make_files(src, "a.jpg", "b.mp4")
        return src

    def test_parser(self):
        assert _build_parser().parse_args(["--profile", "p"]).profile == "p"
        assert _build_parser().parse_args(["-p", "p"]).profile == "p"
        assert _build_parser().parse_args([]).profile is None

    @pytest.mark.parametrize("name", ["nope", "a/b"])
    def test_unknown_profile(self, monkeypatch, capsys, src, name):
        code = _main(monkeypatch, src, "--profile", name, "--search", "a")
        assert code == 2
        assert f"error: profile '{name}' not found" in capsys.readouterr().err

    def test_missing_default_profile(self, monkeypatch, capsys, src):
        from pbrenamer import profiles

        profiles.set_default("gone")
        _settings.configure(_settings._dirs.config_home)
        code = _main(monkeypatch, src, "--search", "a")
        assert code == 2
        assert "error: default profile 'gone' not found" in capsys.readouterr().err

    def test_missing_last_profile(self, monkeypatch, capsys, src):
        from pbrenamer import profiles

        profiles.create("p")
        profiles.use("p")
        profiles.delete("default")
        (_settings._dirs.config_home / "profiles" / "p").rename(
            _settings._dirs.config_home / "profiles" / "q"
        )
        _settings.configure(_settings._dirs.config_home)
        code = _main(monkeypatch, src, "--search", "a")
        assert code == 2
        assert "error: last used profile 'p' not found" in capsys.readouterr().err

    def test_missing_default_with_profile_option(self, monkeypatch, src):
        from pbrenamer import profiles

        profiles.create("p")
        profiles.set_default("gone")
        _settings.configure(_settings._dirs.config_home)
        assert _main(monkeypatch, src, "--profile", "p", "--search", "x") == 0
        assert profiles.current() == "p"

    def test_default_profile_used(self, monkeypatch, src):
        from pbrenamer import profiles

        profiles.create("p")
        profiles.set_default("p")
        _settings.configure(_settings._dirs.config_home)
        assert _main(monkeypatch, src, "--search", "x") == 0
        assert profiles.current() == "p"

    def test_headless_does_not_remember(self, monkeypatch, src):
        from pbrenamer import profiles

        profiles.create("p")
        assert _main(monkeypatch, src, "--profile", "p", "--search", "x") == 0
        assert profiles.current() == "p"
        _settings.configure(_settings._dirs.config_home)
        assert profiles.current() == "default"

    def test_gui_remembers(self, monkeypatch, src):
        from pbrenamer import profiles

        profiles.create("p")
        monkeypatch.setattr(_main_mod, "_gui_main", lambda ns: None)
        assert _main(monkeypatch, src, "--profile", "p") == 0
        _settings.configure(_settings._dirs.config_home)
        assert profiles.current() == "p"

    def test_hidden_profile_accepted(self, monkeypatch, src):
        from pbrenamer import profiles

        profiles.create(".h")
        assert _main(monkeypatch, src, "--profile", ".h", "--search", "x") == 0

    def test_saved_from_profile(self, monkeypatch, capsys, src):
        from pbrenamer import profiles
        from pbrenamer.ui.presets import PatternPresets

        profiles.create("p")
        profiles.use("p", remember=False)
        PatternPresets().set_save(
            "s", {"search_pattern": "a", "search_mode": "plain", "replace_pattern": "z"}
        )
        profiles.use("default", remember=False)
        args = (src, "--saved", "s", "--dry-run")
        assert _main(monkeypatch, *args) == 1
        assert _main(monkeypatch, *args, "--profile", "p") == 0
        assert "z.jpg" in capsys.readouterr().out

    def test_sidecars_from_profile(self, monkeypatch, capsys, src):
        from pbrenamer import profiles

        _make_files(src, "a.note")
        profiles.create("p")
        profiles.use("p", remember=False)
        _settings.set_sidecar_suffixes("image", ["note"])
        profiles.use("default", remember=False)
        args = (src, "--search", "a", "--replace", "c", "--sidecar-mode", "--dry-run")
        assert _main(monkeypatch, *args, "--profile", "p") == 0
        assert "c.note" in capsys.readouterr().out

    def test_conversion_tables_from_profile(self, monkeypatch, capsys, src):
        from pbrenamer.core.conversion import ConversionTable

        profiles.create("p")
        profiles.use("p", remember=False)
        _settings.set_conversion_tables({"t": ConversionTable(entries={"A": "zz"})})
        profiles.use("default", remember=False)
        args = (src, "--search", "a", "--replace", "{0:%t%}", "--dry-run")
        assert _main(monkeypatch, *args, "--profile", "p") == 0
        assert "zz.jpg" in capsys.readouterr().out

    @pytest.mark.parametrize(
        ("content", "problem"),
        [
            ("{", "Invalid JSON"),
            ('{"t": {"lookup_table": {"a": "1", "A": "2"}}}', "match the same text"),
        ],
    )
    def test_invalid_conversion_tables(
        self, monkeypatch, capsys, src, content, problem
    ):
        from pbrenamer.core import conversion

        path = _settings.conversion_tables_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        args = (src, "--search", "a", "--replace", "b", "--dry-run")
        assert _main(monkeypatch, *args) == 1
        err = capsys.readouterr().err
        loaded = _settings.load_conversion_tables()
        expected = conversion.report(str(path), loaded.problems)
        assert err == f"error: {expected}\n"
        assert problem in err

    def test_unknown_conversion_table(self, monkeypatch, capsys, src):
        args = (src, "--search", "a", "--replace", "{0:%t%}", "--dry-run")
        assert _main(monkeypatch, *args) == 1
        assert "unknown conversion table 't'" in capsys.readouterr().err

    def test_schema_defaults_from_profile(self, monkeypatch, tmp_path, src):
        from pbrenamer import profiles

        dest = tmp_path / "out"
        profiles.create("p")
        profiles.use("p", remember=False)
        profiles.set_schema(
            dest=str(dest), video_marker="V", video_marker_pos=1, fill_gaps=True
        )
        (dest / "A").mkdir(parents=True)
        _make_files(dest / "A", "A_2.jpg")
        assert _main(monkeypatch, src, "--profile", "p", "--schema", "A,#") == 0
        assert _tree(dest) == ["A/A_1.jpg", "A/A_2.jpg", "A/A_V_1.mp4"]
        # The CLI never writes to the profile.
        assert profiles.get_schema()["dest"] == str(dest)

    def test_cli_overrides_profile(self, monkeypatch, tmp_path, src):
        from pbrenamer import profiles

        profiles.set_schema(dest=str(tmp_path / "unused"), video_marker="V")
        dest = tmp_path / "out"
        code = _main(
            monkeypatch,
            src,
            "--schema",
            "A,#",
            "--dest",
            dest,
            "--video-marker",
            "",
            "--no-fill-gaps",
        )
        assert code == 0
        assert _tree(dest) == ["A/A_1.jpg", "A/A_1.mp4"]
        assert not (tmp_path / "unused").exists()

    def test_relative_profile_dest_made_absolute(self, monkeypatch, tmp_path, src):
        from pbrenamer import profiles

        monkeypatch.chdir(tmp_path)
        profiles.set_schema(dest="out")
        assert _main(monkeypatch, src, "--schema", "A,#") == 0
        assert _tree(tmp_path / "out") == ["A/A_1.jpg", "A/A_1.mp4"]

    def test_no_dest_anywhere(self, monkeypatch, capsys, src):
        assert _main(monkeypatch, src, "--schema", "A,#") == 1
        err = capsys.readouterr().err
        assert "--schema requires --dest (profile 'default' has no destination)" in err

    def test_renumber_ignores_profile_dest_silently(self, monkeypatch, capsys, src):
        from pbrenamer import profiles

        profiles.set_schema(dest="/elsewhere")
        assert _main(monkeypatch, src, "--schema", "A,#", "--renumber") == 0
        assert "warning" not in capsys.readouterr().err
        assert sorted(p.name for p in src.iterdir()) == ["A_1.jpg", "A_1.mp4"]
