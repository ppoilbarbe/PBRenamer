"""Persistent window geometry, splitter positions and toolbar layout."""

from __future__ import annotations

import base64
import binascii
import json
import logging
from pathlib import Path

_log = logging.getLogger(__name__)

_STATE_FILE = "window_state.json"
_TOOLBARS_KEY = "toolbars"


class WindowState:
    def __init__(self, path: Path | None = None) -> None:
        if path is None:
            from pbrenamer import settings

            path = settings._dirs.config_home / _STATE_FILE
        self._path = path

    def _load_raw(self) -> dict:
        if not self._path.exists():
            return {}
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, ValueError):
            return {}

    def _write(self, data: dict) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    # ── Dialog geometry ───────────────────────────────────────────────────────

    def save_geometry(self, key: str, x: int, y: int, w: int, h: int) -> None:
        raw = self._load_raw()
        raw[key] = {"x": x, "y": y, "w": w, "h": h}
        self._write(raw)
        _log.debug("save_geometry [%s] x=%d y=%d w=%d h=%d", key, x, y, w, h)

    def load_geometry(self, key: str) -> tuple[int, int, int, int] | None:
        raw = self._load_raw()
        d = raw.get(key)
        if not isinstance(d, dict):
            _log.debug("load_geometry [%s] → not found", key)
            return None
        try:
            result = int(d["x"]), int(d["y"]), int(d["w"]), int(d["h"])
            _log.debug("load_geometry [%s] x=%d y=%d w=%d h=%d", key, *result)
            return result
        except (KeyError, TypeError, ValueError):
            _log.debug("load_geometry [%s] → corrupt data: %r", key, d)
            return None

    # ── Splitter sizes of a secondary window ──────────────────────────────────

    def save_sizes(self, key: str, sizes: list[int]) -> None:
        raw = self._load_raw()
        raw[key] = [int(v) for v in sizes]
        self._write(raw)

    def load_sizes(self, key: str) -> list[int] | None:
        value = self._load_raw().get(key)
        if not isinstance(value, list):
            return None
        try:
            return [int(v) for v in value]
        except (TypeError, ValueError):
            return None

    # ── Options of a dialog (JSON object) ─────────────────────────────────────

    def save_options(self, key: str, options: dict) -> None:
        raw = self._load_raw()
        raw[key] = dict(options)
        self._write(raw)

    def load_options(self, key: str) -> dict:
        """The saved options; empty when missing or damaged."""
        value = self._load_raw().get(key)
        return value if isinstance(value, dict) else {}

    # ── MainWindow state (geometry + two splitters) ───────────────────────────

    def save(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        splitter_main: list[int],
        splitter_right: list[int],
    ) -> None:
        raw = self._load_raw()
        raw["main"] = {
            "x": x,
            "y": y,
            "w": w,
            "h": h,
            "splitter_main": list(splitter_main),
            "splitter_right": list(splitter_right),
        }
        self._write(raw)
        _log.debug(
            "save [main] x=%d y=%d w=%d h=%d splitter_main=%s splitter_right=%s",
            x,
            y,
            w,
            h,
            list(splitter_main),
            list(splitter_right),
        )

    def load(
        self,
    ) -> tuple[tuple[int, int, int, int] | None, list[int] | None, list[int] | None]:
        raw = self._load_raw()
        d = raw.get("main")
        if not isinstance(d, dict):
            _log.debug("load [main] → not found")
            return None, None, None
        try:
            geo = (int(d["x"]), int(d["y"]), int(d["w"]), int(d["h"]))
            sm = [int(v) for v in d["splitter_main"]]
            sr = [int(v) for v in d["splitter_right"]]
            _log.debug(
                "load [main] x=%d y=%d w=%d h=%d splitter_main=%s splitter_right=%s",
                *geo,
                sm,
                sr,
            )
            return geo, sm, sr
        except (KeyError, TypeError, ValueError):
            _log.debug("load [main] → corrupt data: %r", d)
            return None, None, None

    # ── MainWindow toolbar layout (QMainWindow.saveState) ─────────────────────

    def save_toolbars(self, state: bytes) -> None:
        raw = self._load_raw()
        raw[_TOOLBARS_KEY] = base64.b64encode(state).decode("ascii")
        self._write(raw)
        _log.debug("save [%s] %d bytes", _TOOLBARS_KEY, len(state))

    def load_toolbars(self) -> bytes | None:
        """The saved toolbar layout; None when missing or damaged."""
        value = self._load_raw().get(_TOOLBARS_KEY)
        if not isinstance(value, str):
            _log.debug("load [%s] → not found", _TOOLBARS_KEY)
            return None
        try:
            return base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError):
            _log.debug("load [%s] → corrupt data: %r", _TOOLBARS_KEY, value)
            return None
