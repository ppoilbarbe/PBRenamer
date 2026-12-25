# Changelog

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **Renaming modes** setting in **Profile configuration…**: **All** (default), **By
  pattern** or **By schema**. The tab of the disabled mode can still be opened, but its
  content is disabled, a message in red says why, and nothing can be previewed or
  renamed from it; the profile always opens on the other tab. **Template** and the
  insertion of metadata fields follow the setting. The command line is not concerned
  (#39).
- **CI**: failed jobs are re-run automatically when GitHub had no runner
  available (frequent with macOS arm64), up to 10 attempts in total.

## [2.10.0] - 2026-12-23

### Added

- `{event}` replacement field, for every file type and search mode: its text is typed
  in the new **Event** field of the Pattern tab, or given with `--event` on the command
  line, so that one replacement pattern serves several series of files. It cannot
  contain `/` or `\`; when empty, the field is absent (its default applies) (#36).
- **Redate…** can give each image the date it was taken or scanned, read from its
  metadata instead of evenly spaced dates: XMP sidecar first, then EXIF
  (`DateTimeOriginal` / `DateTimeDigitized`, with `OffsetTime*` and `SubSecTime*`),
  then embedded XMP; raw and HEIF images through pyexiv2 when it is installed. Files
  without such a date are left unchanged, a sidecar gets the date of its main file, and
  this mode also works with **Recursive**. The dialog remembers the last mode and date
  used.
- **Extension case** setting in the *Extension Normalization* tab of the settings:
  **Unchanged** (default, the former behaviour), **Lowercase** or **Uppercase**. The
  *Normalize extension* mode (`--ext-mode normalize`) applies it after the table, to
  every extension, listed in the table or not. It is shown by `--status` as
  `extension_normalization_case`.

### Changed

- **Redate…** is available from one file on, also in the evenly spaced mode, where a
  single file gets the start date (the end date is then disabled), and no longer
  refuses to open in **Recursive** mode, where only the metadata mode is offered.
- Package metadata: the development status is now "Production/Stable" instead of
  "Alpha".
- Tests: pytest no longer lists each test by default; `make test ARGS="-v"` (or any
  other pytest option, also with `make coverage`) brings the list back.
- The "Preview: … item(s), mode=…" message, written at each preview refresh, is now
  logged at DEBUG level instead of INFO.
- Image viewer: when the zoom shows only part of the image (actual size, fit width or
  height, custom zoom), going to another file keeps the same spot in view, in
  proportion to the image size, instead of centring the view; a detail can be compared
  from photo to photo without looking for it each time.

### Fixed

- The preview was slow on large folders of photos with `{im:…}` fields (about 3 s for
  1,500 photos at each change of the event, of the pattern or of the selection): the
  header of each image is now read once and kept until the file changes, and
  `{newnum}` lists the destination folder once per preview instead of once per
  series. Such a change now takes about 0.4 s. A change is noticed even when the file
  keeps its dates and size (status change date on Linux and macOS; rotations and EXIF
  resets made by PBRenamer on every system), and **Refresh** (F5) reads the metadata of
  the images again.
- The metadata panel was empty for an image that exiv2 refuses to open (e.g. a damaged
  Canon maker note): its EXIF and IPTC tags are now read with Pillow instead, and its
  XMP sidecar is still shown.
- Extending a selection with Shift (click or keyboard) could also select the file before
  the first one, or leave the first one out, when that file was scrolled out of view and
  the list showed thumbnails together with sidecars, whose rows are smaller (#37).
- The warning icon of a naming conflict took the size of the thumbnails when they are
  shown, and enlarged the rows without a thumbnail. It now has at most the toolbar icon
  size and the height of its row, which it never enlarges (#38).

## [2.9.0] - 2026-12-18

### Added

- `{im:width}` and `{im:height}` fields: pixel size of an image as displayed, read from
  the image header (with or without EXIF), swapped for a quarter-turn EXIF orientation
  (#32).

### Changed

- Rotations and EXIF orientation resets (and their undo) keep the dates of the files.
  After a rotation, the EXIF pixel size tags of the image (`ImageWidth` / `ImageLength`,
  `ExifImageWidth` / `ExifImageHeight`) are set to its new size, when the file has them
  (#33).
- Build: pixi is pinned to 0.86.0 (CI and pre-commit), and the osx-arm64 platform is
  declared with `subdir`, which pixi 0.86 requires.

### Removed

- The one-time import of the PBPicat configuration (catalogues as profiles, "Open with"
  applications, viewer options) and the "Migrating from PBPicat" chapter of the user
  guide (#35).

### Fixed

- Renaming a selection after changing **By date** or **Reversed** numbered the files in
  their former order instead of the new list order. More generally, the renaming of a
  selection now always follows the list order, not the order the rows were selected in
  (#29).
- Video fields (`{vi:…}`) resolved on numbered photos (`photo_0001.jpg`,
  `photo_0002.jpg`…), which MediaInfo reads as an image sequence, i.e. a video (#30).
  Each file is now read on its own, and an image is never treated as a video.
- Naming conflicts were invisible on selected rows, the red text being painted with the
  selection colors (#31). A conflicting row now also shows a warning icon in the Preview
  column, with the reason as tooltip: same new name as another file, or a file with this
  name already exists.
- The file information window was not refreshed after a rotation or an EXIF orientation
  reset of the file it shows (e.g. `{im:width}` / `{im:height}` kept their old values). It
  now follows the file list exactly like the image viewer, through the same mechanism
  (#34).

## [2.8.0] - 2026-12-13

### Added

- The selection of each folder visited is remembered and restored when coming back to it,
  until PBRenamer closes (#22). Changing the sidecar mode or the profile forgets every
  remembered selection. New profile option **Remember the selection of each folder**
  (*Display* tab), on by default.
- **Redate…** (File menu and file list context menu): gives the selected files, or every
  listed file, evenly spaced modification dates in the order of the list (#24). The start
  date, and either the end date or a fixed step (in seconds, minutes, hours or days), can
  be chosen. In sidecar mode, sidecars are dated right after their main file. Undoable;
  not available in recursive mode.
- Optional **Date** column in the file list, after the preview: modification date in local
  time, down to the millisecond (#24). Off by default; shown with the new **Dates** checkbox
  of the option bar or the **Show the date column** profile option (*Display* tab).
- Shortcuts can be named: **Add as shortcut…** (folder tree context menu) asks for the
  name, the folder name by default, and the *Edit Shortcuts* dialog renames the selected
  shortcut with **Rename…** or a double click.
- **File** and **Images** toolbars: buttons for the actions of the File and Images menus,
  icon only, the tooltip giving the action and its shortcut (#26). Hidden by default, shown
  from **Tools ‣ Toolbars**; they can also stand on the left or right side of the window.
  Their icons follow the **Toolbar icon size** setting. **Orphan sidecars…** is now
  enabled or greyed out as soon as the folder is listed, not only when a menu opens.
- `make metrics`: code metrics report (ruff complexity rules, radon and lizard) in
  `build/metrics/index.html`: complexity (cyclomatic and cognitive), maintainability,
  duplicated code, modules each keeping their own copy of a data format (same keys,
  no common module), and the most complex functions with the commits on their file and
  its coverage. A CI job publishes it as the `code-metrics` artifact, without ever
  failing the run.
- `COMPATIBILITY.md`: the operations PBRenamer performs to read the configuration of
  earlier versions (and of PBPicat) since 2.0, with the version that introduced each one
  and, once removed, the version that removed it.

### Changed

- The options above the file list are grouped in four toolbars, **Display**, **Sort**,
  **Renaming** and **Filters**, that can be moved to another row or to the bottom of the
  window (#25). **Tools ‣ Toolbars**, also offered by a right click on a toolbar or on the
  menu bar, hides or shows the first three and **Reset** restores the default layout. The
  layout is saved with the window, for every profile; the option values stay in the
  profile. When the window is too narrow, the last options of a toolbar are reached from
  the arrow button at its end. The default window width goes from 1100 to 1200 pixels so
  that the four toolbars fit on one row.
- The user-defined shortcuts (**Shortcuts** menu) belong to the profile: each profile has
  its own `shortcuts.json`, and `--status` lists them under each profile instead of in the
  application settings. At start-up, while the `shortcuts.json` shared by every profile up
  to 2.7 exists at the top of the configuration directory, it is copied into every profile
  (hidden ones included) that has no shortcuts of its own, then deleted; if a copy fails,
  it is kept and the copy is tried again at the next start.
- The main window and the file list are split into smaller modules (#27): the directory
  tree and the **Shortcuts** menu, the renaming actions and the **Profile** menu leave
  `ui/main_window.py`; drag and drop, the sidecar groups, the sidecar filter and the
  remembered selections leave `ui/file_list.py`. No change in behaviour.
- The video metadata reader (`core/video_meta.py`) gets each field from a table of
  fields and readers instead of a chain of tests. Same values.
- `CODING.md`: the *Project layout*, *Platform abstraction* and *Testing* sections
  describe directories and conventions instead of listing every file, which had
  left them out of date.

### Removed

- `pbrenamer.xdg`, a compatibility re-export of `XdgDirs` (the Linux directory
  resolver) that nothing imported; code uses `pbrenamer.platform.AppDirs`.

### Fixed

- Command line, `--saved`: the save's **Case-insensitive** option and file filter are
  now applied, as in the window (#27).
- A named save with an invalid value (hand-edited `saves.json`) no longer stops the
  command line or the window: the invalid value is ignored, with a warning in the log
  (#27).
- German: the title of the *Edit Shortcuts* dialog spoke of keyboard shortcuts
  (*Tastenkürzel*) instead of folder shortcuts (*Verknüpfungen*), as in the menu.
- In a folder of more than 1000 files, the preview of the last file alone was cut off
  ("IMG_…") (#28): Qt's column fitting skipped the last row. The file list now measures
  its columns itself.
- A file list column resized by hand keeps its width (it was reset by the next preview
  or listing) until another folder is shown (#28).
- `make docs-live LANG=fr` showed the English guide (#23): `LANG` is now honoured as in
  `make docs`. It also rebuilt endlessly, triggered by the files the build itself writes.
- Documentation, *Changelog* page: a word ending with `_` outside inline code (such as
  `IMG_…`) no longer breaks the build as a reference to an unknown target.

## [2.7.0] - 2026-12-08

Issues are now closed from commit messages by a `Ticket-done: #N` line (several issues:
`Ticket-done: #N, #M`), and only once the whole CI has passed on `main`. GitHub's closing
keywords (`fixes #N`, `closes #N`, `resolves #N`…) close the issue as soon as the commit is
pushed, whatever the CI result: they are now rejected by a pre-commit hook and by the CI. See
*Closing tickets* in `CODING.md`.

### Added

- Shell completion of the options, their values and the paths:
  `--print-completion {bash,zsh,tcsh}` prints the script,
  `--install-bash-completion` installs it for bash-completion, removed by
  `--uninstall-bash-completion`. Needs the optional `shtab` package (extra
  `completion`), included in the executables.
- Pre-commit: `actionlint` checks the GitHub Actions workflows.
- CI: a `Ticket-done: #N, #M` line in a commit message closes those issues once the whole CI
  has passed on `main` (commits read since the last successful run), with a comment naming the
  commit and the run.
- Pre-commit: a `commit-msg` hook rejects GitHub's closing keywords (`fixes #12`…), which close
  the issue on push whatever the CI result, and malformed `Ticket-done:` lines; the CI
  `commit-messages` job runs the same check on the pushed commits and on the pull request
  title and description.
- Conversion tables (#21): a replacement field converts its value through a table of the
  profile with the format `%table%`, optionally followed by a width: `{1:%months%}` turns
  `January` into `01`. A table ignores case and accents unless it is case sensitive. A value
  missing from the table is kept unchanged, or, when the table requires a match (the default),
  replaced by the field's default value, or flagged in red without one. Case and alignment
  apply to the result; dates and numbers are looked up in their default format. Tables are
  stored in `conversion_tables.json` in the profile folder and edited with
  **Profile → Conversion Tables…** (an action with its own icon); the dialog cannot be
  validated while a table holds duplicate or empty entries. Headless mode uses the tables of
  the selected profile.
  An invalid tables file (malformed JSON, duplicate table or entry, entries that match the same
  text, wrong types, unknown keys) is reported with the list of its problems: in a dialog at
  start-up and when switching profiles, and as an error of headless mode; no table is used
  until it is fixed. Opening the editor on such a file first warns that saving replaces it,
  the editor shows what could be read (duplicates highlighted), and saving keeps the previous
  file as `conversion_tables.json.bak`.

### Fixed

- Fields with a history (search, replacement, schema fields, sidecar filter, named save):
  typing the start of a history entry no longer completes it inline with the rest of that
  entry (case ignored), which made the preview and the Enter key use the history entry, as if
  the field had gone back to an earlier value. Matching history entries are offered in a popup
  instead.
- User guide: the syntax of the replacement fields is now a table, so its descriptions are
  translated (the former literal block stayed in English in every language).

## [2.6.0] - 2026-12-06

### Added

- Linux: the desktop entry installed by `--install-desktop-entry` declares the folder and file
  types, so the file manager offers PBRenamer in its *Open With* context menu; opening a file
  shows its folder with that file selected. An *Open with PBRenamer* action is also added at the
  top of the context menu of Nemo, Dolphin, Caja and PCManFM, since some file managers list under
  *Open With* only the applications declared for the exact type of a file. These actions are
  installed whatever file managers the machine has, as the home directory may be shared with
  other machines (NFS); restart Nemo (`nemo --quit`) to see its action. Run
  `pbrenamer --install-desktop-entry` again to update an installed entry.
- Windows: `--install-desktop-entry` adds an *Open with PBRenamer* entry to the Explorer context
  menu of files, folders and folder backgrounds (under *Show more options* on Windows 11),
  registers the application for *Open with* and creates a Start menu shortcut, for the current
  user without administrator rights; `--uninstall-desktop-entry` removes them.
- macOS: the application is offered in the Finder's *Open With* menu for folders and files, and
  accepts a folder or a file dropped on its Dock icon, at launch or while it is running; a file
  opens its folder with that file selected, as on the command line.

### Changed

- A file given as the positional argument (now `PATH`) opens its directory with that file
  selected, so that a rename only applies to it, in the GUI and in headless mode; it used to
  stand for its whole directory in the GUI. With `--select`, the file stays selected only if a
  glob matches it. A file that is not listed (list mode, filter) selects nothing: the GUI says so
  in the status bar, and headless mode renames nothing.

### Fixed

- `--install-desktop-entry` no longer claims on macOS and Windows that an installer already
  integrates the application: on macOS it says there is nothing to install.
- A `PATH` that does not exist is reported in the GUI status bar (its nearest existing parent
  folder is still shown); in headless mode it is an error instead of a Python traceback.

## [2.5.0] - 2026-11-28

### Added

- Schema tab: a *Resulting pattern* line under the fields shows the search and replacement
  patterns the schema produces (e.g. `{X} → {dest}/A/B/A_B_{newnum:03}`), updated as the fields
  and the video marker position change; empty while the schema is invalid.
- Schema tab: a tool button next to the destination shows the destination directory in the
  directory tree; it is disabled while that directory does not exist.
- Tools menu with *Undo stack…*: a non-modal window listing the content of the undo stack, most
  recent operation first, with its time and number of files (expand an operation to see its
  files). It is updated after every operation and every undo while it is open.
- Shortcut **Ctrl+Alt+O** for *Open with* the application last chosen for the type of the file,
  in the file list and in the image viewer; for a file whose type has no last application, it
  acts as *Open with…*.
- Settings: *Button icon size* sets the size of the icons of the buttons and tool buttons of the
  main window, with the same choices as *Toolbar icon size*: *System* (default, the style's
  button icon size) or 16 to 128 pixels. The change applies at once.

### Changed

- Schema tab: the *Browse…* button for the destination becomes a tool button with an icon.
- Schema tab: the Extension mode and the Sidecar mode checkbox apply to the schema as in the
  Pattern tab, instead of the forced lower-case extension and sidecar mode; *Modify extension*
  is not available there. Each tab remembers its own values, those of the Schema tab in the
  profile (lower case and sidecar mode on by default, the former behaviour). Without sidecar
  mode, a sidecar is filed and numbered as an ordinary file.
- Command line: `--ext-mode` (except `modify`) and `--sidecar-mode` / `--no-sidecar-mode` are
  accepted with `--schema`, defaulting to the profile's schema values; `--sidecar-mode` is no
  longer refused with `--ext-mode normalize` or `modify`.

### Fixed

- User guide: drag and drop copies are recorded on the undo stack (undoing deletes the copies);
  the guide said only moves were.
- Changing the current directory in the directory tree no longer leaves the image viewer and the
  file information window on a file of the previous directory: the viewer shows the first media
  file of the new directory and the information window its first row (nothing gets selected, so
  Rename still applies to every file).
- Rename with a counter (`{newnum}`, schema counter) of files already in their destination
  folder: the names of the other files of the batch are free, as they move away, so the gaps
  are closed (`A_0002`, `A_0003`, `A_0004` become `A_0001`, `A_0002`, `A_0003`) instead of
  leaving all but the first file unchanged. A batch file that keeps its name (no match, error)
  still keeps it from the others.
- Command line: `--dry-run`, `--confirm` and the rename count no longer list the files whose
  schema target is their own path.

## [2.4.0] - 2026-11-22

### Added

- Image viewer: a toolbar button (**Ctrl+Del**), before *Show metadata panel*, chooses whether
  deleting from the viewer asks for confirmation. It starts from the profile's *Confirm
  deletions* setting each time the viewer opens and never changes the profile.
- Image viewer: **Ctrl+click** on a thumbnail of the selection strip removes it from the strip
  and deselects its file in the list.
- Settings: *Toolbar icon size* sets the size of the toolbar button icons (currently those of the
  image viewer): *System* (default, the desktop environment's toolbar icon size) or 16 to 128
  pixels. The change applies at once.
- Edit menu: *Preview* (**Ctrl+R**), *Clear preview*, *Undo* (**Ctrl+Z**), *Renumber* and
  *Rename* (**F2**) at the top, matching the buttons of the action bar. These actions and
  buttons get icons, and the Preview and Undo button tooltips show their shortcut.
- File menu and file list context menu: *Open with* followed by the name of the application
  last chosen with *Open with…* for the type of the file, which opens it directly; greyed out
  when there is none (always on Windows). On macOS, *Open with…* now remembers the
  application typed and offers it the next time.
- Profile: *After a move by drag and drop* (off by default) removes the folders that moving
  files by drag and drop leaves empty. **Undo** recreates them.

### Changed

- Image viewer: the linear / circular navigation button now shows the current mode instead of
  the mode a click switches to; its tooltip states the current mode and what a click does.
- Folders left empty: the displayed folder is no longer spared. When a deletion, a rename or a
  move leaves it empty, it is removed too (with its parents left empty, when that option is on),
  and the nearest parent folder still there is displayed. The home folder and the root of a disk
  are never removed.

## [2.3.0] - 2026-11-21

### Added

- About dialog: an *Optional dependencies* section lists Pillow, pillow-heif, pyexiv2, mutagen
  and pymediainfo, each with its version or *Not installed*. Native libraries are shown alongside
  their wrapper (libheif, Exiv2), and a missing MediaInfo library is reported.
- Progress window with a *Cancel* button for the operations that rewrite file contents
  (rotations, *Apply EXIF orientation*, *Force EXIF orientation to 0°*, and their undo), shown
  from 50 files on; in sidecar mode only the main files are counted. Cancelling keeps the files
  already processed, undoable; an interrupted undo leaves the remaining files on the undo stack.

### Changed

- Ruff configuration: `_` is declared as a builtin (`builtins = ["_"]`) instead of disabling the
  `F821` (undefined name) check in about thirty files, so real undefined names are reported again.
- After a rename or a renumber, auto-preview (when enabled) now recomputes the preview for the
  resulting selection instead of leaving it empty, in both pattern and schema modes.
- Sidecar mode is available with every extension mode, including *Normalize extension* and
  *Modify extension*: a sidecar always takes the new stem of its base file followed by its own
  suffix, so rewriting the base extension never affected it.
- The *Open sidecar* menu becomes *Open or create sidecar*: it lists every sidecar suffix of the
  category of the file, whatever the sidecar mode, instead of only the existing sidecars. An
  existing sidecar is opened (found in any letter case); a missing one, marked *(new)*, is created
  empty and opened, as by a double-click in the Sidecar column. The menu is greyed out only when
  the file is itself a sidecar or when its category has no sidecar suffix.
- GitHub issue templates become issue forms: required fields, dropdowns for the operating system,
  the installation and the affected area, a field for the `--debug` log, and automatic `bug` /
  `enhancement` labels. Blank issues are disabled and the chooser links to the user guide.

### Fixed

- After a rename, renumber or undo, the file list gets the keyboard focus back from the button
  that was clicked: the restored selection was shown as inactive and the keyboard still acted on
  the button.
- Release executables: pymediainfo could not be imported because the PyInstaller build excluded
  the standard `xml` package, so the `{vi:…}` video metadata fields were always empty.
- Outside sidecar mode, sidecars are fully independent files, as the selection already treated
  them: a dragged file no longer takes its sidecars along when copied or moved (from the list or
  from another application), and deleting a file (from the list or the image viewer) no longer
  deletes its sidecars. These operations can leave orphan sidecars behind, which the user guide
  now states.

## [2.2.2] - 2026-11-17

> **Warning:** download this version manually from the
> [GitHub releases page](https://github.com/ppoilbarbe/PBRenamer/releases): `--auto-update` does
> not work in the previous versions, so they cannot update themselves to this one. From this
> version on, `--auto-update` works again.

### Fixed

- `--auto-update` in the release executables: every request to GitHub failed with
  `CERTIFICATE_VERIFY_FAILED`, because the bundled OpenSSL looked for its CA certificates under
  the build machine's prefix. The update now trusts the CA bundle of `certifi`, shipped with the
  executable; `certifi` becomes an explicit dependency of the environment
  ([#15](https://github.com/ppoilbarbe/PBRenamer/issues/15)).

## [2.2.1] - 2026-11-17

### Fixed

- Linux executable: opening a folder in the file manager, opening a file or opening the user guide
  did nothing (`gio`: `Failed to execute child process "gio-launch-desktop"`). The programs
  PBRenamer starts inherited the library path of the bundled executable and loaded its libraries
  instead of the system ones; a new PyInstaller runtime hook restores the original
  `LD_LIBRARY_PATH` for them ([#14](https://github.com/ppoilbarbe/PBRenamer/issues/14)).

## [2.2.0] - 2026-11-15

This version fixes problems that followed the merge of PBPicat into PBRenamer: bugs, and PBPicat
features that were missing or badly integrated (file counts missing for example).

### Added

- Status bar: file counts at its right end, as in PBPicat: `SS/TT`, selected / listed files; in
  sidecar mode `XX/YY (SS/TT)`, where `XX/YY` counts the main files only (selected / listed,
  sidecars left out) and `SS/TT` every file, sidecars included.
- Command line: new `--status` option, which prints the version and the configuration as YAML,
  always in English so that scripts can parse it, then exits without opening a window: the
  application settings, including the selected profile (the one chosen with `--profile`, else the
  default profile), and the settings of every visible profile keyed by its name, including its
  sidecar configuration and the names of its saves. Hidden profiles are left out.
- Settings: new **Default profile** option, the profile opened at start-up and used by the command
  line without `--profile`: **Last profile used** (default, the previous behaviour) or one of the
  visible profiles. A fixed default profile makes command-line runs predictable whatever profile
  was last used in the GUI. Renaming the default profile from the Profile menu updates the
  setting; deleting it warns that it is the default profile and keeps the setting, shown as
  "not found" in the Settings dialog.
- Start-up: when the PBRenamer 1.x files (`patterns/*.json`, `sidecar_config.json` at the top of
  the configuration directory) are still there after the migration to profiles, PBRenamer offers
  to delete them; the start that performs the migration stays silent. Deleting them also removes
  the 1.x keys `behaviour/last_dir` and `behaviour/toolbar_state` from `pbrenamer.conf`.
  Answering no creates `keep_v1_files` in the configuration directory, so the question is not
  asked again.
- Deletion: new **Move to the session trash** mode, a trash of PBRenamer's own in its cache
  directory (with `--config-dir`, in that directory), private to each running PBRenamer and
  emptied when it closes. Files are moved, never copied: files on another file system than the
  session trash can only be deleted permanently, after a confirmation that is always asked. The
  session trash left by a PBRenamer that stopped unexpectedly is removed at the next start.
- Undo: deletions to the system trash or to the session trash are recorded on the undo stack;
  **Undo** moves the files back to their place, recreating their folder if needed.
- Profile configuration, **Files** tab: new **Remove the folders left empty** options, all off
  by default: **After a deletion** (any deletion mode), **After a rename** (rename, renumber or
  move into a schema tree), and **Also their parents left empty**, which then removes the parent
  folders that become empty in turn. Only folders below the displayed one are removed, never the
  displayed folder itself; **Undo** recreates them. The command line follows the options of its
  profile.

### Changed

- Start-up: when the default profile (or, with **Last profile used**, the last profile used) no
  longer exists, the GUI asks which profile to open (cancelling quits) instead of silently opening
  `default` or the first visible profile, and headless mode exits with an error (code 2), as with
  an unknown `--profile`.
- Profile configuration: the **Move deleted files to the trash** check box becomes the
  **Deleted files** choice: **Delete permanently**, **Move to the system trash** (default) or
  **Move to the session trash**. The former setting (`use_trash`) is no longer read: every profile
  starts with the system trash, and the setting is dropped from `profile.json` at the next save.
  The PBPicat import no longer copies it either.
- Menus: the actions that apply to any file (Open, Open with, Open sidecar, Template, Delete,
  Orphan sidecars, Refresh) move from the **Images** menu to the **File** menu; the **Images** menu
  keeps the actions on images and videos only (View, rotations, EXIF orientation). The context
  menu of the file list is unchanged and still holds both.
- Menus: **Sidecar Files…** and **History…**, renamed **Histories…** (its dialog edits several
  independent histories), move from the **Edit** menu to the **Profile** menu, after **Profile
  configuration…**: the sidecar categories and the histories belong to the current profile. The
  **Edit** menu keeps **Settings…**.
- Profile configuration: the **Images** tab is split into a **Files** tab (deletion) and an
  **Image viewer** tab (zoom, metadata panel, EXIF orientation). In `profile.json`, the `images`
  section is likewise split into `files` and `viewer`; the settings of an existing `images`
  section are carried over when the profile is read, and the section is dropped at the next save.
- Rename and deletion: the folders left empty are no longer removed unless the new options ask
  for it. A rename used to remove every source folder left empty, and **Delete permanently** the
  folders left empty with their parents.

### Fixed

- Deletion: the folders left empty by deleting files to the system trash or the session trash
  were never removed; they now are when **After a deletion** is checked.
- Deletion: deleting files from the file list now selects the next file of the list (the previous
  one after the last row); before, nothing was selected, so the viewer kept showing the deleted
  file. Deleting the single file shown by the viewer now selects and shows the next image or
  video of the list (the previous one after the last), so its previous/next keys work again; the
  viewer closes when no image or video is left. After a deletion from the viewer, the viewer is
  the active window again: the confirmation box left no window active, so its keyboard shortcuts
  (arrow keys, Delete…) no longer responded.
- File list: in sidecar mode, the Up and Down arrow keys move from one base file to the next,
  skipping its sidecars, instead of stopping on every sidecar row.
- Start-up: when the directory to open (last opened directory, or the one given on the command
  line) no longer exists, the GUI opens its nearest existing parent folder, up to the root of the
  disk, instead of the root.
- Directory tree: at start-up, the current directory is scrolled into view (centred) instead of
  leaving the tree at the top. The tree used to scroll before its parent folders were loaded in
  the background, so the rows loaded afterwards pushed the current directory out of view.
- Image viewer: deleting the file shown while browsing a multiple selection now shows the next
  file of the selection (after the last one, the first in circular navigation, else the new last
  one) and updates the selection strip; the viewer used to keep showing the deleted file.

## [2.1.0] - 2026-11-11

### Added

- Documentation: new "Technical appendices" chapter, next to the user guide and the API reference.
  Its title and introduction are translated into the 7 documentation languages; its first page,
  "Merging PBRenamer and PBPicat", is the feasibility study and execution plan of the 2.0.0 merge,
  in English only.
- Schema mode: "Rename directories too" profile option (Profile configuration, Schema tab), off by
  default.
- Schema mode: while **Recursive** is checked, the Schema tab shows a warning icon (`warning.svg`,
  synced from PBIcons) and explains that files from different sub-directories go into the same
  destination tree and may collide or be numbered together.
- Directory tree context menu: **Open** (Ctrl+Enter) shows the folder in the file manager, and
  **Create folder…** creates a new folder inside the right-clicked one; both come before
  **Add as shortcut**.
- Focus marker: the directory tree or the file list, whichever has the keyboard focus (Tab /
  Shift+Tab), is framed in the highlight color of the palette and keeps the normal selection
  color; the other one shows a grey selection. Opening a context menu or a dialog keeps the
  marker in place.
- **File → Open current folder** (Ctrl+Enter, also Ctrl+Return): shows the folder selected in the
  tree in the file manager.

### Changed

- Schema mode: listed directories are no longer moved and renamed like files unless the new
  "Rename directories too" option is on; their preview reads "⚠ directory, not renamed" and
  Rename and Renumber leave them alone. The user guide documents both behaviors.
- Shortcuts: **Open** (default application) of the Images menu, the file list context menu and the
  image viewer moves from Ctrl+Return to Ctrl+O, in line with **Open with…** (Ctrl+Shift+O); menus
  showed "Ctrl+Return", translated as "Ctrl+Retour" in French. Ctrl+Enter now opens the current
  folder.
- CLI: `-p` short form of `--profile`.
- CI: `codecov/codecov-action` upgraded from v5 to v7, which runs on Node.js 24 and removes the
  Node.js 20 deprecation warning from the test job.

### Removed

- **File → Open folder…** (directory chooser): selecting a folder in the tree or dropping a
  directory onto the window does the same.

### Fixed

- Empty sidecar deletion: a sidecar holding only whitespace (at most 16 bytes, UTF-8 BOM allowed)
  now counts as empty. A sidecar created by a double-click in the sidecar column and saved
  untouched by an editor that adds a final newline is now deleted like a truly empty one, and stays
  protected until then.

## [2.0.0] - 2026-11-04

### Merge PBPicat

PBPicat, the schema-based photo and video filing tool, is merged into PBRenamer, which replaces it.
Every PBPicat feature now lives in PBRenamer, mostly as a new Schema mode and as optional image
tools.

- **Schema mode**: new Schema tab next to the Pattern tab of the rule panel. A schema of N fields
  builds both the destination tree under a destination root and the file name: `Trip,,Paris,###`
  files `IMG_0012.JPG` as `<dest>/Trip/Paris/Trip_Paris_001.jpg`. A field made of `#` only is the
  counter, padded to the number of `#`; empty fields are skipped; `_`, `.`, `/` and `\` are rejected
  while typing. Each field has its own history. Options: destination (with Browse), Fill gaps, and a
  video marker inserted at a chosen position between the fields for video files. Sidecar mode is
  always on and the extension is lowercased. A missing or relative destination or an invalid schema
  is reported in the panel. New `core/schema.py`
- **Rename and Renumber buttons**: a single "Rename (n)" button (F2) acts on the selection, or on
  every listed file when nothing is selected. In schema mode, a Renumber button (shown when a `###`
  field exists) renumbers the files in place from 1, after confirmation; it records the field
  histories like Rename. The preview column shows the target path relative to the destination
- **Template** (Images menu and context menu): infers the schema fields from the selected file's
  name and folders, using the field histories, and fills the Schema tab
- **Rename engine**, shared by both modes, the GUI and the CLI (new `core/planner.py`): results may
  contain sub-directories, created when renaming; source directories emptied by a rename are removed
  (below the displayed directory). New `{dest}` field for the destination root, allowed only at the
  start; `..`, `.`, empty components and absolute paths are rejected
- `{newnum}` now continues after the highest number of its series in the **target** directory
  (numeric comparison, files of the batch excluded), with optional fill-gaps, per-category counters
  and renumbering; sidecars take no number and their base file's number keeps their names free
- `{if:category:text}` conditional field (`image`, `video`, `audio`, `other`), used for the video
  marker
- **Atomic execution**: every target is checked first, an error rolls back the whole batch, and
  chains and swaps go through temporary names
- **Behaviour change, CLI conflicts**: headless renames are now atomic. When any target conflicts,
  nothing is renamed and the command exits with status 1 after listing the conflicts, `--dry-run`
  included. Before 2.0, conflicting entries were skipped and the others renamed
- **Profiles** replace PBPicat's catalogues and group the per-workflow settings: mode (last tab
  used), schema settings, display and image options, histories, sidecar configuration, pattern
  presets, last directory and toolbar state, stored under `<config>/profiles/<name>/`. New Profile
  menu: New (Ctrl+N), Duplicate (Ctrl+Shift+D), Rename, Delete, Profile configuration (Ctrl+,) and
  the list of visible profiles. Names starting with `.` or `-` are hidden; the last visible profile
  can be neither deleted nor hidden, and `default` is recreated only when no visible profile is
  left. The window title shows the profile; the undo stack survives a profile switch
- **Behaviour change, configuration migration**: on the first start, the 1.x pattern presets,
  sidecar configuration, last directory and toolbar state are copied into the `default` profile (the
  1.x files are left in place), and each PBPicat catalogue is imported once as a profile (a name
  collision gets a `pbpicat-` prefix). The PBPicat configuration is only read, and nothing is
  imported with a custom `--config-dir`. Shortcuts, extension normalisation, window geometries,
  language and preferences stay global
- **CLI**: `--schema LIST` (exclusive with `--search` and `--saved`), `--dest DIR`, `--fill-gaps` /
  `--no-fill-gaps`, `--renumber`, `--video-marker TEXT`, `--video-marker-pos N` and `--profile NAME`
  (unknown profile: exit status 2; remembered in GUI mode only). `--dest`, `--fill-gaps` and
  `--renumber` also work in pattern mode; schema mode rejects the pattern-only options and takes its
  defaults from the profile. There is no `pbpicat` command: imported catalogues open with
  `pbrenamer --profile NAME`
- **File list**: optional thumbnail column (lazy loading of the visible rows, up to four workers,
  HEIC through pillow-heif, resolution and size under the name); optional sidecar column
  (double-click opens a sidecar, offers a choice, or creates an empty one with the profile's
  extension); optional deletion of empty sidecars when loading a directory; sidecar content filter
  (regular expression, case-insensitive) with its history; sort by date and reversed sort, saved in
  the profile. The selection and current row survive a reload, renamed files stay selected, and Tab
  moves between the directory tree and the file list. Double-clicking a thumbnail opens the image
  viewer, the name or preview opens the default application
- **Images menu**, also the file list context menu: Open (Ctrl+Enter), Open with (Ctrl+Shift+O:
  application chooser with a most-recently-used list per MIME type on Linux, `open -a` on macOS,
  system dialog on Windows), View (Enter), Template, Delete (Del: files with their sidecars, to the
  trash or permanently, configurable confirmation), Orphan sidecars, Open sidecar, lossless
  rotations (F6 to F10: jpegtran for JPEG, Pillow otherwise), apply the EXIF orientation or reset it
  to 0°, Information and Refresh (F5). Actions are enabled according to the selection and the
  optional dependencies available; rotations and EXIF resets can be undone
- **Image viewer**: zoom, selection strip with lazily loaded thumbnails, linear or circular
  navigation, metadata panel on either side. Arrow keys move within a multiple selection, or else
  through the list, and the viewer follows the selection of the main window
- **Metadata**: one metadata view, shared by the viewer and the File information window, with raw
  EXIF, IPTC and XMP sections and the sidecar's XMP. Image metadata (including `{im:…}`) is read
  with pyexiv2, with Pillow as a fallback
- **Drag and drop**: sidecars follow their file, whether listed or dropped from another application,
  and copies can be undone (except those that overwrote a file)
- **Undo**: typed entries for renames, moves, copies, rotations and EXIF resets
- **History dialog**: one tab per schema field and a Sidecar filter tab, sorted case- and
  accent-insensitively
- **Profile configuration dialog**: Schema (field count and titles, video marker), Display
  (thumbnails, sidecar column and filter, new sidecar extension, empty sidecars, history size) and
  Images (zoom, metadata panel side, EXIF auto-rotation, trash, confirmation) tabs
- **Help → Keyboard and mouse shortcuts** (F1): non-modal window ported from PBPicat and extended
  with PBRenamer's own shortcuts
- **Optional dependencies**: new `[meta]` (Pillow, mutagen, pymediainfo) and `[images]` (Pillow,
  pillow-heif, pyexiv2) extras, plus the external `jpegtran` tool; actions that need a missing one
  are disabled. pyexiv2 has no wheel for Intel macOS, where Pillow is used instead; on Apple Silicon
  it requires macOS 14. The PyInstaller executables bundle jpegtran and pyexiv2's native libraries
- **Translations**: the new strings are translated in all 8 languages, reusing PBPicat's catalogues
  where possible
- **Documentation**: user guide chapters Profiles, Schema Mode, Image Tools, Migrating from PBPicat
  and Optional dependencies; the API reference lists the new modules
- Performance test on 5,000 photos (`make perf`, excluded from `make test`)
- Internal: the main window is split into components (`PatternRulePanel`, `FileListController`,
  `ActionBar`)

### Added

- README: ReadTheDocs "Documentation Status" badge
- Help → User guide opens the online manual in the interface language
  (`https://pbrenamer.readthedocs.io/<lang>/latest/user_guide.html`)
- The user guide (`index.rst` and `user_guide.rst`, not the API reference nor the changelog) is
  translated into French, German, Spanish, Italian, Russian, Vietnamese and Chinese with sphinx-intl
  (`docs/locale/<lang>/LC_MESSAGES/`), and published as Read the Docs translation projects;
  `conf.py` takes the language from `READTHEDOCS_LANGUAGE`. New `make docs LANG=xx`,
  `make docs-translate` and `make docs-stats` targets, `tools/fix_po_files.py --docs`, and
  sphinx-intl in the dev dependencies

### Changed

- `--auto-update` is now only registered as a CLI option when running the PyInstaller-built
  executable (`sys.frozen`). A source checkout or a `pip`/PyPI install no longer lists it in
  `--help` and rejects it as an unknown argument, instead of accepting it and then failing with a
  runtime error. `_build_parser()` gained a `frozen` keyword for testing
- Sidecar mode lists each base file's sidecars right after it, sorted by suffix
- A failed undo is now reported in a message box instead of being silently ignored

### Fixed

- Auto-preview mode: changing the file selection didn't refresh the preview, even though preview
  scopes to the current selection (`_active_items()`) — the preview stayed stale until another
  trigger (typing in the search/replace fields, etc.) fired it
- `window_state.json` ignored `--config-dir`, so test runs could write to the real user
  configuration
- Pattern mode: a search that found nothing in the stem could not match the extension separator, so
  `..` → `.` didn't rename `a..xmp`; such a search is now retried on the stem followed by its
  separator, and a replacement that removes the separator is reported as an error
- Sidecar grouping: a file of the "other" category named like a sidecar (e.g. `x.xmp` next to
  `x.jpg`, with common sidecar suffixes configured) was taken as a competing base file, which raised
  a false ambiguity error

## [1.8.1] - 2026-08-19

### Added

- `docs/user_guide.rst`: document `--auto-update`, and add a new "Configuration Files" section
  listing every persisted config file and its default location per platform

### Fixed

- `docs/user_guide.rst`: `--config-dir`'s documented macOS default was wrong
  (`~/Library/Application Support/pbrenamer`); it's actually `~/Library/Preferences/pbrenamer`
  (matches `platform/dirs.py:_MacDirs.config_home`)
- `--auto-update` crashed the PyInstaller executable with
  `ModuleNotFoundError: No module named 'http'` — the Linux/Windows build excluded the stdlib `http`
  package, which `urllib.request` needs. Removed `http` from `pbrenamer.spec`'s excludes
- `--auto-update` then failed every HTTPS request with `unknown url type: https` on the Linux build
  — PyInstaller's binary scan resolved `libssl.so.3`/`libcrypto.so.3` to the system copy (missing
  symbols the bundled `_ssl`/`_hashlib` extensions need) instead of the conda env's own matching
  copy. `pbrenamer.spec` now forces the env's own OpenSSL libraries back into the bundle, and adds
  `ssl` to `hiddenimports` since `urllib.request` only imports it inside a try/except that
  PyInstaller's static analysis misses
- README: "Internationalised" feature bullet claimed only English and French were included; it now
  lists all 8 bundled languages (English, German, Spanish, French, Italian, Russian, Vietnamese,
  Chinese)

## [1.8.0] - 2026-08-19

### Added

- `--auto-update` downloads the latest GitHub release matching the running platform/architecture and
  replaces the current executable with it, then exits. Only available in PyInstaller-built
  executables (`sys.frozen`) — rejected with an error for source checkouts and pip/PyPI installs,
  which have no single running binary to replace. New `platform/auto_update.py`
- Headless mode: `--dry-run`/`--no-dry-run` flag prints the equivalent `mv` commands to stdout
  instead of renaming files. Output is a valid POSIX shell script (paths quoted with `shlex.quote`,
  conflicts reported as `#` comments) that can be piped to `sh` to actually perform the rename.
  Takes precedence over `--confirm` — no interactive prompt is shown
- Headless mode: `--select GLOB` restricts the rename to entries matching `GLOB`, mirroring GUI row
  selection (clicking a file). Repeatable to accumulate matches (equivalent of Ctrl+click). With
  `--sidecar-mode`, selecting a base file also selects its sidecars and vice versa, using the same
  grouping and ambiguity handling as the GUI (`core/sidecar.build_sidecar_groups()`). New
  `__main__._resolve_selection()`

### Fixed

- `make dist` always resolved the release version to `dev`, even on a clean, exactly-tagged commit —
  `PY_SOURCES` in the Makefile was built from unsorted `find` output, so `pybabel extract` (via
  `make translate`, a `dist` prerequisite) reordered `.po` catalogue entries on every run despite no
  actual string changes, dirtying the working tree right before `tools/git_version.sh` checked it.
  `find` output is now sorted, making `make translate` idempotent
- Sidecar mode: a sidecar file ambiguous between multiple base files (e.g. two candidate base files
  sharing a suffix) no longer disables the Rename button for the whole file list — the error now
  only blocks rename when one of the files involved in the ambiguity is actually selected, matching
  how every other field-resolution error is already scoped to the current selection
- Sidecar mode: re-clicking (plain click, no modifier) any file belonging to an already
  fully-selected sidecar group no longer deselects the whole group. Only a genuine Ctrl+click now
  toggles a single item against the existing selection; a plain click or Shift range-select always
  replaces the selection with the clicked file's whole group, consistent with clicking an ungrouped
  file staying selected

## [1.7.0] - 2026-08-18

### Added

- Drag'n'drop of files and directories between PBRenamer and external applications, and between the
  directory tree and the file list: copy or move (negotiated via the OS/Qt drag modifier keys), with
  a batched Overwrite/Skip/Cancel confirmation when a destination already exists. New
  `core/filetools.copy_path()`/`move_path()` functions back the operation; only moves are recorded
  to the undo history (copies are not undoable). Implemented by the new `ui/dnd_widgets.py`
  (`DirectoryTreeView`, `FileListWidget`)
- Custom, HiDPI-aware drag cursors (copy / move / alias / not-allowed), sourced from PBIcons' new
  `cursors/` icon set and synced via `tools/update_icons.py` (now also covers the fixed
  `_CURSOR_FILES` list and searches the `cursors` PBIcons subdirectory); implemented by the new
  `ui/dnd_cursors.py`
- README badges: latest GitHub release, CI status, test coverage (Codecov), and PyPI version
- CI now uploads `coverage.xml` to Codecov (`codecov/codecov-action`) after the test suite runs;
  pytest gained a `--cov-report=xml` output alongside the existing terminal report
- Sidecar file support: a file associated with a base file by a name suffix (e.g. `img.jpg` +
  `img.xmp`) can now be grouped, colored, selected, and renamed together with its base file. New
  **Edit → Sidecar Files…** dialog (`ui/sidecar_dialog.py`), with one tab per base-file category
  (Images / Video / Audio / Other) plus a Common tab, configures which extensions count as that
  category's base files and which suffixes identify its sidecars, each list independently restorable
  to its default; persisted to `sidecar_config.json`. A new toolbar "Sidecar mode" checkbox (enabled
  only for the Keep/Lowercase/Uppercase extension modes) drives the behaviour: sidecar rows are
  colored distinctly in the file list, selecting a base or sidecar auto-selects the whole group, a
  sidecar with more than one candidate base file is flagged as an explicit, unrenamable ambiguity
  error, and renaming a group applies the pattern to the base file's stem only, reusing it verbatim
  (own suffix unchanged) for every sidecar. New pure grouping algorithm in `core/sidecar.py`
  (`SidecarConfig`, `build_sidecar_groups()`). Mirrored in headless mode via
  `--sidecar-mode`/`--no-sidecar-mode` (`__main__.py`)

### Changed

- About dialog restyled to match the PBIcons-family apps (e.g. PBRegisterActivity): icon in its own
  column on the left, application name/version/author/description/details framed in a raised panel
  on the right, centered Close button

### Fixed

- `_on_rename()` could use a row's raw error text (e.g. an ambiguous-sidecar message) as a literal
  rename target if invoked while the Rename button's disabled state was bypassed; it now skips any
  row flagged with a field/grouping error
- Adding a base-file extension already assigned to a different category (e.g. `jpg` to both Images
  and Video) silently created a duplicate that made category lookup ambiguous; the Sidecar Files
  dialog now rejects it with an explicit warning naming the conflicting category
- The Sidecar Files dialog let a sidecar suffix (per-category or Common) be added even when it was
  already a base extension in one of the categories (e.g. adding `jpg` as a Video sidecar suffix
  while it is an Images base extension), creating the same category-lookup ambiguity as the
  base-extension case; it is now rejected with the same warning
- In sidecar mode, Ctrl+click-toggling off one member (base or sidecar) of an already-fully-selected
  group left the whole group selected instead of deselecting it: `_link_group_selection()` only ever
  looked at the current selection to decide which groups to *expand*, so the group's other
  still-selected members immediately re-pulled the toggled-off file back in. It now also tracks the
  previous selection and, when part of a group is toggled off, deselects the whole group — mirroring
  the existing behaviour where selecting any member selects the whole group. Toggling off an
  unrelated file (outside any group, or the sole selected member of a solo file) is unaffected

## [1.6.0] - 2026-08-13

### Added

- Five editorial `{vi:…}` video metadata fields, read from the MediaInfo `General` track:
  `performer`, `copyright`, `comment`, `description`, `genre`
- Extension normalization table, managed from its own tab in the Settings dialog (**Edit → Settings…
  → Extension Normalization**): user-editable `from → to` extension mappings (e.g. `jpeg → jpg`,
  `yml → yaml`), persisted to `extension_normalization.json`, used by the new "Normalize extension"
  mode; changes apply immediately regardless of whether the dialog is later confirmed or cancelled

### Changed

- Menu actions (Open folder, Information, History, Settings, Edit shortcuts, About, Quit) and the
  search/replace toolbar buttons (add-to-history "+", pattern help "?") now use bundled SVG icons
  (`resources/*.svg`) instead of plain text / programmatically-painted icons;
  `pattern_help.make_add_icon()`/`make_help_icon()` removed
- The "Keep extension" checkbox is now a 5-way combobox: *Keep extension* (unchanged behaviour),
  *Extension in lowercase*, *Extension in uppercase*, *Normalize extension* (via the new
  normalization table), *Modify extension* (unchanged behaviour of the former unchecked state).
  Existing saved preferences (`keep_extension: true/false`, in toolbar state and named saves) are
  migrated transparently to `keep`/`modify`.
- CLI: `--keep-ext`/`--no-keep-ext` replaced by `--ext-mode {keep,lower,upper,normalize,modify}`
  (default `keep`), consistent with the existing string-`choices` style of `--case`/`--sep`. This is
  a breaking change for scripts invoking `--keep-ext` directly.

### Fixed

- `make pypi-build` now removes `dist/pypi/` before rebuilding, so `publish-pypi` /
  `publish-testpypi` no longer pick up wheel/sdist artifacts left over from previous versions
  alongside the current one
- Navigating via a shortcut/bookmark (`_on_shortcut`) triggered `_reload_files()` twice —
  `_navigate_to()`'s `setCurrentIndex()` synchronously fired `_on_directory_selected()` before
  `_current_dir` had been updated, so its same-path guard did not catch the redundant call — causing
  the file list (and, with auto-preview on, the preview column) to be cleared and repopulated a
  second time right after the first; fixed by setting `_current_dir` before calling
  `_navigate_to()`, matching the pattern already used in `_on_open()`
- Preview/file list still flickered once per directory change even after the above fix:
  `QFileSystemWatcher` can emit a spurious `directoryChanged` signal shortly after a directory
  starts being watched (e.g. a desktop indexer or thumbnailer touching directory metadata with no
  actual file added/removed/renamed), which `_on_fs_change` treated as a real change and rebuilt the
  whole file list for. `_on_fs_change` now compares the on-disk listing against what's currently
  displayed (`_listing_unchanged()`) and skips the reload when nothing actually changed.

## [1.5.1] - 2026-08-09

### Added

- `make verify-testpypi` / `make verify-pypi`: install the latest `pbrenamer` from TestPyPI / the
  real PyPI into a throwaway venv, run `pbrenamer $(ARGS)` (default `--version`, override e.g.
  `make verify-testpypi ARGS="--help-search"`) as a smoke test, then remove the venv — cleanup
  always runs even if the install or the smoke test fails, and the target still exits non-zero on
  failure

### Fixed

- Mixed-type replacement templates (e.g. `{im:…}{vi:…}`) on a file that matches *none* of the
  namespaces used in the template still flag the file as an error (unchanged), but the message is
  now explicit about which namespaces were tried instead of misleadingly naming only the first field
  — e.g. `⚠ no matching type (im/vi)` instead of `⚠ im:DateTimeDigitized unavailable`, which wrongly
  suggested only that one field was the problem.

## [1.5.0] - 2026-08-09

### Added

- `make update-icons` (new Makefile target, backed by the new `tools/update_icons.py`) syncs
  `pbrenamer.svg` and the new `pbrenamer.ico`/`pbrenamer.icns` byte-for-byte from the PBIcons
  reference project (local checkout or GitHub)
- PyInstaller build now embeds a native icon (`pbrenamer.ico` on Windows, `pbrenamer.icns` on macOS
  via `BUNDLE`), synced from PBIcons
- `--install-desktop-entry` / `--uninstall-desktop-entry` CLI flags (`platform/desktop.py`):
  install/remove a user-level `.desktop` menu entry and icon on Linux, working around pip's lack of
  a post-install hook for `pip install pbrenamer`
- The generated `.desktop` entry's `Comment=` is now localized (`Comment[fr]=`, `Comment[de]=`, …)
  for every language with a compiled catalogue, reusing the existing translated "A graphical batch
  file renaming utility." string from the About dialog; `Name=PBRenamer` is intentionally left
  unlocalized
- `make pypi-build` / `make publish-testpypi` / `make publish-pypi` (new Makefile targets): build
  the wheel + sdist into `dist/pypi/` and upload to TestPyPI or the real PyPI via `twine`;
  `publish-pypi` asks for an explicit `yes` confirmation before the irreversible upload. Adds
  `build`/`twine` as dev dependencies

### Fixed

- Picking an entry from the search pattern history no longer overwrites the replace field with the
  first entry of the replace history (and vice versa); each history combo box now only refreshes its
  own list
- PyPI wheel now ships compiled `.mo` translation catalogues: a new hatchling build hook
  (`hatch_build.py`) compiles the committed `.po` sources at wheel-build time and force-includes the
  result, since `.mo` files are gitignored generated artifacts and were previously silently dropped
  from the wheel — the installed app had no languages available (`i18n.available_languages()` globs
  for `.mo`)
- `license` metadata switched from the legacy `{ file = "LICENSE" }` form (which duplicated the full
  GPLv3 text into the `License:` metadata field) to the SPDX expression `GPL-3.0-only` with
  `license-files = ["LICENSE"]`, and dropped the now-redundant `License ::` classifier

## [1.4.4] - 2026-08-05

### Added

- Documentation: the app icon (`src/pbrenamer/resources/pbrenamer.svg`) is now
  used as the Sphinx logo and favicon, copied to `docs/_static/pbrenamer.svg`
  at build time so the artwork has a single source of truth.

### Changed

- Development environment management migrated from conda to
  [pixi](https://pixi.sh): `environment.yml` is replaced by `[tool.pixi.*]`
  sections in `pyproject.toml` and a committed `pixi.lock`. `make venv` now
  bootstraps pixi itself if missing; the Makefile's `CONDA_RUN` wrapper now
  resolves to `pixi run --` instead of `conda run -n pbrenamer`. CI
  provisions pixi via `prefix-dev/setup-pixi` instead of
  `conda-incubator/setup-miniconda` in the test, hooks, docs, and build jobs.
  No application code changed.

### Fixed

- `docs/conf.py`: the `## [Unreleased]` section of `CHANGELOG.md` was
  dropped by the RST changelog generator except for its orphaned
  `### Added`/`### Changed`/... subheadings, which were emitted without
  content and at an incorrect nesting level. `[Unreleased]` is now
  recognised like a dated release and included only when it has actual
  content.
- Makefile: the `hooks` target was missing from `.PHONY` and silently
  shadowed by the `hooks/` directory (holding the PyInstaller runtime font
  hook), so `make hooks` was a no-op instead of running pre-commit.
- CI: the Windows build job's PyInstaller step used a bash-style multi-line
  command with `\` line continuations, which is not valid under PowerShell
  (the default shell on `windows-latest`); it now runs as a single line.

## [1.4.3] - 2026-06-24

### Fixed

- **Linux bundle — font selection**: `_load_bundled_fonts()` now explicitly sets
  **Ubuntu** as the application font after registering the bundled `.ttf` files.
  The `libfontconfig.so` bundled by PyInstaller has its default config path
  hardcoded to the build machine's conda prefix; on any other machine that path
  is absent and fontconfig fails silently, leaving Qt with no valid system font
  and an unpredictable default.  Forcing Ubuntu bypasses fontconfig for font
  selection while the runtime hook (`pyi_rth_fonts.py`) still provides a
  portable `fonts.conf` so rendering settings (anti-aliasing, hinting…) are
  inherited from the system `/etc/fonts/fonts.conf`.

## [1.4.2] - 2026-06-24

### Fixed

- Linux bundle: fonts and font size are now identical between local and CI
  builds. The `fonts.conf` embedded by PyInstaller contained absolute paths to
  the build machine's conda environment; on any other machine those paths are
  missing and Qt fell back to system fonts only, at a different size. Fix: conda
  fonts (`fonts-conda-ecosystem`: Ubuntu, DejaVu, Inconsolata, SourceCodePro)
  are included in the bundle via `pbrenamer.spec` for glyph coverage; a runtime
  hook (`hooks/pyi_rth_fonts.py`) generates a portable `fonts.conf` at startup
  that includes the system `/etc/fonts/fonts.conf` and calls
  `FcFini()`/`FcInit()` to force fontconfig re-initialisation with the correct
  config — the system font is then resolved normally by Qt, with the same size
  as in the local run.
  (Closes [#2](https://github.com/ppoilbarbe/PBRenamer/issues/2))
- ReadTheDocs build: removed the `pre_build` step that attempted to run
  `pyside6-uic` on `*.ui` files — no such files exist (`*_ui.py` are committed
  hand-written sources); the stale step caused the RTD build to fail on every
  tag since `1.4.1`

## [1.4.1] - 2026-06-18

### Fixed

- `audio_meta.read_field` now returns `None` for video container files (MP4,
  MKV, MOV, …); previously `read_field` called mutagen directly without going
  through `can_read`, so mutagen — which can read MP4 tags — returned audio
  field values (title, duration, …) for video files; `{au:…}` tokens in a
  replacement template could therefore resolve on video files as if they were
  pure-audio files

## [1.4.0] - 2026-06-18 [YANKED]

> Regression: `audio_meta.read_field` returns audio metadata for video
> containers (MP4, MKV, …) because it bypasses `can_read`. Replaced by 1.4.1.

### Added

- `settings.configure(config_dir)` — new public function that overrides the
  configuration directory used by all settings and i18n functions; a single call
  redirects `settings`, `i18n`, and `PatternPresets` config I/O simultaneously;
  pass `None` to restore the platform default; intended for testing
- `--config-dir DIR` CLI option (both GUI and headless modes): overrides the
  configuration directory at startup before any settings access; intended for
  testing (noted in `--help`)
- Window geometry persistence for all windows and dialogs (except About):
  `MainWindow`, `FileInfoWindow`, `HistoryDialog`, `SettingsDialog`,
  `ShortcutsDialog`, and `PatternHelpDialog` save/restore size and position
  across sessions via `WindowState.save_geometry` / `load_geometry`
- LRU management for search, replace, and named-saves dropdowns: the most
  recently used entry is promoted to position 0 on each use; history is
  capped at 20 entries
- Mixed file-type replacement templates: when `{im:…}`, `{vi:…}`, or
  `{au:…}` tokens from more than one namespace appear in the same template,
  `substitute()` probes each namespace with `can_read()` at runtime — the
  applicable namespace follows strict behaviour (absent field without default
  → `FieldResolutionError`), non-applicable namespaces silently contribute
  `""` without requiring a default
- `{vi:…}` field resolution now rejects files that have no video track even
  when MediaInfo returns a General track (e.g. JPEG files parsed by
  pymediainfo)
- UI layouts converted from Qt Designer `.ui` files to hand-written Python
  source (`*_ui.py`): `main_window_ui.py`, `history_dialog_ui.py`,
  `settings_dialog_ui.py`, `about_dialog_ui.py` — eliminates the Qt Designer
  file-parsing step at build time

### Changed

- Test configuration isolation: `conftest.py` provides a `config_dir` autouse
  fixture that redirects all settings I/O to a per-test temporary directory via
  `settings.configure()`; the real `~/.config/pbrenamer` is never touched
  during test runs; tests that need direct file access can request the
  `config_dir` fixture to obtain the path
- Named saves storage format migrated from a flat JSON dict (no ordering
  guarantee) to an ordered JSON list `[{"name": …, …config…}, …]`; legacy
  dict files are read transparently and upgraded on next write
- `patternHelp.PatternHelpDialog`: geometry now restored in `showEvent`
  (first paint) rather than in the constructor, matching the behaviour of all
  other secondary windows

### Fixed

- `audio_meta.can_read` now returns `False` for video container files (MP4,
  MKV, MOV, …) that carry no audio-only track; previously a `General` track
  from pymediainfo could satisfy the read check, causing `{au:…}` fields to
  attempt — and silently fail — audio tag extraction on video files
- Main window geometry was not restored at startup: `restoreGeometry()` was
  called in `__init__` before `show()`, so the window manager ignored it;
  moved to `showEvent` (fires once via `_geometry_restored` flag)
- Named saves combo list order reverted to sorted order on a subsequent save:
  Qt's `QCompleter` (auto-attached to the editable `QComboBox`) received
  `textChanged` events from the embedded `QLineEdit` even while
  `combo.blockSignals(True)` was active, and could queue a deferred
  `activated` callback that called `use_save` with a wrong index; fixed by
  blocking the `QLineEdit` signals separately and using `setCurrentIndex`
  instead of `setCurrentText` during `_populate_named_saves`
- Preview pane appeared and immediately disappeared on the first click in the
  directory tree: `_on_directory_selected` was called twice for the initial
  path, the second call with the same path clearing the just-populated
  preview; fixed with an early-return guard when the path has not changed

### Removed

- Qt Designer `.ui` files (`about_dialog.ui`, `history_dialog.ui`,
  `main_window.ui`, `settings_dialog.ui`) — replaced by `*_ui.py` Python
  sources
- `tools/extract_ui_strings.py` — no longer needed; translatable strings are
  extracted directly from Python source via pybabel

## [1.3.0] - 2026-06-15

### Added

- Undo button displays the number of available undo levels — text changes to
  "Undo (N)" and the tooltip explains how many rename batches can be reverted
- Case-transform modifier in replacement field tokens: `=` (unchanged), `-`
  (lower), `+` (upper), `!` (capitalise first char), `*` (Title Case)
- Centre-align (`^`) in replacement field tokens
- Toolbar-state and preview-delay persistence in Settings
- `tools/po_check.py`: PO file inspection tool using the babel library
  (statistics, untranslated entries, regex search, language diff) — replaces
  ad-hoc `grep`/`msgfmt` usage that breaks on multi-line entries
- `src/pbrenamer/argparse_qt.py`: `add_qt_arguments()` declares Qt CLI flags
  (`--style`, `--platform`, …) as a proper argparse argument group; collected in
  `args.qt_args` as single-dash tokens ready for `QApplication`; Qt options are
  hidden from the `usage:` line to reduce noise while remaining fully visible in
  the `--help` output
- `tools/fix_po_files.py`: utility to normalise PO file formatting in bulk
- Comprehensive test suite covering all source modules at 100%; includes the
  full main window (`_on_preview`, `_refresh_conflicts`, context menus, undo,
  conflict detection, drag-and-drop, keyboard shortcuts, settings dialog,
  file-info window, pattern-help dialog, presets, bookmarks, i18n bootstrap,
  and all core modules)
- Headless Qt test execution via `QT_QPA_PLATFORM=offscreen` in `conftest.py`;
  `QMenu.exec` patched at module level so no blocking dialog appears during CI
  or local `make test` runs

### Changed

- `main()` now uses `parse_args()` instead of `parse_known_args()`; unknown
  flags are rejected natively by argparse — `_validate_qt_argv` removed

### Fixed

- `{L}` search-pattern token now matches Unicode letters; accented Latin
  (`é`, `ê`, `ü`, …), Cyrillic, Greek and all other Unicode letter categories
  are captured correctly — was limited to ASCII `[a-zA-Z]`, now uses
  `[^\W\d_]` which covers all `\w` characters that are neither digits nor
  underscores
- Qt built-in translations are now loaded alongside the application catalogue
  so dialog buttons (`OK`, `Cancel`, `Yes`, `No`, …) are correctly translated
  when a non-English language is selected
- Pattern help dialog: HTML-escaped `{1:&lt;12}` so the browser no longer
  interprets `<12>` as an HTML tag
- Fifteen `# pragma: no cover` guards on reachable logic replaced by targeted
  tests: case-insensitive no-match in `rename_using_plain_text`, zero-width
  regex guard, `{newnum}` CLI branch (start value, invalid start, no-match,
  field error, collision k+=1), rename failure exit path, `main()` headless
  dispatch, `_parse_exif_datetime` on malformed input, `_read_iptc` unknown
  key, `_apply_case` unknown modifier

## [1.2.0] - 2026-06-09

### Added

- **Shortcuts menu** (`Go → Shortcuts`): navigate instantly to system directories
  (Home, Desktop, Documents, Downloads, Pictures, Music, Videos on all platforms;
  GTK bookmarks on Linux) and user-defined shortcuts
- Right-click on any directory in the tree to **Add as shortcut**; shortcuts are
  persisted to `shortcuts.json` in the user config directory
- **Edit Shortcuts** dialog (`Go → Edit Shortcuts`): reorder (Move up / Move down)
  and remove user-defined shortcuts
- **File information window** (`View → File information`): non-modal window that
  shows the actual values of all replacement fields (`{date}`, `{mdatetime}`,
  `{dir}`, `{im:…}`, `{au:…}`, `{vi:…}`, …) for the currently selected file;
  updates live as the selection changes
- **Restore last opened directory** setting in the new *Behaviour* group of the
  Settings dialog; when enabled, the app reopens the last accessed directory at
  startup (CLI-provided directory always takes priority; default: disabled)
- `make run` now accepts an `ARGS` variable to forward arguments and options to
  the program (e.g. `make run ARGS="--debug /some/dir"`)

### Fixed

- `email.utils` was incorrectly listed in PyInstaller `excludes`, causing
  `importlib.metadata` calls in the About dialog to fail in packaged builds
- CI `test` job now compiles `.mo` catalogues before running the test suite,
  fixing four `test_i18n.py` failures (`available_languages()` globs `.mo` files
  which are gitignored and were absent on the runner)

### Changed

- Executable names are now lowercase in the PyInstaller spec and CI artifact globs
  (e.g. `pbrenamer-1.2.0-linux-x86_64` instead of `PBRenamer-…`)
- `pybabel extract` now uses `--no-location` to omit source-file/line-number
  comments from `.po` files; `make translate` is idempotent on an unchanged
  source tree, fixing `make dist` always producing a `dev` build instead of
  using the git tag version

## [1.1.0] - 2026-06-01

### Added

- `srcdist` Makefile target: produces a source archive
  `dist/pbrenamer-<ver>-src.tar.gz` via `git archive`
- `tools/git_version.sh`: derives the version string from the exact Git tag
  when HEAD is tagged and the working tree is clean, falls back to `dev`;
  used by both `dist` and `srcdist` targets

### Changed

- i18n toolchain replaced: `xgettext`/`msgmerge`/`msgfmt`/`msginit` removed in
  favour of `pybabel extract`/`update`/`compile`/`init`; `babel.cfg` mapping
  file added; `gettext` dependency replaced by `babel` in `environment.yml`

### Removed

- `.mo` compiled catalogues removed from the repository (now gitignored); the
  CI regenerates them via `pybabel compile` before each PyInstaller build

## [1.0.0] - 2026-05-03

### Added

- Translations for six new languages: German (`de`), Spanish (`es`), Italian
  (`it`), Russian (`ru`), Vietnamese (`vi`), and Simplified Chinese (`zh_CN`)
- All 272 translatable strings covered in each new locale; `.mo` files compiled
  and committed alongside the `.po` sources

## [0.3.2] - 2026-04-25

### Fixed

- `docs/conf.py`: read `release` and `version` dynamically from
  `pbrenamer.__version__` instead of a hard-coded string, so the Sphinx build
  always reflects the current version without a manual update

## [0.3.1] - 2026-04-25

### Fixed

- README: remove insert/delete at position and manual rename from feature
  list (functions exist in `filetools.py` but are not wired to the GUI)

## [0.3.0] - 2026-04-25

### Added

- Complete Sphinx documentation: user guide (GUI usage, all search modes,
  replacement fields reference, headless CLI reference) and API reference
  (autodoc for all modules)
- `docs/conf.py` generates `changelog.rst` from `CHANGELOG.md` at build time;
  the generated file is gitignored

## [0.2.0] - 2026-04-24

### Added

- Non-modal help dialogs for search and replace patterns, with geometry
  persistence (position and size saved across sessions)
- Help dialog content fully translated (English and French); field-name tokens
  left in code syntax, all descriptions and headers localised
- Log-level preference in the Settings dialog (DEBUG / INFO / WARNING / ERROR /
  CRITICAL, default INFO); applied at startup and immediately on change
- CLI flags `--debug` / `-d`, `--verbose` / `-v`, `--quiet` / `-q` to override
  the saved log-level preference at launch
- Debug traces throughout the codebase via Python `logging` (file listing,
  per-file preview, rename operations, metadata reads, template parsing)
- `.ui` files for the About, Settings and History dialogs; all dialogs now
  follow the Designer → `pyside6-uic` workflow
- `WindowState.save_geometry` / `load_geometry` for named secondary-window
  geometry slots

### Fixed

- CI "Compile Qt UI files" step now compiles all `*.ui` files instead of only
  `main_window.ui`, fixing `ModuleNotFoundError` for the new dialog modules

## [0.1.0] - 2026-04-23

### Added

- Live-preview rename table with per-row conflict highlighting; Rename button
  disabled until all conflicts are resolved
- Flexible renaming rules: pattern search/replace, text substitution, case
  transforms, insert/delete at position, counter, date stamps, parent-folder
  name, and manual rename
- Keep-extension option so transforms apply to the stem only
- Multi-selection — apply rules to selected files only
- Recursive directory traversal
- Directory entries shown in a distinct colour
- One-click undo of the last rename batch
- Pattern preset save/restore (persisted per user)
- Case-aware conflict detection honouring the filesystem's actual
  case-sensitivity (probed at runtime)
- Language settings dialog; language preference persisted across sessions
- Internationalisation via gettext — English and French bundled
- Platform abstraction layer (`platform/`) covering Linux (XDG), macOS, and
  Windows for config/data directories, filesystem probing, and locale detection
- Standalone executable builds via PyInstaller for Linux, macOS, and Windows
- CI/CD pipeline: test → pre-commit hooks → 3-platform build → GitHub release
  on semver tag
- `make bump-patch / bump-minor / bump-major / bump-set` targets backed by
  `tools/bump_version.py` for atomic version increments
- `NOCONDA=1` Makefile flag to bypass conda wrapping when tools are on `PATH`
