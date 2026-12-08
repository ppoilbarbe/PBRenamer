"""Tests for pbrenamer.resources."""

from __future__ import annotations

import os
from pathlib import Path


class TestResourcesPath:
    def test_returns_string(self):
        from pbrenamer.resources import path

        result = path("icons/app.png")
        assert isinstance(result, str)

    def test_path_ends_with_name(self):
        from pbrenamer.resources import path

        result = path("icons/app.png")
        assert result.endswith("icons/app.png")

    def test_path_is_absolute(self):
        from pbrenamer.resources import path

        result = path("something.txt")
        assert os.path.isabs(result)

    def test_path_parent_exists(self):
        from pbrenamer.resources import path

        result = path("icons/app.png")
        # The resources directory itself must exist
        assert Path(result).parent.parent.exists()
