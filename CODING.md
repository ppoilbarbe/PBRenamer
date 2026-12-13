# Developer Guide

This document covers everything you need to contribute to PBRenamer.
For user-facing information see [README.md](README.md).

## Tech stack

| Layer        | Technology                                                                  |
| ------------ | --------------------------------------------------------------------------- |
| Language     | Python 3.12+                                                                |
| GUI          | PySide6 (Qt 6 official Python binding)                                      |
| UI design    | Hand-written `*_ui.py` (no Qt Designer)                                     |
| Tests        | pytest + pytest-qt                                                          |
| Linter       | ruff (line-length 88, target py312)                                         |
| Metrics      | ruff complexity rules + radon + lizard (`make metrics`)                     |
| Docs         | Sphinx + sphinx-rtd-theme (ReadTheDocs)                                     |
| Package mgr  | pixi — **conda-forge only**                                                 |
| Build        | Hatchling (`pyproject.toml`, `hatch_build.py`)                              |
| Packaging    | PyInstaller (`pbrenamer.spec`)                                              |
| PyPI publish | `build` + `twine` (`make pypi-build` / `publish-pypi` / `publish-testpypi`) |
| CI/CD        | GitHub Actions                                                              |

## Project layout

```text
PBRenamer/
├── src/pbrenamer/
│   ├── __init__.py       version / author metadata
│   ├── __main__.py       CLI entry point: parser, headless run, GUI start
│   ├── argparse_qt.py    argparse integration for Qt CLI options
│   ├── i18n.py           gettext bootstrap and language selection
│   ├── migration.py      one-time migrations into profiles (1.x settings, …)
│   ├── profiles.py       profiles: named sets of per-workflow settings
│   ├── settings.py       application preferences; configure() overrides the config dir
│   ├── status.py         configuration status printed by --status (YAML)
│   ├── core/             pure logic, no UI: listing, rename planner and engine,
│   │                     replacement fields, rename schema, metadata readers,
│   │                     sidecar grouping, image operations, undo, conversion tables
│   ├── platform/         all OS-specific code (see Platform abstraction below)
│   ├── ui/               widgets and dialogs; *_ui.py are hand-written layouts
│   ├── locale/           .po catalogues (+ .pot); .mo are build outputs
│   └── resources/        bundled icons and other resources
├── tests/                pytest suite, one file per module (see Testing below)
├── docs/                 Sphinx documentation (+ docs/locale/ translations)
├── tools/                developer scripts (version bump, changelog extraction,
│                         .po inspection, commit-message check, …)
├── hooks/                PyInstaller runtime hooks
├── .github/workflows/    CI pipeline (ci.yml)
├── pyproject.toml        project metadata, tool configuration, pixi env/deps
├── pixi.lock             pinned lockfile (committed)
├── Makefile              development task runner (make help)
├── pbrenamer.spec        PyInstaller build spec
└── hatch_build.py        Hatchling hook: compiles .po → .mo into the wheel
```

## Setup

### 1. Create the pixi environment

```bash
make venv
```

Installs pixi itself if not already present, then resolves Python 3.12, PySide6
(+ Qt Designer), pytest, Sphinx, ruff, PyInstaller, `build`/`twine` (PyPI),
Babel/Pillow/mutagen/pymediainfo (metadata fields), and the GitHub CLI from
**conda-forge** only. No activation step is needed — `make <target>` runs every
tool through `pixi run` automatically. For an interactive shell with the
environment activated, use `pixi shell`.

By default the environment lives under `<repo>/.pixi/` (gitignored). Pixi's
global `detached-environments` config can relocate it elsewhere on a given
machine (`pixi config set --global detached-environments <path>`) — a
per-machine setup, not something `make venv` does for you.

### 2. Install the package in editable mode

```bash
make install   # pip install -e ".[dev]"  +  pre-commit install
```

### Running without pixi

Set `NOCONDA` to bypass pixi wrapping entirely. Every tool (`python`, `pytest`,
`ruff`, `sphinx-build`, …) must then be available on your `PATH`:

```bash
make test NOCONDA=1          # one-off override on the command line
export NOCONDA=1 && make lint test   # for the whole shell session
```

`make venv` and `make venv-update` always invoke `pixi` directly and are
unaffected by `NOCONDA`.

## Daily workflow

| Task                           | Command                       |
| ------------------------------ | ----------------------------- |
| Run the application            | `make run`                    |
| Run tests                      | `make test`                   |
| HTML coverage report           | `make coverage`               |
| Code metrics HTML report       | `make metrics`                |
| Lint & style check             | `make lint`                   |
| Auto-format                    | `make format`                 |
| Run all pre-commit hooks       | `make hooks`                  |
| Update translations            | `make translate`              |
| Sync app icon                  | `make update-icons`           |
| Build standalone binary        | `make dist`                   |
| Build source archive           | `make srcdist`                |
| Build docs                     | `make docs [LANG=fr]`         |
| Live-reload docs               | `make docs-live [LANG=fr]`    |
| Build PyPI wheel + sdist       | `make pypi-build`             |
| Publish to TestPyPI            | `make publish-testpypi`       |
| Publish to PyPI                | `make publish-pypi`           |
| Verify latest TestPyPI release | `make verify-testpypi`        |
| Verify latest PyPI release     | `make verify-pypi`            |
| Remove build artifacts         | `make clean`                  |
| Bump patch version             | `make bump-patch`             |
| Bump minor version             | `make bump-minor`             |
| Bump major version             | `make bump-major`             |
| Force a specific version       | `make bump-set VERSION=x.y.z` |

Run `make` (or `make help`) to see all targets with descriptions.

## Coding conventions

- **Language**: English — all identifiers, comments, docstrings, and commit
  messages must be in English.
- **Style**: enforced by `ruff` (line length 88, target Python 3.12).
- **Type hints**: required on all public functions and methods.
- **Comments**: only when the *why* is non-obvious. No narration of what the
  code obviously does; no multi-line comment blocks.
- **No gold-plating**: implement only what the task requires; no speculative
  abstractions or backward-compatibility shims.
- **Configuration compatibility**: every operation that converts the
  configuration of an earlier version (in `migration.py`, or when a file is
  read) gets a paragraph in [COMPATIBILITY.md](COMPATIBILITY.md), under the
  heading of the version that introduces it (most recent first); add the
  version that removes it to its heading when it is removed.

### Replacement engine — multi-meta mode

`replacement.substitute()` detects whether a template mixes fields from
more than one file-type namespace (`im:`, `vi:`, `au:`, and any future
additions declared in `_META_READERS`).

| Condition | Behaviour |
| --- | --- |
| Single namespace only | Strict: absent field + no default → `FieldResolutionError` (file flagged red) |
| Multiple namespaces | Lenient: a field whose namespace doesn't match the current file silently contributes `""` |

An explicit `default` always takes priority over the lenient behaviour.

To add a new file-type namespace, register its reader in `_META_READERS`
(in `replacement.py`). `_FILE_META_PREFIXES` is derived from that dict
automatically, so the multi-meta logic applies to the new namespace for free.

## UI layout files (`*_ui.py`)

UI layouts are hand-written Python files (`*_ui.py`) committed alongside the
business-logic files. There is no Qt Designer step.

- Edit `*_ui.py` directly — they are ordinary source files.
- Use `_()` for all user-visible strings; pybabel extracts them automatically.
- Each file exposes a single `Ui_*` class with a `setupUi(widget)` method.
- Import via composition: `self._ui = Ui_MainWindow(); self._ui.setupUi(self)`.
  Never use multiple inheritance.

## Platform abstraction (`pbrenamer/platform/`)

All OS-specific code (system calls, file locations, desktop integration) must
live in this package. Each module exposes one cross-platform API (directories,
filesystem case sensitivity, locale, bookmarks, trash, open with, desktop
integration, shell completion, self-update…) and picks the OS implementation at
run time; a large per-OS implementation goes into a private module
(`_open_linux.py`, `_desktop_windows.py`, …) imported only from its public module.

Two helpers matter to most of the code:

- `AppDirs(name)` (`dirs.py`) resolves the config/data/cache directories: XDG on
  Linux, `~/Library` on macOS, `%APPDATA%` on Windows.
- `conflict_key()` and `same_file_path()` (`fs.py`) compare names the way the
  filesystem does, case-insensitive ones included (`is_case_sensitive()` probes
  it once per directory and caches the result).

## Internationalisation (i18n)

Translatable strings are wrapped with `_()` (installed into builtins by
`i18n.setup()`). On startup, `setup()` also loads Qt's own translation
catalogue (`qtbase_<lang>.qm`) so that built-in dialog buttons (`OK`,
`Cancel`, `Yes`, `No`, …) are translated automatically.  The full toolchain:

```text
Python source + *_ui.py
       │
       ▼ pybabel extract
  locale/pbrenamer.pot          ← template (not committed)
       │
       ▼ pybabel update / pybabel init
  locale/<lang>/LC_MESSAGES/pbrenamer.po   ← human-edited, committed
       │
       ▼ pybabel compile
  locale/<lang>/LC_MESSAGES/pbrenamer.mo   ← binary catalogue, gitignored (rebuilt on demand)
```

`.mo` files are **not** committed — they're rebuilt wherever they're needed:
`make translate` compiles them locally, CI runs an explicit `pybabel compile`
step before the `test` and `build` jobs (which don't go through Hatchling),
and the `hatch_build.py` build hook compiles them into the wheel when
building for PyPI (`make pypi-build`).

To inspect `.po` files (statistics, untranslated entries, pattern search) use
`tools/po_check.py` — never `grep` or `msgfmt`, both break on multi-line entries.

Run `make translate` to regenerate everything for all languages listed in
`PO_LOCALES` (Makefile). The application discovers available languages at
runtime by scanning `locale/*/LC_MESSAGES/pbrenamer.mo`; no code change is
required when a new language is added.

### Adding a new language

**1. Generate the template** (only needed once, or when new strings were added):

```bash
make translate
```

**2. Scaffold the new locale** with the dedicated target:

```bash
make new-lang LOCALE=de      # replace 'de' with the BCP-47 language code
```

This runs `pybabel init` to create
`src/pbrenamer/locale/de/LC_MESSAGES/pbrenamer.po` pre-filled with all
message IDs.

**3. Translate the `.po` file**

Open the generated file in a PO editor (e.g. Poedit, Lokalize, or any text
editor). Translate every `msgstr`. Pay special attention to two entries:

| msgid | What to put in msgstr |
| --- | --- |
| `language_name` | The language's own name, e.g. `Deutsch` — used in the Settings dialog |
| All UI strings | Faithful translations |

#### 4. Register the new locale

Add the language code to `PO_LOCALES` in `Makefile`:

```makefile
PO_LOCALES := en fr de
```

#### 5. Compile and verify

```bash
make translate          # updates the .po and compiles the .mo
make run                # open Settings → Language to check the new entry
```

#### 6. Commit

```bash
git add src/pbrenamer/locale/de/
git commit -m "i18n: add German (de) translation"
```

Only `.po` files go into version control — both `.pot` and `.mo` are
gitignored generated artifacts, rebuilt on demand (see the toolchain diagram
above).

## Testing

```bash
make test               # full suite — terminal coverage report
make coverage           # full suite + HTML report in htmlcov/index.html
pytest -k test_foo      # run a single test by name
pytest --no-cov         # skip coverage instrumentation
```

Tests live in `tests/`, one `test_<module>.py` file per module or widget
(`test_platform_<module>.py` for `platform/`). Fixture files (sample media,
PBRenamer 1.x and PBPicat configurations) are in `tests/data/`. Slow tests are
marked `perf`, live in `tests/perf/`, and are excluded by default
(`make perf` runs them).

Use `qtbot` from `pytest-qt` for all widget interactions.
Never instantiate `QApplication` manually — `pytest-qt` manages it.

### Code metrics

```bash
make metrics            # report in build/metrics/index.html
```

`tools/code_metrics.py` measures `src/pbrenamer` with three tools and one
check of its own:

- **ruff**, complexity rules only: `C901` (cyclomatic complexity over 10),
  `PLR0911` (returns), `PLR0912` (branches), `PLR0913` (arguments) and
  `PLR0915` (statements). These rules are not part of `make lint`.
- **radon**: cyclomatic complexity and its A–F rank for every function (radon
  also counts boolean operators and comprehensions, so its value can be
  higher than ruff's), maintainability index and Halstead metrics per module.
- **lizard**: cognitive complexity (SonarSource: how hard a function is to
  follow, nesting weighing more than a flat series of cases) and nesting
  depth per function, and the duplicated blocks (70 tokens or more, names and
  literals ignored). Caution: a long chain of `if key == …: return …` reads
  at a glance but scores high, cognitive and cyclomatic alike; the method
  counts a `match` once, but every `if` of a chain and every nested
  conditional expression. Write such a dispatch as a table (see
  `core/video_meta.py`) or a `match`.
- **Shared keys**: the pairs of modules using at least five of the same string
  keys (`cfg["separator"]`, `{"case": …}`, `"filter" in cfg`,
  `cfg.get("mode")`) with no module holding them for both: neither imports the
  other, and no module they both import has those keys. Each then keeps its
  own copy of a data format, and a key added on one side is easily forgotten
  on the other, as with the named saves read in three places until #27. A
  copy-paste detector misses this, since the code differs. The fix is one
  module owning the format, used by both. Two known pairs remain, by design:
  `migration.py` / `settings.py` (migration knows the old keys) and
  `audio_meta.py` / `video_meta.py` (same field names, separate formats).

The *hotspots* are the functions with a cognitive complexity of 15 or more, of
rank C or worse (cyclomatic complexity 11 or more) or flagged by ruff, hardest
to follow first, with the number of commits on their file over
the last six months and the file's line coverage, read from the
`coverage.xml` that `make test` writes (run it first). A complex function in a
file that changes often or is poorly tested is the riskiest. The report is
information only: the command never fails on what it finds. `index.html` has
sortable tables; `metrics.json` holds the raw data and `summary.md` a short
summary.

### Test isolation

`conftest.py` provides two fixtures:

- **`config_dir`** (named, session-scoped per test): calls `settings.configure(tmp)`
  to redirect all config I/O to a fresh temporary directory; yields the path so
  tests that need to read/write config files directly can request it.
- **`_isolated_config`** (autouse): depends on `config_dir`; ensures isolation
  without the test knowing about it.  Teardown calls `settings.configure()` to
  restore the platform default.

The directory is created with `tmp_path_factory.mktemp()` so it lives outside
the test's own `tmp_path`, avoiding false entries in directory-listing tests.

Tests that need a custom config path (e.g. writing a known QSettings value
before asserting) request `config_dir` explicitly.

## Packaging (`make dist`)

`make dist` runs `translate` (to ensure `.mo` files are current) then calls
PyInstaller with `pbrenamer.spec`.

The artifact name embeds version and platform so builds for different OSes can
coexist in the same directory:

| Platform | Output |
| --- | --- |
| Linux | `dist/pbrenamer-<ver>-linux-x86_64` |
| Windows | `dist/pbrenamer-<ver>-windows-x86_64.exe` |
| macOS | `dist/pbrenamer-<ver>-macos-arm64.app` |

The version is read from `pyproject.toml` at spec-evaluation time.
PyInstaller cannot cross-compile; each platform must build natively.

`make srcdist` builds a plain source archive instead
(`dist/pbrenamer-<ver>-src.tar.gz`, via `git archive`) — both `dist` and
`srcdist` derive `<ver>` from `tools/git_version.sh` (the exact Git tag when
`HEAD` is tagged and the tree is clean, else `dev`).

## Publishing to PyPI

Unlike `dist`/`srcdist`, the PyPI targets always use the static
`project.version` from `pyproject.toml` (via `make bump-*`) — never `dev`,
since PyPI permanently reserves whatever version number is uploaded.

| Target | Effect |
| --- | --- |
| `make pypi-build` | Builds wheel + sdist into `dist/pypi/` via `python -m build` (separate from `dist/` to avoid mixing with the PyInstaller executables and `srcdist`'s archive) |
| `make publish-testpypi` | `pypi-build` then `twine upload --repository testpypi` |
| `make publish-pypi` | `pypi-build` then `twine upload` to the real PyPI — asks for an explicit `yes` confirmation first (irreversible: PyPI never allows re-uploading the same version) |
| `make verify-testpypi` / `make verify-pypi` | Install the latest published release into a throwaway venv, run `pbrenamer $(ARGS)` (default `--version`) as a smoke test, then remove the venv — cleanup always runs, even on failure |

`twine` reads credentials from `~/.pypirc` (`chmod 600`, two sections —
`[pypi]` and `[testpypi]`, both with `username = __token__` and a project API
token as `password`) or the `TWINE_USERNAME`/`TWINE_PASSWORD` environment
variables. TestPyPI and PyPI are separate accounts with separate tokens.

Since `.mo` catalogues are gitignored (see [Internationalisation](#internationalisation-i18n)),
the `hatch_build.py` Hatchling build hook compiles them from the committed
`.po` sources at wheel-build time and force-includes the result — without
it, a PyPI install would ship with no translations
(`i18n.available_languages()` discovers languages by globbing `.mo` files).
The hook only runs for the `wheel` target; `babel` is a `[build-system]
requires` dependency so it's available in the isolated build environment.

## CI/CD (`.github/workflows/ci.yml`)

The pipeline runs on every push and pull request:

```text
push / PR
  ├── test            (ubuntu) ──┐
  ├── hooks           (ubuntu) ──┤
  ├── commit-messages (ubuntu)   │   ← not on tags
  ├── metrics (ubuntu, needs: test)  │   ← never fails the run
  └── docs   (ubuntu, needs: test) ──build ──┬── release       ← semver tags only
                              ├── linux      └── close-issues  ← push to main only
                              ├── windows        (needs every other job)
                              └── macos
```

`test` and `build` each run an explicit `pybabel compile` step before
running the suite / calling PyInstaller — neither goes through Hatchling, so
neither picks up `.mo` files any other way (they're gitignored, not
committed). `build` calls PyInstaller directly (not `make dist`), which
avoids GNU Make / gettext portability issues on Windows runners. `*_ui.py`
files are committed source and require no compilation step.

The `release` job runs only on tags matching `v[0-9]*.[0-9]*.[0-9]*`. It
downloads all three build artifacts, extracts the corresponding entry from
`CHANGELOG.md` (via `tools/extract_changelog.py`), and creates a GitHub
release with the three binaries attached. It does **not** publish to
PyPI — that's a manual step (`make publish-pypi`), not currently wired
into CI.

The `metrics` job runs `make metrics` on the full history, with the
`coverage.xml` of the `test` job (passed as the short-lived `coverage-xml`
artifact). It is information only (`continue-on-error`): its summary is shown
on the run page and the HTML report is the `code-metrics` artifact.

### Closing tickets: `Ticket-done:`

Do not use GitHub's closing keywords (`fixes #12`, `closes #12`…) in commit
messages: GitHub closes the issue as soon as the commit reaches `main`,
whatever the CI result. Add instead a line starting with `Ticket-done:` to
the commit message:

```text
Conversion tables for replacement fields

Ticket-done: #21, #24
```

The `close-issues` job runs after every other job has passed, on pushes to
`main` only. It reads the commits since the last successful run on `main`
(so a push whose CI failed or was cancelled is caught up by the next
successful one) and closes each open issue listed in their `Ticket-done:`
lines, with a comment giving the commit and the CI run. A plain `#21`
anywhere else in the message only links the commit to the issue.

The syntax is checked by `tools/check_commit_msg.py`, which rejects a GitHub
closing keyword followed by an issue reference (`Fixes #12`, `closed
owner/repo#12`, `resolves GH-12`, an issue URL; a bare `Fix crash when…` is
fine) and any `Ticket-done` line not written exactly `Ticket-done: #12` or
`Ticket-done: #12, #15` at the start of the line. It runs:

- locally, as a pre-commit hook at the `commit-msg` stage
  (`default_install_hook_types` makes `pre-commit install`, hence
  `make install`, register it);
- in CI, in the `commit-messages` job, on the pushed commits (or those of the
  pull request) and on the pull request title and description, which GitHub
  also reads for closing keywords on merge. This catches what the local hook
  did not see: hook not installed, `git commit --no-verify`, rebased commits.
  A pull request description edited afterwards is only checked on its next
  push.

## Releasing

1. Bump the version with the appropriate target — both `pyproject.toml` and
   `src/pbrenamer/__init__.py` are updated atomically:

   ```bash
   make bump-patch                  # 1.2.3 → 1.2.4
   make bump-minor                  # 1.2.3 → 1.3.0
   make bump-major                  # 1.2.3 → 2.0.0
   make bump-set VERSION=1.5.0      # jump to an arbitrary version (must be > current)
   ```

2. Add an entry to `CHANGELOG.md` (Keep a Changelog format: `## [x.y.z] - YYYY-MM-DD`).
3. Commit and push: `git add -p && git commit -m "Release vX.Y.Z"`.
4. Tag and push: `git tag vX.Y.Z && git push --tags`.

The CI pipeline takes over: it runs tests, builds the three platform binaries,
and creates the GitHub release automatically with the changelog text as body.

### Publishing the release to PyPI

Not automated — run manually, after the GitHub release above (see
[Publishing to PyPI](#publishing-to-pypi) for what each target does and how
`~/.pypirc` is set up):

```bash
make verify-testpypi      # optional dry run against the *previous* release, if any
make publish-testpypi
make verify-testpypi      # confirm the new version installs and runs
make publish-pypi         # asks for explicit confirmation — irreversible
make verify-pypi
```

## License

GPLv3 — all contributions must be compatible with this license.
Copyright © 2026 PBMou — Marcel Spock <mrspock@cardolan.net>
