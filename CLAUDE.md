# Mode
`full-en` — code and all communication in English.

# Project: PBRenamer
GUI batch file renamer. Python 3.12+, PySide6 (Qt6), src layout.
Publisher: PBMou | Author: Marcel Spock <mrspock@cardolan.net> | License: GPLv3

## Stack
- GUI: PySide6; UI layouts hand-written in `*_ui.py`
- Tests: pytest + pytest-qt (`qtbot`; never instantiate `QApplication` manually)
- Docs: Sphinx + sphinx-rtd-theme (ReadTheDocs)
- Lint: ruff (line-length 88, target py312)
- Env: pixi (conda-forge channel) — `make venv`; environments stored under `~/PIXI/` (global `detached-environments` config), not `.pixi/`
- Packaging: PyInstaller (`pbrenamer.spec`) — `make dist`
- CI/CD: `.github/workflows/ci.yml` — test → hooks → build (3 OS) → release on semver tag

## Layout

```
src/pbrenamer/
├── __main__.py      CLI entry point: parser, headless run, GUI start
├── core/            pure logic, no UI (filetools.py: listing, rename engine)
├── platform/        all OS-specific code (dirs, fs, desktop integration,
│                    file_open.py for macOS Finder opens, open_with, trash,
│                    shell_completion.py: shtab, optional dependency)
├── ui/              widgets; *_ui.py are hand-written layouts — edit freely
├── locale/          .po catalogues (+ .pot); .mo are build outputs
├── resources/       icons
└── xdg.py           compat shim → platform.dirs (do not import directly)

tools/po_check.py    inspect .po files — use instead of grep/msgfmt
pbrenamer.spec       PyInstaller spec (macOS Info.plist document types)
pixi.lock            pinned lockfile — commit this
```

## Key conventions
- All OS-specific code goes in `src/pbrenamer/platform/`. Never import `xdg.py` directly.
- A path to open (CLI `PATH`, macOS `QFileOpenEvent`) goes through `core.filetools.split_start_path()`: a folder is shown, a file is selected in its folder (`MainWindow(start_file=…)` / `MainWindow.open_path()`).
- `*_ui.py` are **committed source files** — hand-written UI layouts; edit directly.
- Conflict detection in `_refresh_conflicts()` uses `platform.fs.conflict_key()` and `platform.fs.same_file_path()` for case-insensitive filesystem support.
- `make dist` calls `translate` first; CI compiles `.mo` then runs PyInstaller directly.
- **Never run/test PBRenamer against the real user config.** Always pass `--config-dir <scratch-dir>` (see `__main__.py`, wired to `_settings.configure(Path(...))`) for any manual CLI/GUI run — a prior session overwrote the real config this way.

## Translations

Catalogues: `src/pbrenamer/locale/<lang>/LC_MESSAGES/pbrenamer.po` for `de`, `en`, `es`, `fr`, `it`, `ru`, `vi`, `zh_CN` (+ `pbrenamer.pot`) — `.po` committed; `.mo` are git-ignored build outputs (`make translate`, CI compiles them).
Strings, including UI ones in the hand-written `*_ui.py`: wrap with `_("…")`, extracted automatically.

**After any user-visible string change:**
1. `make translate` — updates `.pot`, merges `.po`, compiles `.mo`
2. Fill every new `msgstr ""` in all `.po` files (keyboard shortcuts stay empty); non-`en`/`fr` entries get the `# ==AUTO== Automatically translated` comment
3. `make translate` again to compile the filled entries
4. Verify: `python tools/po_check.py --empty` — only shortcut msgids should remain untranslated

`msgstr ""\n"continued…"` is multi-line syntax, not an empty string. A truly empty msgstr is followed by a blank line with nothing after the `""`.

New language: `make new-lang LOCALE=de`, translate all `msgstr`, then `make translate`.

### User guide translations

Only the narrative pages (`docs/index.rst`, `docs/user_guide.rst`, and the `docs/appendices/index.rst` chapter page) are translated, into the same 7 languages as the app; `api.rst`, `changelog.rst` and the technical appendices under `docs/appendices/` (e.g. `pbpicat_merge.rst`) stay English. Catalogs: `docs/locale/<lang>/LC_MESSAGES/{index,user_guide,appendices/index}.po` (sphinx-intl, one per page; `.mo` built by Sphinx, not committed). The narrative page list is `DOCS_NARRATIVE` in the Makefile.

**After any change to a narrative page:**
1. `make docs-translate` — extracts the pages and merges every `docs/locale/*/…/*.po`
2. Translate every new or changed `msgstr`; non-fr entries get the `# ==AUTO== Automatically translated` comment; reuse the UI labels of the app catalogs for menu and button names
3. Keep inline markup intact (``` `` ```, `**`, `:ref:`, URLs, trailing `::`); in `zh_CN`, separate markup from adjacent CJK text or `（` with an escaped space `\ `
4. Verify: `make docs-stats` (all translated), then `make docs LANG=<lang>` with no warning on the narrative pages

## System constraints
- Platform: linux-64 (also osx-64, osx-arm64, win-64 via the CI build matrix)
- pixi: 0.76.1 — channel **conda-forge only** (never use `defaults`)
- Python: 3.12.13
- PySide6: 6.11.1
- pytest: 9.1.1 | pytest-qt: 4.5.0 | pytest-cov: 7.1.0
- Sphinx: 9.1.0 | sphinx-rtd-theme: 3.1.0 | sphinx-autobuild: 2025.8.25
- ruff: 0.16.1
- pre-commit: 4.6.1
- gh (GitHub CLI): 2.97.0
- pyinstaller: 6.21.0
