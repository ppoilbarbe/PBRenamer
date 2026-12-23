User Guide
==========

.. contents:: On this page
   :local:
   :depth: 2

Installation
------------

PBRenamer is distributed as a standalone executable.  Download the archive for
your platform from the `GitHub Releases
<https://github.com/ppoilbarbe/PBRenamer/releases>`_ page, extract it, and run
the binary directly — no Python installation required.

.. _optional-dependencies:

Optional dependencies
~~~~~~~~~~~~~~~~~~~~~

The executables include everything.  When PBRenamer is installed with
``pip``, some features need optional extras:

``pip install pbrenamer[meta]``
    Pillow, mutagen and pymediainfo: the ``{im:…}``, ``{au:…}`` and
    ``{vi:…}`` metadata fields.

``pip install pbrenamer[images]``
    pyexiv2, pillow-heif and Pillow: thumbnails of HEIC files, rotation,
    EXIF orientation, and the metadata panel of the image viewer.

``pip install pbrenamer[completion]``
    shtab: the shell completion (see :ref:`shell-completion`).

Lossless rotation of JPEG files also needs the ``jpegtran`` program (from
libjpeg-turbo) on the ``PATH``.

Launching
---------

GUI mode
~~~~~~~~

Run the binary (or ``python -m pbrenamer`` from a development environment)::

    pbrenamer [PATH]

*PATH* is the starting folder; if it is omitted the current working
directory is used.  If *PATH* is a file, PBRenamer opens its folder with
that file selected, so that a rename only applies to it; a file that the
list does not show (list mode, filter) is reported in the status bar and
nothing is selected.  A *PATH* that does not exist is reported in the status
bar, and its nearest existing parent folder is shown.  ``--profile NAME`` opens the window on a given :ref:`profile
<profiles>` instead of the default one.  Qt platform options such as
``--style`` and ``--platform`` are forwarded to Qt and can be appended after
the positional argument.

On macOS, the PBRenamer application is also offered in the Finder's **Open
With** menu for folders and files, and accepts a folder or a file dropped on
its Dock icon, even while it is running: it is opened as a *PATH* would be.

Headless (no-GUI) mode
~~~~~~~~~~~~~~~~~~~~~~

Pass ``--search``, ``--saved`` or ``--schema`` to activate headless mode.
PBRenamer will list, rename, and exit without opening any window::

    pbrenamer --search PATTERN --replace REPLACEMENT [options] [PATH]
    pbrenamer --saved  NAME    [overrides…]            [PATH]
    pbrenamer --schema FIELDS  --dest ROOT [options]   [PATH]

As in the GUI, a file as *PATH* stands for its folder with only that file
selected (see ``--select``).  A *PATH* that does not exist is an error.

See :ref:`cli-reference` for the full flag list and :ref:`cli-examples` for
worked examples.

The GUI
-------

The window has a directory tree on the left, the file list on the right, and
below them the rule panel with two tabs, **Pattern** (search and replace,
described in this chapter) and **Schema** (see :ref:`schema-mode`).  The
action bar at the bottom holds the **Undo**, **Preview**, **Clear**,
**Renumber** and **Rename** buttons.  The menus are **File**, **Edit**,
**Profile**, **Images**, **Shortcuts** and **Help**; the **Edit** menu
starts with the actions of these buttons.  The name of the current
:ref:`profile <profiles>` is shown in the window title.

The right end of the status bar counts the files: ``SS/TT``, the number of
selected files out of the listed ones.  In :ref:`sidecar mode
<sidecar-files>`, it reads ``XX/YY (SS/TT)``: ``XX/YY`` counts the main
files only (selected / listed), sidecars left out, and ``SS/TT`` every
file, sidecars included.

.. _toolbars:

Toolbars
~~~~~~~~

The options above the file list are grouped in four toolbars, on one row by
default:

**Display**
    **Show**, **Recursive**, **Thumbnails** and **Dates**.

**Sort**
    **By date** and **Reversed**.

**Renaming**
    The Extension mode, **Sidecar mode** and **Auto-preview**.

**Filters**
    The **Filter** field and, when enabled, the
    :ref:`sidecar filter <sidecar-filter>`.

Two more toolbars, hidden by default, hold buttons for the actions of the
**File** and **Images** menus, on a row of their own above the options:

**File**
    **Open**, **Open with…**, **Template**, **Redate…**, **Delete**,
    **Orphan sidecars…**, **Information** and **Refresh**.

**Images**
    **View**, **Rotate 90° left**, **Rotate 180°**, **Rotate 90° right**,
    **Apply EXIF orientation** and **Force EXIF orientation to 0°**.

Their buttons do what the menu entries do, on the same files, and are greyed
out in the same cases.  They show the icon only: hover a button to read the
name of its action and its shortcut.  The size of their icons is the
**Toolbar icon size** of :ref:`settings`.

Drag a toolbar by its handle to move it along the row, to another row, or to
the bottom of the window.  The option toolbars stay in the top or bottom
area: they cannot float or stand vertically.  The **File** and **Images**
toolbars can also stand vertically on the left or right side of the window.

**Tools ‣ Toolbars**, also shown by right-clicking a toolbar or the menu bar,
shows or hides the **Display**, **Sort**, **Renaming**, **File** and
**Images** toolbars; **Filters** always stays shown.  **Reset** puts every
toolbar back in its default place, shows the option toolbars and hides
**File** and **Images**.

When the window is too narrow for a toolbar, its last options go behind an
arrow button at its end: click it to reach them.

The layout of the toolbars is saved with the window and is the same for every
profile.  The values of the options belong to the profile: see **Restore
toolbar state** in :ref:`settings`.

Opening a folder
~~~~~~~~~~~~~~~~

Select a folder in the directory tree, or drag a directory onto the window,
to load its contents.  Use the **Recursive** checkbox to include
sub-directories.  The **Filter** field
accepts a glob pattern (e.g. ``*.jpg``) to restrict the listing.

Use the **Show** combo to display *Files only*, *Directories only*, or *Files
and directories*.  The **By date** checkbox sorts the files by modification
date instead of by name, and **Reversed** reverses the order; folders always
stay first.  The list follows changes made on disk by other programs.

A folder opens with nothing selected and its first row current.  When you come
back to a folder already visited, the files that were selected when you left
it are selected again, so **Rename** applies to them only.  Files that are no
longer listed are ignored, and a folder left with nothing selected, or only
its first file, is not remembered.  The remembered selections are forgotten
when :ref:`sidecar mode <sidecar-files>` is switched on or off, when another
profile is selected, and when PBRenamer closes.  This can be turned off in
**Profile configuration…**, *Display* tab.

**File → Open current folder** (**Ctrl+Enter**) shows the folder selected in
the tree in the file manager.  The context menu of the directory tree offers:

**Open** (**Ctrl+Enter**)
    Show the folder in the file manager.

**Create folder…**
    Create a new folder inside the folder that was right-clicked.

**Add as shortcut…**
    Add the folder to the **Shortcuts** menu under a name to choose, the
    folder name by default (see :ref:`shortcuts-menu`).

The file list
~~~~~~~~~~~~~

The main table shows:

* **Thumbnail** — optional, see :ref:`thumbnails`.
* **Original** — the current file name on disk.
* **Sidecar** — optional, see :ref:`sidecar-column`.
* **Preview** — the name after renaming.  The cell is empty when the current
  pattern does not match the file.  Rows shown in a distinct colour are
  directories.
* **Date** — optional, see :ref:`date-column`.

Click **Preview** (**Ctrl+R**) to compute the Preview column, or check
**Auto-preview** to recompute it whenever the pattern or an option changes
(the delay is set in :ref:`settings`).  **Clear** empties the column.

Rows with a naming conflict are highlighted in red and marked with a warning
icon, also visible on selected rows; its tooltip gives the reason (same new name
as another file, or a file with this name already exists).  The **Rename**
button is disabled until all conflicts are resolved.

You can select a subset of rows with the usual keyboard/mouse modifiers
(Shift+click, Ctrl+click).  Renaming then applies only to the selected files;
with no selection it applies to every listed file.  **Tab** moves the focus
between the directory tree and the file list; the one that has it is framed
in the highlight color, and the selection of the other one turns grey.

Drag and drop
~~~~~~~~~~~~~~

Files and directories can be dragged:

* between the directory tree and the file list,
* between PBRenamer and external applications (a file manager, another
  window),

to copy or move them.  The action taken (copy or move) follows the standard
OS/Qt drag modifier keys — the default action is a move; hold the platform's
copy modifier (e.g. **Ctrl** on Linux/Windows) to force a copy instead.
Custom cursors indicate the resulting action while dragging.

In :ref:`sidecar mode <sidecar-files>`, a dragged file takes its sidecars
along.  Otherwise sidecars are independent files: only the dragged files are
copied or moved.

If any dropped item would overwrite an existing file or directory, a single
confirmation dialog lists how many collide and offers **Overwrite**, **Skip**
(collisions only — everything else still proceeds), or **Cancel** (nothing is
copied/moved). Dropping a folder into itself or one of its own
sub-directories is rejected with an error.

Moves and copies are both recorded on the undo stack: **Undo** moves the
files back, or deletes the copies (the original files are left in place).

Configuring the rename rules
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The right-hand panel contains all renaming controls.

Search field
^^^^^^^^^^^^

Enter the search expression in the **Search** combo.  Three modes are
available via the adjacent selector:

``Pattern``
    Wildcard-based matching.  See :ref:`pattern-mode`.

``Regex``
    Full Python ``re``-module syntax.  See :ref:`regex-mode`.

``Plain``
    Literal string matching.  See :ref:`plain-mode`.

Click the **?** button next to the search field to open the non-modal Search
Patterns help dialog.

Replace field
^^^^^^^^^^^^^

Enter the replacement expression.  The syntax is the same for all three search
modes.  See :ref:`replacement-fields` for the complete field reference.

Click the **?** button next to the replace field to open the non-modal
Replacement Fields help dialog.

.. _event-field:

Event field
^^^^^^^^^^^

The **Event** field, under the replace field, holds a free text that the
replacement pattern uses through the ``{event}`` field.  It lets one pattern
serve several series of files: only the event changes, not the pattern (on
the command line, give it with ``--event`` instead of typing the whole
``--replace`` again).  The text cannot contain ``/`` or ``\``, which separate
folders.

For instance, the search pattern ``{X}`` with the replacement::

    {im:DateTimeOriginal:%Y-%m-%d} - {event} - {im:DateTimeOriginal:%H-%M-%S} - {newnum:02}

renames any series of photos after their shooting date and time.  Typing
``Sarah birthday`` in the **Event** field personalizes the series:
``2025-02-09 - Sarah birthday - 15-37-00 - 01.jpg``…

Like the other fields, ``{event}`` accepts a case, an alignment and a
default: ``{event:+}`` writes it in uppercase.  When the **Event** field is
empty, ``{event}`` is absent: its default is used if it has one
(``{event::}`` gives nothing), otherwise the files are shown in error.

.. _extension-mode:

Extension mode
^^^^^^^^^^^^^^

Controls how the file extension is handled during rename.  Choices:

* *Keep extension* (default) — the search/replace pattern is applied to the
  file *stem* only; the extension is preserved unchanged.
* *Extension in lowercase* — the extension is preserved but forced to
  lowercase (e.g. ``.JPG`` → ``.jpg``).
* *Extension in uppercase* — the extension is preserved but forced to
  uppercase (e.g. ``.jpg`` → ``.JPG``).
* *Normalize extension* — the extension is looked up (case-insensitively) in
  the extension normalization table (**Edit → Settings… → Extension
  Normalization** tab) and replaced accordingly (e.g. ``.jpeg`` → ``.jpg``);
  left unchanged if not found in the table.  The **Extension case** chosen in
  the same tab is then applied to every extension, listed in the table or
  not.
* *Modify extension* — the search/replace pattern is applied to the full file
  name, including the extension.

The normalization table is managed from the **Extension Normalization** tab
of the Settings dialog (**Edit → Settings…**): add, remove, or clear
``from → to`` extension mappings (both sides without the leading dot).

The **Extension case** of the same tab sets the case of every extension
handled by *Normalize extension*, after the table: **Unchanged** (default:
the extension is kept as the table gives it, or as it is when not listed),
**Lowercase** or **Uppercase**.  For instance, with ``jpeg → jpg`` and
**Uppercase**, ``photo.jpeg`` becomes ``photo.JPG`` and ``scan.png`` becomes
``scan.PNG``.

Changes to the table and to the case apply immediately and are kept even if
the dialog is later cancelled.

The Extension mode and the **Sidecar mode** checkbox apply to both rule
tabs, and each tab remembers its own values: switching tabs shows the values
of the new tab.  In the Schema tab, *Modify extension* is greyed out (the
schema replaces the whole name, so the extension would be lost); its values
are stored in the profile, *Extension in lowercase* and sidecar mode on by
default.

.. _sidecar-files:

Sidecar files
^^^^^^^^^^^^^

A **sidecar file** is a file associated with a *base file* by a name suffix —
for example ``photo.jpg`` (base file) and ``photo.xmp`` or
``photo.info.json`` (sidecars). PBRenamer can detect these relationships,
group the files together in the list, and rename an entire group in one
operation.

Enabling sidecar mode
""""""""""""""""""""""

The **Sidecar mode** checkbox, next to the Extension mode combo, turns the
feature on, whatever the Extension mode.  Its checked/unchecked state is
remembered like the Extension mode itself, both in the toolbar state and in
named presets.

Outside sidecar mode, sidecar suffixes are just noise: a sidecar is an
ordinary file, fully independent of its base file.  Selecting, renaming,
moving, copying or deleting a file never involves its sidecars, so these
operations can leave orphan sidecars behind (**File → Orphan sidecars…**
lists them, see :ref:`file-tools`).

How grouping works
"""""""""""""""""""

Each file is classified into one of four categories based on its own
extension: **Images**, **Video**, **Audio**, or **Other** (anything not
recognised as an image/video/audio base extension — this also includes
sidecar-only files such as a bare ``.xmp``). Each category has its own
configurable list of:

* **base extensions** — which extensions make a file a candidate *base* for
  that category (not applicable to *Other*, which is the catch-all);
* **sidecar suffixes** — which name suffixes, when found at the end of a
  file name, mark it as that category's sidecar.

A fifth, **Common** list of sidecar suffixes applies to every category in
addition to its own list.

For a candidate sidecar file, PBRenamer looks — within the same directory
only — for base files whose stem (the part before the matched suffix) and
category match. A sidecar suffix is only searched among *its own potential
base file's category* (plus the common list); it is never matched against
unrelated categories.

* **Exactly one** matching base file → the sidecar joins that base's group.
* **No** matching base file → the file is left ungrouped, exactly as if
  sidecar mode were off.
* **More than one** matching base file — whether all candidates are in the
  same category (e.g. ``clip.xml`` matching both ``clip.jpg`` and
  ``clip.png``, both images) or in different categories (e.g. ``clip.xml``
  matching an image ``clip.jpg`` *and* a video ``clip.avi``, because
  ``.xml`` is a sidecar suffix for both) — this is an explicit,
  **unrenamable ambiguity**. The sidecar and *every* candidate base file
  involved are flagged with an error explaining the conflict; none of them
  can be renamed until the ambiguity is resolved (e.g. by removing or
  renaming one of the conflicting files, or by adjusting the category
  configuration).

If a suffix is only configured as a sidecar suffix for one category, a file
of another category with the same stem never causes ambiguity: with
``.xml`` configured as an image-only sidecar suffix, ``clip.xml`` +
``clip.jpg`` (image) + ``clip.avi`` (video) has a single candidate
(``clip.jpg``) — ``clip.xml`` joins its group, and ``clip.avi`` stays an
independent, ungrouped file.

Selection, preview, and renaming
"""""""""""""""""""""""""""""""""

While sidecar mode is active:

* Sidecar rows are shown in a distinct colour in the file list; ambiguous
  rows are shown as errors (like any other conflict), disabling the
  **Rename** button until resolved.
* Selecting any file in a group — the base or any of its sidecars —
  automatically selects the whole group.
* The rename pattern is applied to the base file as usual, according to the
  Extension mode; each sidecar reuses the new stem of its base file,
  followed verbatim by its own sidecar suffix (case preserved as found on
  disk), whatever happens to the base extension: the suffix itself is never
  altered.
* Renaming a group is a single operation: the base file and all its
  sidecars are renamed together, recorded as one batch on the undo stack, so
  **Undo** restores the whole group at once.

.. _sidecar-categories:

Configuring categories
"""""""""""""""""""""""

Open **Profile → Sidecar Files…** to configure the base extensions and
sidecar suffixes for each category; they belong to the current profile. The dialog has one tab per base category
(*Images*, *Video*, *Audio*, *Other*) plus a *Common* tab:

* Each *base extensions* list (Images/Video/Audio only — *Other* has no such
  list, it is the catch-all) and each *sidecar suffixes* list can be edited
  with add/remove controls; an extension already assigned to a different
  category is rejected with a warning naming the conflicting category.
* Each list has its own **Restore defaults** button.
* Changes apply immediately and persist across sessions
  (``sidecar_config.json`` in the folder of the current profile), independently of
  whether the dialog is later closed or cancelled.

Sidecar grouping is also available in :ref:`headless mode <cli-reference>`
via ``--sidecar-mode`` / ``--no-sidecar-mode``.

Post-processing options
^^^^^^^^^^^^^^^^^^^^^^^

These transforms are applied *after* the search/replace step, in the order
listed:

**Separator**
    Convert between space-like delimiters.  Choices:

    * *None* — no conversion (default)
    * *Space → underscore*
    * *Underscore → space*
    * *Space → dot*
    * *Dot → space*
    * *Space → dash*
    * *Dash → space*

**Case**
    Apply a case transform to the result:

    * *None* — no change (default)
    * *UPPER CASE*
    * *lower case*
    * *Capitalize* (first character upper, rest lower)
    * *Title Case* (each word capitalised)

**Strip accents**
    Remove diacritics via Unicode NFD normalisation (``á → a``, ``ü → u``).

**Collapse duplicates**
    Collapse consecutive identical separator characters (``.``, ``-``, ``_``,
    space) into one.

Presets
^^^^^^^

The search and replace combos keep a history of the patterns used (most
recent first); the button next to each combo adds the current pattern to it.
**Profile → Histories…** edits the search, replacement and :ref:`sidecar
filter <sidecar-filter>` histories: add, remove, reorder, sort, or clear.

The **Save** field gives the current settings a name: type a name and click
**Save**, pick it later from the same drop-down to restore it, or click
**Delete** to remove it.  Named saves can also be loaded with ``--saved`` in
headless mode.  Histories and named saves belong to the current
:ref:`profile <profiles>`.

Applying renames
~~~~~~~~~~~~~~~~

Click **Rename** (**F2**) to apply the renames shown in the Preview column.
The button shows how many files will be renamed, e.g. **Rename (12)**, and is
only enabled when a preview is displayed and has no conflict.  The status bar
reports how many files were renamed.

Renaming is atomic: every target is checked first, and if one of them fails
during the operation, the renames already done are rolled back.  When the new
name contains a folder (a :ref:`schema <schema-mode>` or a ``{dest}``
template), missing folders are created; the source folders left empty can
be removed (see :ref:`empty-folders`).  After a rename the Preview column
is cleared.

Undo
~~~~

Click **Undo** (**Ctrl+Z**) to revert the most recent batch; in a text
field, **Ctrl+Z** undoes the typing instead.  Each rename batch is
recorded on an undo stack; the button label shows the number of available
batches (e.g. **Undo (3)**) when more than one is queued.  Moves made by drag
and drop, :ref:`rotations and EXIF orientation resets <image-rotation>`,
:ref:`new file dates <redate-files>` and deletions to a trash (see
:ref:`deletion-modes`) are recorded on the same stack.

**Tools ‣ Undo stack…** opens a window listing the content of the undo stack,
the most recent operation at the top: it is the one **Undo** reverts first.
Each operation shows its time and the number of files; expand it to see the
files.  The window can stay open while you work: it is updated after every
operation and every undo.

.. _shortcuts-menu:

Shortcuts
~~~~~~~~~

The **Shortcuts** menu provides one-click navigation to common directories.

**System directories**
    The top of the menu lists platform directories (Home, Desktop, Documents,
    Downloads, Pictures, Music, Videos).  On Linux, GTK bookmarks are shown
    instead when the file ``~/.config/gtk-3.0/bookmarks`` (or
    ``~/.gtk-bookmarks``) exists.

**User-defined shortcuts**
    Right-click any directory in the left-hand tree and choose
    **Add as shortcut…**, then confirm or change the proposed name (the
    folder name).  The entry is appended to the shortcuts list of the
    current :ref:`profile <profiles>` and persisted between sessions.  A
    folder that already has a shortcut is not added again.

**Editing shortcuts**
    Choose **Shortcuts → Edit shortcuts…** to open the *Edit Shortcuts*
    dialog, where shortcuts can be renamed with *Rename…* (or a double
    click), reordered with *Move up* / *Move down* or removed.

File information
~~~~~~~~~~~~~~~~

Choose **File → Information** (**Ctrl+I**, also in the context menu of the
file list) to display a non-modal window listing the actual values of every replacement
field for the selected file.  Double-click a field to insert it into the
replacement pattern.

The window has three groups:

* **Universal fields** — ``{date}``, ``{datetime}``, ``{mdatetime}``,
  ``{cdatetime}``, ``{dir}``; values are read from the file system.
* **Batch fields** — ``{0}``, ``{1}``/``{2}``…, ``{num}``, ``{newnum}``,
  ``{re:name}``; labelled *Computed* (they depend on the active pattern).
* **Metadata fields** — ``{im:…}``, ``{au:…}``, or ``{vi:…}`` depending on
  the file type; values are read from the file's embedded metadata.

The window updates live whenever the selection changes.

Help
~~~~

The **Help** menu opens this **User guide** in the web browser, in the
language of the interface, and the **Keyboard and mouse shortcuts…** window
(**F1**), which lists every shortcut of the main window and of the image
viewer.

.. _profiles:

Profiles
--------

A **profile** is a named set of settings for one way of working: for
instance a ``default`` profile that renames documents in place with the
Pattern tab, and a ``photos`` profile that sorts pictures into a folder tree
with the Schema tab, thumbnails and the sidecar column.  Switching profiles
switches all of this at once.

A profile holds:

* the :ref:`renaming modes <renaming-modes>` it allows, the tab shown at
  start-up (Pattern or Schema) and the Schema tab settings
  (number and titles of the fields, destination, video marker and its
  position, fill gaps);
* the :ref:`sidecar <sidecar-files>` categories and suffixes;
* the :ref:`conversion tables <conversion-tables>`;
* the display options (thumbnails and their size, sidecar column, date
  column, sidecar filter, sort by date, remembered selections, history length), the file options (deletion) and
  the image viewer options (zoom, EXIF orientation, metadata panel);
* the histories (search, replacement, schema fields, sidecar filter) and the
  named saves;
* the user-defined :ref:`shortcuts <shortcuts-menu>`;
* the last folder and the values of the toolbar options (not the layout of
  the toolbars, saved with the window).

Managing profiles
~~~~~~~~~~~~~~~~~

The **Profile** menu lists the profiles: choose one to switch to it.  It also
offers:

**New profile…** (**Ctrl+N**)
    Create a profile with the default settings and switch to it.

**Duplicate profile…** (**Ctrl+Shift+D**)
    Copy the current profile under a new name and switch to the copy.

**Rename profile…**
    Give the current profile a new name.

**Delete profile…**
    Permanently delete a profile and all its settings.

**Profile configuration…** (**Ctrl+,**)
    Configure the current profile (see below).

**Sidecar Files…**
    Configure the :ref:`sidecar file <sidecar-files>` categories of the
    current profile (see :ref:`sidecar-categories`).

**Histories…**
    Edit the histories of the current profile: search, replacement, sidecar
    filter and schema fields.

**Conversion Tables…**
    Edit the :ref:`conversion tables <conversion-tables>` of the current
    profile.

Profile names may contain letters, digits, ``-`` and ``_``.  A profile whose
name starts with ``-`` is **hidden**: it is not listed in the menu and is
never reopened at start-up, but it can be used with ``--profile``.  At least
one visible profile always exists: the last one can be neither deleted nor
hidden, and ``default`` is created again if none is left.  Apart from that,
``default`` is a profile like any other.

At start-up, PBRenamer opens the **default profile** chosen in
:ref:`settings`: by default the last profile used, or always the same
profile.  ``--profile NAME`` selects another one, in the GUI as in headless
mode.  Choosing a fixed default profile makes command-line runs without
``--profile`` predictable, whatever profile was last used in the GUI.

When the default profile no longer exists (it was deleted, renamed outside
PBRenamer or hidden), PBRenamer never picks another one by itself: the GUI
asks which profile to open (cancelling quits), and headless mode exits with
an error, as with an unknown ``--profile``.  Deleting the default profile
from the **Profile** menu warns about it; the setting keeps its name, shown
as *not found* in the Settings dialog, until another default profile is
chosen.  Renaming the default profile from the menu updates the setting.

Profile configuration
~~~~~~~~~~~~~~~~~~~~~

**Profile → Profile configuration…** has the **Renaming modes** list (see
:ref:`renaming-modes`) and four tabs.

**Schema**
    Number of fields of the schema, the title of each field (shown above it
    in the Schema tab), the video marker, and whether the schema renames
    directories too (see :ref:`schema-mode`).

**Display**
    Thumbnails (shown or not, maximum width and height), the sidecar column
    and the sidecar content filter (shown or not), the extension of the
    sidecar created by a double-click, whether empty sidecar files are
    deleted when a folder is loaded, whether the :ref:`date column
    <date-column>` is shown, whether the selection of each folder is
    remembered, and the maximum number of entries kept in each history.

**Files**
    Deletion: what happens to the deleted files (see
    :ref:`deletion-modes`), whether to ask for a confirmation, and the
    number of files above which the confirmation only gives their count.
    Folders left empty: whether to remove them after a deletion, after a
    rename, after a move by drag and drop, and their parents left empty in
    turn (see :ref:`empty-folders`).

**Image viewer**
    Zoom step, maximum zoom, side of the metadata panel, and whether images
    are shown turned as their EXIF orientation says (also applies to the
    thumbnails).

.. _renaming-modes:

Renaming modes
~~~~~~~~~~~~~~

The **Renaming modes** setting of the profile offers three choices: **All**
(default), **By pattern** and **By schema**.  Limit a profile to one mode when
the other one is of no use in it, to avoid renaming files from the wrong tab.

The tab of the disabled mode can still be opened, but its content is disabled
and a message in red says why.  Nothing can be previewed or renamed from it, and
PBRenamer always opens the profile on the other tab.  Without the Schema mode,
**Template** is disabled; without the Pattern mode, metadata fields cannot be
inserted in the replacement pattern.  The values of the disabled mode are kept.

This setting does not apply to the command line, where the mode is always
explicit (``--search``, ``--saved`` or ``--schema``).

.. _deletion-modes:

Deleted files
~~~~~~~~~~~~~

The **Deleted files** setting of the profile offers three choices:

**Move to the system trash** (default)
    The files go to the trash of the desktop, where they stay until it is
    emptied.  The deletion can be undone with **Undo**.

**Move to the session trash**
    The files go to a trash of PBRenamer's own, in its cache folder.  The
    deletion can be undone with **Undo** as long as PBRenamer is open: the
    session trash is emptied when it closes, which deletes the files for
    good.  Each running PBRenamer has its own session trash; the one left
    by a PBRenamer that stopped unexpectedly is removed at the next start.
    The files are moved, never copied: those on another file system than
    the session trash (another disk, a USB drive, a network share) can only
    be deleted permanently, after a confirmation that is always asked.

**Delete permanently**
    The files are removed at once and cannot be restored.

.. _empty-folders:

Folders left empty
~~~~~~~~~~~~~~~~~~

The **Remove the folders left empty** options of the profile are off by
default:

**After a deletion**
    The folders that deleting files leaves empty are removed, whatever the
    deletion mode.

**After a rename**
    The folders that renaming or moving files leaves empty are removed, for
    instance after sorting files into a :ref:`schema <schema-mode>` tree.

**After a move by drag and drop**
    The folders that moving files by drag and drop leaves empty are
    removed.  It is off by default, like in a file manager.

**Also their parents left empty**
    The parent folders that become empty in turn are removed too.  Without
    this option, only the folders that held the files are removed.

The displayed folder is removed too when it is left empty; the nearest
parent folder still there is then displayed.  The home folder and the
root of a disk are never removed.  **Undo** recreates the removed folders
along with the files.  The command line follows the options of the profile
it uses.

.. _schema-mode:

Schema Mode
-----------

The **Schema** tab sorts files into a folder tree built from a few fields,
for instance a place, a year and a subject.  With the fields ``Paris``,
``2024``, *(empty)*, ``Street``, *(empty)*, ``###`` and the destination
``~/Photos``, the file ``IMG_0012.jpg`` becomes::

    ~/Photos/Paris/2024/Street/Paris_2024_Street_013.jpg

The rules are:

* every non-empty field, in order, is both a folder level under the
  destination and a part of the name, joined with ``_``;
* a field made only of ``#`` is the **counter**, padded to the number of
  ``#``; at most one field may be a counter, and it is always placed at the
  end of the name;
* empty fields are skipped;
* a field may not contain ``_``, ``.``, ``/`` or ``\``;
* the extension is kept, as the :ref:`Extension mode <extension-mode>` of the
  Schema tab says (in lower case by default).

The counter continues after the highest number already used in the target
folder by files of the same name, so that a new batch never overwrites
earlier ones.  With **Fill gaps** checked, it takes the smallest free numbers
first.  Images and videos are numbered separately.

Each field keeps a history of its values (most recent first) in its
drop-down list.  The history is updated when a rename or a renumbering
succeeds.

Destination
~~~~~~~~~~~

The **Destination** field is the root of the folder tree.  It must be an
absolute path; the first button next to it chooses it.  The second one shows
the destination folder in the directory tree; it is greyed out while that
folder does not exist.  Missing folders are created when renaming; the source
folders left empty can be removed (see :ref:`empty-folders`).

Video marker
~~~~~~~~~~~~

A **video marker** (set in **Profile configuration…**, *Schema* tab) is a text
added to the name of video files only, so that they are easy to tell apart:
with the marker ``vid``, a video becomes ``Paris_2024_Street_vid_001.mp4``.
The small radio buttons between the fields choose where the marker goes,
from before the first field to after the last one.

Sidecars in schema mode
~~~~~~~~~~~~~~~~~~~~~~~

The **Sidecar mode** checkbox applies to the Schema tab too (on by
default).  When it is on, each sidecar follows its base file and takes its
new name.  A sidecar without a base file (an *orphan*) is then neither
renamed nor renumbered; its preview reads *orphan sidecar, not renamed*.
**File → Orphan sidecars…** lists them (see :ref:`file-tools`).

When it is off, a sidecar is an ordinary file of the *Other* category: it
is filed and numbered on its own, with the counter of that category, so it
usually no longer matches the number of its base file (``IMG_5.jpg`` may
become ``A_003.jpg`` and ``IMG_5.xmp`` ``A_001.xmp``).

Directories in schema mode
~~~~~~~~~~~~~~~~~~~~~~~~~~

When the list shows directories (**Directories only** or **Files and
directories**), they are left alone by default: their preview reads
*directory, not renamed*, and neither **Rename** nor **Renumber** touches
them.  Check **Rename directories too** in **Profile configuration…**
(*Schema* tab) to move and rename them like files.

With **Recursive** checked, a warning in the Schema tab reminds you that the
files of every sub-directory go into the same destination tree: files coming
from different directories may collide or be numbered together.

Renumber
~~~~~~~~

When the schema has a counter, the **Renumber** button renumbers the
selected files (every listed file if none is selected) from 1, in place,
without moving them.  Like **Rename**, it is only enabled when a preview is
displayed.  Files are renamed through temporary names, so swapping numbers is
safe.

Template
~~~~~~~~

**File → Template** fills the schema from the name of the selected file
and up to three of its parent folders: the parts of the name found in a
field's history go to that field, and a trailing number goes to the counter
field.  A dialog shows the proposed fields before they are filled in.

In headless mode, the same schema is given with ``--schema``, for instance
``--schema 'Paris,2024,,Street,,###' --dest ~/Photos`` (see
:ref:`cli-reference`).

.. _file-tools:

File Tools
----------

PBRenamer includes tools to look at and tidy up the listed files before
renaming or sorting them.  Most of them apply to any file; the image
viewer, the rotations and the EXIF orientation apply to images and videos
only.  Some depend on optional libraries (see
:ref:`optional-dependencies`); an action that cannot work is disabled.

.. _thumbnails:

Thumbnails
~~~~~~~~~~

The **Thumbnails** checkbox of the **Display** toolbar adds a thumbnail column to the
file list.  Thumbnails are loaded in the background, visible rows first.
Their maximum size is set in **Profile configuration…**, *Display* tab.
Double-clicking a thumbnail opens the image in the viewer; double-clicking a
name opens the file with its default application.

.. _sidecar-column:

Sidecar column
~~~~~~~~~~~~~~

When enabled in **Profile configuration…**, the **Sidecar** column shows
whether a file has sidecars: ``●`` followed by their suffixes, or ``○`` for
an image, video or audio file without any.  Double-clicking it opens the sidecar (a menu lets you choose when
there are several).  On a file without a sidecar, it creates an empty one
with the extension set in the profile (for instance ``xmp``) and opens it.

.. _date-column:

Date column
~~~~~~~~~~~

The **Dates** checkbox of the **Display** toolbar adds a **Date** column to the file
list: the modification date of each file, in local time, down to the
millisecond (for instance ``2026-12-10 17:15:02.487``).  It is hidden by
default.  This setting belongs to the current profile; it is also found in
**Profile configuration…**, *Display* tab.  Use it to check the result of :ref:`Redate… <redate-files>` or the
order given by **By date**.

.. _sidecar-filter:

Sidecar filter
~~~~~~~~~~~~~~

When enabled in **Profile configuration…**, a **Sidecar filter…** field
appears in the **Filters** toolbar.  Type a regular expression: only the files having
a sidecar whose content matches it remain listed (case-insensitive, across
lines), together with their sidecars.  The list is filtered as you type;
**Enter** also adds the expression to the filter's own history.  Empty the
field to list every file again.

The File and Images menus
~~~~~~~~~~~~~~~~~~~~~~~~~

The **File** menu holds the actions that apply to any file, the **Images**
menu those that apply to images and videos only.  The context menu of the
file list holds the actions of both.  They apply to the selected files.

In the **File** menu:

**Open** (**Ctrl+O**)
    Open the files with their default application.

**Open with…** (**Ctrl+Shift+O**)
    Choose the application that opens the file.

**Open with** *application* (**Ctrl+Alt+O**)
    Open the files with the application last chosen with **Open with…** for
    their type, named in the menu.  The entry is greyed out when there is
    none, and always on Windows, whose dialog does not tell the application
    chosen.  The shortcut works in the file list and in the image viewer;
    for a file whose type has no last application, it acts as **Open with…**.

**Open or create sidecar**
    One entry per sidecar suffix of the category of the file (see
    :ref:`sidecar-categories`), whether that sidecar exists or not, and
    whatever the sidecar mode.  An existing sidecar is opened; a missing one,
    marked *(new)*, is created empty and opened, as by a double-click in the
    :ref:`Sidecar column <sidecar-column>`.  The menu is greyed out when the
    file is itself a sidecar or when its category has no sidecar suffix.

**Template**
    Fill the schema from the file name (see :ref:`schema-mode`).

**Redate…**
    Give the files evenly spaced modification dates, in the order of the list
    (see :ref:`redate-files`).

**Delete** (**Del**)
    Delete the files (with their sidecars in sidecar mode), to a trash or
    permanently, after a confirmation, as set in the profile (see :ref:`deletion-modes`).  The next file of the list
    is then selected (the previous one after the last row).

**Orphan sidecars…**
    List the sidecar files of the folder that have no base file, then
    delete the selected ones or all of them.

**Information** (**Ctrl+I**) and **Refresh** (**F5**)
    Show the file information window; read the folder again, with the
    metadata of the images (useful after another program changed them).

In the **Images** menu:

**View** (**Enter**)
    Show the selected images and videos in the image viewer.

**Rotate 90° left / 180° / 90° right** (**F6** / **F7** / **F8**)
    Rotate the images without loss.

**Apply EXIF orientation** (**F9**)
    Rotate the pixels as the EXIF orientation tag says, then reset the tag.

**Force EXIF orientation to 0°** (**F10**)
    Set the EXIF orientation tag to normal without rotating the pixels.

.. _redate-files:

Redating files
~~~~~~~~~~~~~~

**File → Redate…** sets the modification dates of the selected files, or of
every listed file when none is selected, in one of two ways:

- **Evenly spaced**: the dates follow the order of the list.  Use it to make
  other programs, which sort by date, show the files in the order you chose
  here.  A single file simply gets the start date.
- **From the metadata**: each image gets the date it was taken (**Shooting
  date**) or scanned (**Digitization date**), as stored in its metadata.

Folders are ignored.  The creation date and the dates stored in the files
(EXIF…) do not change.

Evenly spaced dates
^^^^^^^^^^^^^^^^^^^

**Start date**
    The date of the first file: the earliest current date of the files, or a
    date you enter.

**End date**
    The date of the last file: the latest current date of the files, or a
    date you enter.  The other files are spread evenly between the two.  With
    **Fixed step**, you enter the time between two files instead, and the end
    date depends on the number of files.  The step is a decimal number in the
    unit chosen next to it (second, minute, hour or day): 1.5 day means 1 day
    12 hours, that is 129600 seconds.

The start date must be before the end date, and the files at least one second
apart.  A last date in the future is only a warning.

In sidecar mode, the sidecars are dated right after their main file, with the
same step; the earliest and latest dates are those of the main files only.

Evenly spaced dates are set within a single folder: uncheck **Recursive**
first.

When the list is sorted **By date** and **Reversed**, the files are dated in
the order shown, the first one getting the earliest date: the list is
therefore turned over afterwards.

Some file systems store less precise dates (two seconds on FAT, found on USB
keys and memory cards): use a step of at least two seconds there.

Dates from the metadata
^^^^^^^^^^^^^^^^^^^^^^^

The date of each image is looked for, in this order:

1. in its XMP sidecar (``photo.xmp`` next to ``photo.jpg``), where photo
   managers write the dates you corrected;
2. in its EXIF data (``DateTimeOriginal`` or ``DateTimeDigitized``);
3. in the XMP data embedded in the image.

When an image lacks the chosen date, its other date is used.  An EXIF date has
no time zone: its ``OffsetTime…`` tag is used when present, otherwise the date
is read as local time.  A date without a time of day is ignored.  Raw and HEIF
images are read when the optional exiv2 support is installed.

Files without a date (other files, images without metadata) are left
unchanged; the dialog tells how many.  In sidecar mode, a sidecar gets the
date of its main file.  This mode works in **Recursive** mode too.

**Undo** gives the files their previous dates back.  To see the dates in the
list, show the :ref:`date column <date-column>`.

.. _image-rotation:

Rotation and EXIF orientation
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

JPEG files are rotated with ``jpegtran`` (from libjpeg-turbo), which turns
them without recompressing; other formats are saved by Pillow, without loss
where the format allows it.  Rotations and EXIF resets can be undone with
**Undo**.

Rotations and EXIF resets keep the modification date of the files.  After a
rotation, the EXIF tags giving the pixel size of the image (``ImageWidth`` /
``ImageLength``, ``ExifImageWidth`` / ``ExifImageHeight``) are set to its new
size, when the file has them.

From 50 files on, a progress window shows how many files are done (in sidecar
mode, only the main files are counted).  **Cancel** stops after the current
file: the files already processed stay changed and can be undone.  An
interrupted undo leaves the files not reverted yet on the undo stack.

The image viewer
~~~~~~~~~~~~~~~~

**Images → View** opens the image viewer on the selected images and videos
(a video is shown as a placeholder).  The viewer follows the selection of the
file list.  When another folder is opened in the directory tree with nothing
selected, the viewer shows the first image or video of the new folder (and
the file information window its first file).  It offers:

* zoom modes in the toolbar: fit window (**0** or **X**), actual size
  (**1** or **Z**), fit width (**W**), fit height (**H**), and zoom in and
  out (**+** and **−**); drag to pan, double-click to centre on a point,
  **Ctrl+click** and **Ctrl+right-click** to zoom on a point; when the zoom
  shows only part of the image, the next file shows the same spot (at the
  same place in proportion to its size), to compare a detail from photo to
  photo;
* navigation with the arrow keys: within the selection when several files
  are selected, otherwise to the previous or next file of the list; a
  toolbar button, whose icon shows the current mode, switches between linear
  navigation (stop at the ends) and circular navigation (wrap around);
* a strip of thumbnails of the selection, when several files are selected:
  click one to show it, **Ctrl+click** one to remove it from the strip and
  deselect its file in the list;
* a metadata panel (**I**) showing the EXIF, IPTC and XMP data of the image;
  double-click a field to insert it into the replacement pattern;
* the image actions: open, open with, delete, rotations and EXIF orientation,
  with the same shortcuts as in the main window; **Esc** closes the viewer.
  A toolbar button (**Ctrl+Del**) chooses whether deleting from the viewer
  asks for confirmation: it starts from the *Confirm deletions* setting of
  the profile each time the viewer opens, and changing it leaves the profile
  untouched.
  After deleting the file shown, the viewer shows the next file of the
  selection or, for a single file, the next image or video of the list (the
  previous one after the last); it closes when none is left.

The full list is in **Help → Keyboard and mouse shortcuts…** (**F1**).

.. _settings:

Settings
--------

**Edit → Settings…** holds the options shared by every profile.

*General* tab:

**Language**
    Select the UI language.  Several languages are bundled; the change takes
    effect at the next start.

**Log level**
    Controls diagnostic output written to the console.  Choices: ``DEBUG``,
    ``INFO`` (default), ``WARNING``, ``ERROR``, ``CRITICAL``.  Can be
    overridden at launch with ``--debug``, ``--verbose``, or ``--quiet``.

**Default profile**
    Profile opened at start-up and used by headless mode without
    ``--profile``: **Last profile used** (default) or one of the visible
    profiles (see :ref:`profiles`).

**Toolbar icon size**
    Size of the icons of the toolbar buttons (the **File** and **Images**
    :ref:`toolbars <toolbars>` and the image viewer): **System** (default) uses the toolbar icon size of the desktop
    environment; the other choices go from 16 × 16 to 128 × 128 pixels.  The
    change applies at once.

**Button icon size**
    Size of the icons of the buttons of the main window (action bar, pattern
    and schema tabs): **System** (default) uses the button icon size of the
    style; the other choices are those of **Toolbar icon size**.  The change
    applies at once.

**Restore last opened directory** *(Behaviour group)*
    When enabled, the app reopens the directory that was active in the
    previous session of the profile.  A directory passed on the command line
    always takes priority.  If the directory to open no longer exists, its
    nearest existing parent folder is opened.  Default: disabled (current
    working directory is used).

**Restore toolbar state** *(Behaviour group)*
    When enabled, the values of the toolbar options and of the Pattern tab
    are restored as they were left.  Only the values: the layout of the
    :ref:`toolbars <toolbars>` (their place, the hidden ones) is always
    restored.

**Auto-preview delay** *(Behaviour group)*
    Delay, in milliseconds, before the preview is recomputed when
    **Auto-preview** is checked.

*Extension Normalization* tab: the table and the extension case used by the
*Normalize extension* mode (see :ref:`extension-mode`).

The settings of a profile are in **Profile → Profile configuration…** (see
:ref:`profiles`).

.. _config-files:

Configuration Files
--------------------

Everything the Settings dialog and other panels persist — preferences,
profiles, presets, and per-feature configuration — is stored as plain-text
files (Qt INI and JSON) under a single per-user configuration directory.  No
system directories or registry keys are touched.

Default location
~~~~~~~~~~~~~~~~~

============ =================================================
Platform     Default directory
============ =================================================
Linux        ``$XDG_CONFIG_HOME/pbrenamer`` (usually ``~/.config/pbrenamer``)
macOS        ``~/Library/Preferences/pbrenamer``
Windows      ``%APPDATA%\pbrenamer``
============ =================================================

Override with ``--config-dir DIR`` (see :ref:`cli-reference`) to point at
a different directory — useful for testing or for running several isolated
configurations side by side.

Files
~~~~~

Shared by every profile:

``pbrenamer.conf``
    Qt INI settings: log level, language override, behaviour options,
    preview delay, last profile, image viewer options.

``extension_normalization.json``
    Per-extension normalization table used by extension mode ``normalize``.

``open_with.json``
    Applications recently chosen with **Open with…**.

``window_state.json``
    Main window geometry, position, splitter ratios and toolbar layout.

One folder per profile, ``profiles/NAME/``:

``profile.json``
    Tab shown at start-up, Schema tab settings, display and image options,
    last directory, values of the toolbar options.

``history.json``
    Histories of the schema fields and of the sidecar filter.

``sidecar_config.json``
    :ref:`Sidecar file <sidecar-files>` category configuration (base
    extensions / sidecar suffixes per category), managed from
    **Profile → Sidecar Files…**.

``conversion_tables.json``
    :ref:`Conversion tables <conversion-tables>`, managed from
    **Profile → Conversion Tables…**.

``shortcuts.json``
    User-defined directory shortcuts (**Shortcuts** menu).

``patterns/search.json`` / ``patterns/replace.json``
    Most-recently-used search and replacement patterns.

``patterns/saves.json``
    Named saves, also loadable headlessly with ``--saved NAME``.

None of these files are required to exist — deleting any one of them simply
resets that piece of state to its default the next time PBRenamer starts.
Deleting the ``profiles`` folder recreates the profiles from the 1.x
configuration, as on the first start of version 2.

Up to version 2.7, the shortcuts were shared by every profile, in a
``shortcuts.json`` file at the top of the configuration folder.  At the
first start of a newer version, this file is copied into every profile,
hidden ones included, that has no shortcuts of its own, then deleted.

The 1.x files (``patterns/`` and ``sidecar_config.json`` at the top of the
configuration folder) are copied silently on the first start of version 2.
At the following starts, while they are still there, PBRenamer offers to
delete them, as they are no longer used.  Answering **No** creates the file
``keep_v1_files`` in the configuration folder and the question is not asked
again; delete this file to be asked again.

.. _search-patterns:

Search Patterns
---------------

.. _pattern-mode:

Pattern mode
~~~~~~~~~~~~

Tokens act as typed wildcards.  Segments matched by numbered tokens are
*captured* and available in the replacement as ``{1}``, ``{2}``, etc.

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Token
     - Matches
   * - ``{#}``
     - One or more digits (0–9)
   * - ``{L}``
     - One or more letters (a–z, A–Z)
   * - ``{C}``
     - One or more non-whitespace characters
   * - ``{X}``
     - Any sequence of characters, including empty
   * - ``{@}``
     - Trash — matches and discards a segment (not captured)
   * - ``{1}``, ``{2}``…
     - Capture group — the matched text is bound to ``{1}``, ``{2}``… in the replacement

**Example** — swap two parts separated by an ignored middle segment:

+---------------------+--------------------+---------------------------+
| Search              | Replace            | Result                    |
+=====================+====================+===========================+
| ``{1}_{@}_{2}``     | ``{2}_{1}``        | photo_trash_holiday       |
|                     |                    | → holiday_photo           |
+---------------------+--------------------+---------------------------+

.. _regex-mode:

Regular expression mode
~~~~~~~~~~~~~~~~~~~~~~~

Full Python ``re``-module syntax.  The match is applied to the file stem (or
full name if the extension mode is *Modify extension*).

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Syntax
     - Description
   * - ``.``
     - Any single character
   * - ``.*`` / ``.+``
     - Any sequence (greedy); non-empty variant
   * - ``\\d+``
     - One or more digits
   * - ``\\w+``
     - Word characters (letters, digits, ``_``)
   * - ``(…)``
     - Numbered capture group → ``{1}``, ``{2}``… in replacement
   * - ``(?P<name>…)``
     - Named capture group → ``{re:name}`` in replacement
   * - ``(?i)``
     - Case-insensitive flag
   * - ``^`` / ``$``
     - Start / end of the name

**Example** — reformat an ISO date:

+------------------------------------+------------------+------------------+
| Search                             | Replace          | Result           |
+====================================+==================+==================+
| ``(\\d{4})-(\\d{2})-(\\d{2})``     | ``{3}/{2}/{1}``  | 2024-06-15       |
|                                    |                  | → 15/06/2024     |
+------------------------------------+------------------+------------------+

.. _plain-mode:

Plain text mode
~~~~~~~~~~~~~~~

The search field is matched as a literal string — no wildcards, no special
characters.  Every occurrence of the exact text in the file name is replaced.

**Example:**

+------------+-----------+-------------------+
| Search     | Replace   | Result            |
+============+===========+===================+
| ``IMG_``   | ``photo_``| IMG_0042          |
|            |           | → photo_0042      |
+------------+-----------+-------------------+

.. _replacement-fields:

Replacement Fields
------------------

The replacement string syntax is the same regardless of the search mode.
Fields are written ``{name}`` and accept optional formatting options:

.. list-table::
   :widths: 30 70

   * - ``{name}``
     - plain value
   * - ``{name:fmt}``
     - with format
   * - ``{name:fmt:default}``
     - with format and fallback value
   * - ``{name:<fmt}``
     - left-align (digit fmt = minimum width)
   * - ``{name:>fmt}``
     - right-align
   * - ``{name:0fmt}``
     - zero-pad right (numbers)
   * - ``{name:^fmt}``
     - centre
   * - ``{name:+}``
     - upper case (also ``-`` lower, ``!`` capitalise, ``*`` Title Case,
       ``=`` unchanged)
   * - ``{name:%table%}``
     - value converted by a conversion table
   * - ``{{``
     - literal ``{`` character

The case character comes first, before the alignment, e.g. ``{1:+<10}``.

* **fmt** is a minimum width (digit) for text/numbers, or a ``strftime``
  format string for dates and datetimes.
* **default** is used when the field is absent.  Omitting it makes the field's
  absence an error (the row is shown in red in the preview).

.. _conversion-tables:

Conversion tables
~~~~~~~~~~~~~~~~~

A **conversion table** replaces a value by another one, for instance month
names by their number.  In a replacement field, write the name of the table
between two ``%`` in place of *fmt*: with a table ``months`` that maps
``January`` to ``01``, ``{1:%months%}`` turns ``January`` into ``01``.  A
width may follow the closing ``%``, and the case and alignment characters keep
their place before it: ``{1:+>%months%4}``.

The value is looked up in the table, then:

* when it is found, the matching value replaces it;
* when it is not found and the table requires a match (**Error if not
  found**, checked by default), the field's *default* is used, as for an
  absent field: ``{1:%months%:00}``; without a default, the row is shown in
  red;
* when it is not found and the table does not require a match, the value is
  kept unchanged.

The case and alignment characters, and the width, then apply to the result.
Dates and numbers are looked up as text in their default format (``%Y-%m-%d``
for a date), so a strftime format cannot be combined with a table.

A table ignores case and accents (``FÉVRIER`` and ``fevrier`` both match
``Février``), unless its **Case sensitive** option is checked.

With the table ``months`` (case-insensitive, ``January`` → ``01``…) and the
search pattern ``report_{L}_{#}``:

.. list-table::
   :header-rows: 1
   :widths: 30 30 18 22

   * - File name
     - Replacement
     - Error if not found
     - Result
   * - ``report_January_2024``
     - ``{2}-{1:%months%}_report``
     - checked
     - ``2024-01_report``
   * - ``report_JANUARY_2024``
     - ``{2}-{1:%months%}_report``
     - checked
     - ``2024-01_report``
   * - ``report_Summer_2024``
     - ``{2}-{1:%months%}_report``
     - checked
     - shown in red
   * - ``report_Summer_2024``
     - ``{2}-{1:%months%:00}_report``
     - checked
     - ``2024-00_report``
   * - ``report_Summer_2024``
     - ``{2}-{1:-%months%}_report``
     - unchecked
     - ``2024-summer_report``

The tables belong to the :ref:`profile <profiles>`.  Edit them with
**Profile → Conversion Tables…**: the list on the left holds the tables (add,
rename, delete; a name is made of letters and digits and starts with a
letter), the right part the options and the entries of the selected table.
The **OK** button stays disabled while a table has an empty entry or two
entries that match the same text; toggling **Case sensitive** can create or
remove such duplicates.  The tables are saved on **OK**, in
``conversion_tables.json`` in the folder of the profile.

In :ref:`headless mode <cli-reference>`, the replacement uses the tables of
the profile given by ``--profile`` (or the default one); a field naming an
unknown table stops the run with an error.

The file can also be edited by hand.  When it is invalid (malformed JSON, a
table or an entry given twice, entries that match the same text, a value of
the wrong type, an unknown key), no table is used until it is fixed, and the
problems are listed in a dialog at start-up and when switching to the
profile; in headless mode, a pattern rename stops with the same message.
Opening **Profile → Conversion Tables…** on such a file first asks for
confirmation: the editor shows what could be read, with conflicting entries
highlighted, and saving keeps the previous file as
``conversion_tables.json.bak``.

Available fields
~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 22 18 60

   * - Field
     - Available in
     - Description
   * - ``{0}``
     - all modes
     - Full matched text (or the search literal in plain-text mode)
   * - ``{1}``, ``{2}``…
     - pattern, regex
     - Numbered capture groups (1-based)
   * - ``{re:name}``
     - regex only
     - Named group ``(?P<name>…)`` from the search regex
   * - ``{num}``
     - all modes
     - Auto-incrementing counter.  *fmt* is a minimum width; *default* sets
       the starting value (e.g. ``{num:02:10}`` starts at 10, zero-padded to
       2 digits)
   * - ``{newnum}``
     - all modes
     - Counter that continues after the highest number already used on disk
       by names of the same form in the target folder (``backup_007`` →
       next is ``backup_008``), so that numbering never conflicts.  With
       ``--fill-gaps`` it takes the smallest free numbers first; with
       ``--renumber`` it ignores the disk and starts from its start value
   * - ``{dest}``
     - all modes
     - Destination root (``--dest`` in headless mode).  Only valid at the
       very start of the template, which may then contain ``/`` to place the
       file in sub-folders, created as needed: ``{dest}/{im:Make::}/{0}``
   * - ``{if:category:text}``
     - all modes
     - *text* when the file belongs to *category* (``image``, ``video``,
       ``audio`` or ``other``), nothing otherwise: ``{0}{if:video:_vid}``
   * - ``{date}``
     - all modes
     - Today's date — default ``strftime`` format ``%Y-%m-%d``
   * - ``{datetime}``
     - all modes
     - Current date and time — default format ``%Y-%m-%d_%H%M%S``
   * - ``{mdatetime}``
     - all modes
     - File modification date/time — default format ``%Y-%m-%d_%H%M%S``
   * - ``{cdatetime}``
     - all modes
     - File creation date/time — default format ``%Y-%m-%d_%H%M%S``
       (inode change time on Linux)
   * - ``{dir}``
     - all modes
     - Name of the immediate parent folder
   * - ``{event}``
     - all modes
     - Text of the **Event** field (``--event`` in headless mode); absent
       when empty (see :ref:`event-field`)
   * - ``{im:Field}``
     - all modes
     - EXIF or IPTC metadata field (images — see :ref:`image-fields`)
   * - ``{au:Field}``
     - all modes
     - Audio metadata field (mp3, ogg, flac… — see :ref:`audio-fields`)
   * - ``{vi:Field}``
     - all modes
     - Video metadata field (mp4, mkv, avi… — see :ref:`video-fields`)

.. _image-fields:

Image metadata fields ``{im:…}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Read with **pyexiv2**, or **Pillow** when pyexiv2 is not available (see
:ref:`optional-dependencies`).  Field names are case-insensitive.  A *default* is
strongly recommended — metadata may be absent from non-image files or images
without EXIF/IPTC data.

.. list-table::
   :header-rows: 1
   :widths: 28 16 56

   * - Field
     - Type
     - Description
   * - ``DateTimeOriginal``
     - datetime
     - Date/time the photo was taken
   * - ``DateTimeDigitized``
     - datetime
     - Date/time the image was digitised
   * - ``DateTime``
     - datetime
     - Date/time the file was last changed (EXIF)
   * - ``width``
     - integer
     - Image width in pixels, as displayed (see below)
   * - ``height``
     - integer
     - Image height in pixels, as displayed (see below)
   * - ``Make``
     - text
     - Camera manufacturer
   * - ``Model``
     - text
     - Camera model
   * - ``LensModel``
     - text
     - Lens model
   * - ``ISOSpeedRatings``
     - integer
     - ISO speed
   * - ``FNumber``
     - text
     - Aperture (e.g. ``2.8``)
   * - ``ExposureTime``
     - text
     - Shutter speed (e.g. ``1/125``)
   * - ``FocalLength``
     - text
     - Focal length in mm
   * - ``ImageDescription``
     - text
     - Image description / title
   * - ``Artist``
     - text
     - Photographer / creator (EXIF)
   * - ``Copyright``
     - text
     - Copyright notice
   * - ``ObjectName``
     - text
     - IPTC title / object name
   * - ``Caption``
     - text
     - IPTC caption / description
   * - ``By-line``
     - text
     - IPTC photographer / creator
   * - ``City``
     - text
     - IPTC city
   * - ``Country``
     - text
     - IPTC country
   * - ``DateCreated``
     - date
     - IPTC creation date
   * - ``Keywords``
     - text
     - IPTC keywords (semicolon-separated)
   * - ``Credit``
     - text
     - IPTC credit line
   * - ``Source``
     - text
     - IPTC source

``width`` and ``height`` are not metadata: they are read from the image header,
for any image, with or without EXIF.  They give the size of the image as
displayed: when the EXIF orientation is a quarter turn (portrait photo stored in
landscape), width and height are swapped.  The EXIF tags ``ImageWidth``,
``ImageLength``, ``ExifImageWidth`` and ``ExifImageHeight``, written by the
camera, are often missing or wrong.

.. _audio-fields:

Audio metadata fields ``{au:…}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Requires **mutagen**.  Supported formats: mp3, ogg, flac, opus, aac/m4a and
others handled by mutagen.  Field names are case-insensitive.

.. list-table::
   :header-rows: 1
   :widths: 22 16 62

   * - Field
     - Type
     - Description
   * - ``title``
     - text
     - Track title
   * - ``artist``
     - text
     - Track artist
   * - ``albumartist``
     - text
     - Album artist
   * - ``album``
     - text
     - Album name
   * - ``tracknumber``
     - integer
     - Track number (strips ``/total`` if present)
   * - ``discnumber``
     - integer
     - Disc number (strips ``/total`` if present)
   * - ``date``
     - date/text
     - Release date — ``datetime.date`` when the full date is available
       (supports ``strftime`` format); plain text otherwise
   * - ``year``
     - integer
     - Release year (extracted from the ``date`` tag)
   * - ``genre``
     - text
     - Genre
   * - ``comment``
     - text
     - Comment
   * - ``composer``
     - text
     - Composer
   * - ``bpm``
     - integer
     - Beats per minute
   * - ``duration``
     - integer
     - Duration in seconds
   * - ``bitrate``
     - integer
     - Bitrate in kbps

.. _video-fields:

Video metadata fields ``{vi:…}``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Requires **pymediainfo** (and the MediaInfo system library).  Supported
formats: mp4, mkv, avi, mov, webm and others handled by MediaInfo.  Field
names are case-insensitive.

.. list-table::
   :header-rows: 1
   :widths: 22 16 62

   * - Field
     - Type
     - Description
   * - ``width``
     - integer
     - Video width in pixels
   * - ``height``
     - integer
     - Video height in pixels
   * - ``duration``
     - integer
     - Duration in seconds
   * - ``framerate``
     - text
     - Frame rate (e.g. ``29.970``)
   * - ``videocodec``
     - text
     - Video codec name (e.g. ``AVC``, ``HEVC``)
   * - ``audiocodec``
     - text
     - Audio codec name (e.g. ``AAC``, ``AC-3``)
   * - ``audiochannels``
     - integer
     - Number of audio channels
   * - ``bitrate``
     - integer
     - Overall bitrate in kbps
   * - ``title``
     - text
     - Title tag
   * - ``encodeddate``
     - datetime
     - Encoded date/time
   * - ``performer``
     - text
     - Performer / artist
   * - ``copyright``
     - text
     - Copyright notice
   * - ``comment``
     - text
     - Comment
   * - ``description``
     - text
     - Description
   * - ``genre``
     - text
     - Genre

Replacement examples
~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 45 55

   * - Pattern
     - Description
   * - ``{1}_{num:04}``
     - Capture group 1 followed by a 4-digit zero-padded counter (starts at 1)
   * - ``{1}_{num:04:10}``
     - Same, but counter starts at 10
   * - ``backup_{newnum:03}``
     - Conflict-free 3-digit counter: continues after the highest
       ``backup_NNN`` already on disk
   * - ``{date}-{0}``
     - Today's date prepended to the matched text
   * - ``{im:DateTimeOriginal:%Y%m%d_%H%M%S:unknown}``
     - Shooting date/time compact; ``unknown`` if EXIF absent
   * - ``{im:Make::} {im:Model::}``
     - Camera make and model (empty string if absent)
   * - ``{au:artist::unknown}_{au:title::untitled}``
     - Audio artist and title; fallbacks if absent
   * - ``{au:date:%Y%m%d:00000000}_{au:tracknumber:02:00}_{au:title::untitled}``
     - Audio release date, zero-padded track number, title
   * - ``{vi:width::0}x{vi:height::0}_{vi:videocodec::unknown}``
     - Video resolution and codec (e.g. ``1920x1080_AVC``)
   * - ``{re:year}_{re:title}``
     - Named regex groups (regex mode only)
   * - ``{dir}_{mdatetime:%Y%m%d}_{num:03}``
     - Parent folder, file modification date, 3-digit counter

.. _cli-reference:

Headless CLI Reference
----------------------

Headless mode is activated when ``--search``, ``--saved`` or ``--schema`` is
provided.  No window is opened; renames are performed and the process exits.
Settings that are not given on the command line come from the profile chosen
with ``--profile``, or from the default profile set in the GUI settings (by
default, the last profile used in the GUI).  If that profile does not exist,
the command exits with an error.

Renaming is atomic: if any target is in conflict, nothing is renamed and the
command exits with an error listing the conflicts.

.. code-block:: text

    pbrenamer [--search TEXT | --saved NAME | --schema LIST]
              [--dest DIR]
              [--fill-gaps | --no-fill-gaps]
              [--renumber]
              [--video-marker TEXT] [--video-marker-pos N]
              [--replace TEXT] [--event TEXT]
              [--mode {pattern,regex,plain}]
              [--list {files,dirs,all}]
              [--recurse | --no-recurse]
              [--ext-mode {keep,lower,upper,normalize,modify}]
              [--sidecar-mode | --no-sidecar-mode]
              [--filter GLOB]
              [--select GLOB [--select GLOB ...]]
              [--sep {none,space-underscore,underscore-space,
                      space-dot,dot-space,space-dash,dash-space}]
              [--case {none,upper,lower,capitalize,title}]
              [--accent | --no-accent]
              [--dup | --no-dup]
              [--confirm | --no-confirm]
              [--dry-run | --no-dry-run]
              [-d | -v | -q]
              [-p NAME | --profile NAME]
              [--config-dir DIR]
              [PATH]

Rename source (mutually exclusive)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``--search TEXT``
    Search pattern/expression — activates headless mode.

``--saved NAME``
    Load a named save — activates headless mode.  Other options override
    values from the save.

``--schema LIST``
    Rename :ref:`schema <schema-mode>`: comma-separated fields, e.g.
    ``'Trip,,Paris,###'`` — activates headless mode.  Non-empty fields form
    both the folder tree under ``--dest`` and the name (joined with ``_``);
    a field of ``#`` only is the counter, padded to the number of ``#``;
    empty fields are skipped.  ``--ext-mode`` and ``--sidecar-mode`` default
    to the profile's Schema tab values.

Schema options
~~~~~~~~~~~~~~

``--dest DIR``
    Destination root.  With ``--schema``, defaults to the profile's
    destination and is required if it has none (except with
    ``--renumber``).  Also the value of the ``{dest}`` field in
    ``--replace``.

``--fill-gaps`` / ``--no-fill-gaps``
    ``{newnum}`` takes the smallest free number instead of continuing after
    the highest one (default: the profile's setting with ``--schema``,
    ``--no-fill-gaps`` otherwise).

``--renumber``
    ``{newnum}`` runs from its start value, ignoring the numbers already
    used on disk; with ``--schema``, renumber the files in place.

``--video-marker TEXT``
    With ``--schema``: text added to the name of video files (default: the
    profile's marker).

``--video-marker-pos N``
    With ``--schema``: position of the video marker between the fields
    (0 = before the first field; default: the profile's position).

Rename options
~~~~~~~~~~~~~~

``--replace TEXT``
    Replacement string (default: empty string).

``--event TEXT``
    Text of the ``{event}`` field of the replacement (see
    :ref:`event-field`); it cannot contain ``/`` or ``\``.  Not available
    with ``--schema``.

``--mode {pattern,regex,plain}``
    Search mode: ``pattern`` (default), ``regex``, or ``plain``.

``--list {files,dirs,all}``
    Entry types to process: ``files`` (default), ``dirs``, or ``all``.

``--recurse`` / ``--no-recurse``
    Recurse into sub-directories (default: ``--no-recurse``).

``--ext-mode {keep,lower,upper,normalize,modify}``
    How to handle the extension during rename (default: ``keep``; with
    ``--schema``, the profile's Schema tab value).  ``lower``
    / ``upper`` case-fold the extension; ``normalize`` maps it through the
    extension normalization table, then applies the extension case (both
    managed from the GUI, **Edit → Settings… → Extension Normalization**
    tab); ``modify`` includes the extension in
    the search/replace pattern, same as *Modify extension* in the GUI; it
    cannot be used with ``--schema``.

``--sidecar-mode`` / ``--no-sidecar-mode``
    Group :ref:`sidecar files <sidecar-files>` with their base file when
    renaming (default: ``--no-sidecar-mode``; with ``--schema``, the
    profile's Schema tab value).  Category configuration (base extensions, sidecar suffixes) is
    shared with the GUI's **Profile → Sidecar Files…** dialog.

``--filter GLOB``
    Glob pattern to restrict the file listing (e.g. ``'*.jpg'``).

``--select GLOB``
    Restrict the rename to entries matching ``GLOB`` (basename match), as if
    selecting them by clicking in the GUI file list. May be given multiple
    times to accumulate (equivalent of Ctrl+click). With ``--sidecar-mode``,
    selecting a base file also selects its sidecars, and selecting a sidecar
    also selects its base file and every sibling sidecar — the same
    grouping the GUI applies when you click a row, including the same
    ambiguity handling (a sidecar matching more than one base file is still
    flagged and skipped, whether or not it was selected). Omit to act on
    every listed entry (default).  When *PATH* is a file, only that file is
    selected, and with ``--select`` only if a ``GLOB`` matches it: the
    globs restrict the file as they restrict the entries of a folder.  A
    file that is not listed (``--list``, ``--filter``) selects nothing, and
    nothing is renamed.

``--sep``
    Separator conversion applied after rename.  Default: ``none``.

``--case {none,upper,lower,capitalize,title}``
    Capitalisation applied after rename.  Default: ``none``.

``--accent`` / ``--no-accent``
    Strip diacritics from result names (default: ``--no-accent``).

``--dup`` / ``--no-dup``
    Collapse consecutive duplicate separators (default: ``--no-dup``).

``--confirm`` / ``--no-confirm``
    Preview changes and ask for confirmation before renaming
    (default: ``--no-confirm``).

``--dry-run`` / ``--no-dry-run``
    Print the equivalent ``mv`` commands to stdout instead of renaming
    anything (default: ``--no-dry-run``).  The output is a valid POSIX shell
    script — quoted with ``shlex.quote``, conflicts reported as ``#``
    comments — that can be piped to ``sh`` to actually perform the rename.
    Takes precedence over ``--confirm``: no interactive prompt is shown.

Logging
~~~~~~~

``-d`` / ``--debug``
    Enable debug output (overrides the saved preference).

``-v`` / ``--verbose``
    Enable verbose output — INFO level (overrides the saved preference).

``-q`` / ``--quiet``
    Suppress informational messages — WARNING level.

Advanced
~~~~~~~~

``-p NAME`` / ``--profile NAME``
    Use the :ref:`profile <profiles>` *NAME* (settings, presets, sidecar
    configuration, schema defaults) instead of the default profile set in
    the settings (by default, the last profile used in the GUI).  In GUI
    mode, open the window on that profile.

``--config-dir DIR``
    Override the configuration directory — see :ref:`config-files` for the
    platform defaults.  Intended for testing.

``--install-desktop-entry`` / ``--uninstall-desktop-entry``
    Install (or remove) the desktop integration for the current user, then
    exit.  Opening a file from it selects the file in its folder.

    Linux: a desktop menu entry and icon, useful after a ``pip`` install,
    which has no post-install hook to do it.  The entry also adds PBRenamer
    to the file manager's *Open With* menu for folders and files.  With
    Nemo, Dolphin, Caja or PCManFM, an *Open with PBRenamer* action is also
    added to the context menu.

    Windows: an *Open with PBRenamer* entry in the Explorer context menu of
    files, folders and folder backgrounds (under *Show more options* on
    Windows 11), and a Start menu shortcut, without administrator rights.
    The label is written in the language PBRenamer uses at that time.  Run
    the command again after moving or renaming the executable.

    macOS: nothing to install, the application integrates with the Finder
    by itself.

.. _shell-completion:

Shell completion
~~~~~~~~~~~~~~~~

Pressing Tab completes the options, their values (for instance
``--case``) and the paths (*PATH*, ``--dest``).  The completion is
registered for ``pbrenamer`` and for the name of the executable that
generates it.  ``--print-completion`` and ``--install-bash-completion``
need the optional ``shtab`` package (see :ref:`optional-dependencies`).

``--print-completion SHELL``
    Print the completion script for *SHELL* (``bash``, ``zsh`` or
    ``tcsh``) and exit.  For instance, in ``~/.bashrc``::

        eval "$(pbrenamer --print-completion bash)"

``--install-bash-completion`` / ``--uninstall-bash-completion``
    Install (or remove) the bash completion for the current user, then
    exit: one file per command name in
    ``~/.local/share/bash-completion/completions/``, which bash-completion
    (version 2 or later) loads by itself, with nothing to add to
    ``~/.bashrc``.  It is active in the shells started afterwards.  The
    files of a previous version are replaced.  Not available on Windows.

Self-update
~~~~~~~~~~~

``--auto-update``
    Download the latest release matching the running platform and
    architecture from `GitHub Releases
    <https://github.com/ppoilbarbe/PBRenamer/releases>`_ and replace the
    running executable with it, then exit.  This option is only offered
    when running a pre-built (PyInstaller) executable; a source checkout
    or a ``pip``/PyPI install has no single running binary to replace, so
    the option is absent from ``--help`` and rejected as an unknown
    argument there.  Restart PBRenamer to use the new build; the update
    does not relaunch it automatically.

Status
~~~~~~

``--status``
    Print the configuration status to stdout and exit, without opening a
    window: the version, the configuration directory, the application
    settings, including the selected profile (the one chosen with
    ``--profile``, else the default profile, see :ref:`profiles`), and,
    under ``profiles``, the settings of every visible profile keyed by its
    name, including its sidecar configuration, the names of its saves and
    its shortcuts;
    hidden profiles are left out.  The output is a YAML document, always in English whatever the interface
    language, so that it can be read by a script.  If the default profile
    does not exist, the command exits with an error, as in headless mode.
    The profile chosen with ``--profile`` does not become the last profile
    used.

Help export
~~~~~~~~~~~

``--help-search``
    Print the search-field help HTML to stdout and exit.

``--help-replace``
    Print the replacement-field help HTML to stdout and exit.

.. _cli-examples:

CLI Examples
~~~~~~~~~~~~

Remove an ``IMG_`` prefix from all JPEG files in the current directory::

    pbrenamer --search "IMG_{X}" --replace "{1}" --filter "*.jpg"

Add the parent folder name and a zero-padded counter to every file,
recursively::

    pbrenamer --search "{X}" --replace "{dir}_{num:04}_{0}" --recurse ~/Pictures

Rename audio files using their tags, with fallbacks::

    pbrenamer --search "{X}" \
              --replace "{au:tracknumber:02:00}_{au:title::untitled}" \
              ~/Music/Album

Load a saved preset and override its separator setting::

    pbrenamer --saved my-photo-preset --sep space-underscore ~/Downloads

Preview changes before applying::

    pbrenamer --search "({L})_({#})" --replace "{2}_{1}" --confirm .

Print the equivalent ``mv`` commands without renaming anything::

    pbrenamer --search "({L})_({#})" --replace "{2}_{1}" --dry-run .

Only rename two specific files (and their sidecars) out of the directory::

    pbrenamer --search "img" --replace "photo" --sidecar-mode \
              --select "img1.jpg" --select "img2.jpg" ~/Photos

Sort the pictures of a folder into ``~/Photos/Paris/2024/Street/``, with a
3-digit counter, using the settings of the ``photos`` profile::

    pbrenamer --profile photos --schema "Paris,2024,,Street,,###" \
              --dest ~/Photos ~/Downloads/card

Renumber the files of a folder from 1, in place::

    pbrenamer --schema "Paris,2024,Street,###" --renumber \
              ~/Photos/Paris/2024/Street

Move files into one folder per camera model, with a counter, sidecars
following their picture::

    pbrenamer --search "{X}" --replace "{dest}/{im:Model::unknown}/{newnum:04}" \
              --sidecar-mode --dest ~/Sorted ~/Downloads/card
