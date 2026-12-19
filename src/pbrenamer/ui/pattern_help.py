"""Non-modal help dialogs for the search and replace pattern fields."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTextBrowser, QVBoxLayout

from pbrenamer.ui.geometry_mixin import GeometryMixin

# ── HTML builders ─────────────────────────────────────────────────────────────
#
# Each function is called at dialog-creation time (after i18n.setup()), so
# _() is guaranteed to be installed and the locale is already active.

_HEAD = '<html><body style="font-family: sans-serif; font-size: 10pt; margin: 8px;">\n'
_FOOT = "</body></html>\n"
_BG1 = "background:#f0f4ff;"
_BG2 = "background:#e8eeff;"
_TABLE = (
    '<table border="0" cellspacing="0" cellpadding="4"'
    ' style="border-collapse: collapse;">\n'
)
_TABLE_W = (
    '<table border="0" cellspacing="0" cellpadding="4"'
    ' style="border-collapse: collapse; width:100%;">\n'
)


def _h2(text: str) -> str:
    return f'<h2 style="color: #1565C0;">{text}</h2>\n'


def _h3(text: str) -> str:
    return f"<h3>{text}</h3>\n"


def _p(text: str) -> str:
    return f"<p>{text}</p>\n"


def _row2(code: str, desc: str, bg: str = "") -> str:
    sty = f' style="{bg}"' if bg else ""
    return (
        f"  <tr{sty}>\n"
        f"    <td><code><b>{code}</b></code></td>\n"
        f"    <td>{desc}</td>\n"
        f"  </tr>\n"
    )


def _row2_plain(col1: str, desc: str, bg: str = "") -> str:
    """Two-column row, first column not in <code><b>."""
    sty = f' style="{bg}"' if bg else ""
    return (
        f"  <tr{sty}>\n    <td><code>{col1}</code></td>\n    <td>{desc}</td>\n  </tr>\n"
    )


def _row3(col1: str, col2: str, desc: str, bg: str = "") -> str:
    sty = f' style="{bg}"' if bg else ""
    return (
        f"  <tr{sty}>\n"
        f"    <td><code>{col1}</code></td>"
        f"<td>{col2}</td>"
        f"<td>{desc}</td>\n"
        f"  </tr>\n"
    )


def search_html() -> str:
    """Build and return the translated search-mode help HTML."""
    # ── Pattern mode ──────────────────────────────────────────────────────────
    pat_intro = _(
        "Tokens act as typed wildcards. Segments enclosed in <b>{1}</b>, <b>{2}</b>… "
        "are <em>captured</em> and available for reuse in the replacement field."
    )
    pat_table = (
        _TABLE
        + _row2("{#}", _("One or more digits (0–9)"), _BG1)
        + _row2("{L}", _("One or more letters (a–z, A–Z and Unicode letters)"))
        + _row2("{C}", _("One or more non-whitespace characters"), _BG1)
        + _row2("{X}", _("Any sequence of characters, including empty"))
        + _row2("{@}", _("Trash — matches and discards a segment (not captured)"), _BG1)
        + _row2(
            "{1}</b>, <b>{2}</b>…",
            _(
                "Capture group — the matched text is bound to"
                " {1}, {2}… in the replacement"
            ),
        )
        + "</table>\n"
    )
    pat_example = _p(
        "<b>"
        + _("Example")
        + "</b><br>\n"
        + _("Search:")
        + " <code>{1}_{@}_{2}</code>&nbsp;&nbsp;\n"
        + _("Replace:")
        + " <code>{2}_{1}</code><br>\n"
        + "<i>photo_trash_holiday</i> → <i>holiday_photo</i>"
    )

    # ── Regex mode ────────────────────────────────────────────────────────────
    re_intro = _(
        "Full Python <code>re</code>-module syntax. The match is applied to the file "
        "stem (or full name if the extension mode is <em>Modify extension</em>)."
    )
    re_table = (
        _TABLE
        + _row2_plain(".", _("Any single character"), _BG1)
        + _row2_plain(
            ".*&nbsp;/&nbsp;.+", _("Any sequence (greedy), non-empty variant")
        )
        + _row2_plain("\\d+", _("One or more digits"), _BG1)
        + _row2_plain("\\w+", _("Word characters (letters, digits, _)"))
        + _row2_plain(
            "(…)",
            _(
                "Numbered capture group → <code>\\1</code>, <code>\\2</code>…"
                " in replacement"
            ),
            _BG1,
        )
        + _row2_plain(
            "(?P&lt;name&gt;…)",
            _("Named capture group → <code>\\g&lt;name&gt;</code> in replacement"),
        )
        + _row2_plain("(?i)", _("Case-insensitive flag"), _BG1)
        + _row2_plain("^&nbsp;/&nbsp;$", _("Start / end of the name"))
        + "</table>\n"
    )
    re_example = _p(
        "<b>"
        + _("Example")
        + "</b><br>\n"
        + _("Search:")
        + " <code>(\\d{4})-(\\d{2})-(\\d{2})</code>&nbsp;&nbsp;\n"
        + _("Replace:")
        + " <code>\\3/\\2/\\1</code><br>\n"
        + "<i>2024-06-15</i> → <i>15/06/2024</i>"
    )

    # ── Plain text mode ───────────────────────────────────────────────────────
    plain_intro = _(
        "The search field is matched as a literal string — no wildcards, no special "
        "characters. Every occurrence of the exact text in the file name is replaced."
    )
    plain_example = _p(
        "<b>"
        + _("Example")
        + "</b><br>\n"
        + _("Search:")
        + " <code>IMG_</code>&nbsp;&nbsp;"
        + _("Replace:")
        + " <code>photo_</code><br>\n"
        + "<i>IMG_0042</i> → <i>photo_0042</i>"
    )

    return (
        _HEAD
        + _h2(_("Search patterns"))
        + _h3(_("Pattern mode"))
        + _p(pat_intro)
        + pat_table
        + pat_example
        + "<hr/>\n"
        + _h3(_("Regular expression mode"))
        + _p(re_intro)
        + re_table
        + re_example
        + "<hr/>\n"
        + _h3(_("Plain text mode"))
        + _p(plain_intro)
        + plain_example
        + _FOOT
    )


def replace_html() -> str:
    """Build and return the translated replacement-field help HTML."""
    # ── Intro ─────────────────────────────────────────────────────────────────
    intro = _(
        "The replacement string is the same regardless of the search mode. "
        "Fields are written <code>{name}</code> and may include formatting options:"
    )
    fmt_pre = (
        '<pre style="background:#f5f5f5; padding:6px; border-radius:4px;">\n'
        "{name}                    " + _("plain value") + "\n"
        "{name:fmt}                "
        + _("with format  (digit = min width · strftime for dates)")
        + "\n"
        "{name:-fmt}               "
        + _("case:   - lower   + upper   ! Caps   * Title   = unchanged")
        + "\n"
        "{name:&lt;fmt}               "
        + _("align:  &lt; left   &gt; right   0 zero-pad   ^ centre")
        + "\n"
        "{name:*^fmt:default}      "
        + _("all options; default used when field is absent")
        + "\n"
        "{name:%table%}            "
        + _("value replaced through a conversion table")
        + "\n"
        "{{                        " + _("literal '{' character") + "\n"
        "</pre>\n"
    )
    fmt_note = _(
        "<b>fmt</b>: minimum width (digit) for text/numbers, "
        "or a <code>strftime</code> format for dates/datetimes.<br>"
        "<b>default</b>: literal fallback used when the field is absent; "
        "omitting it flags the file in red in the preview."
    )
    table_note = _(
        "<b>%table%</b>: the value is looked up in the conversion table "
        "<i>table</i> of the profile (<b>Profile → Conversion Tables…</b>) and "
        "replaced by the matching value; a width may follow, as in "
        "<code>{1:&gt;%months%4}</code>. Dates and numbers are looked up in "
        "their default format. When the value is not in the table, it is "
        "kept unchanged, or, if the table requires a match, the default is "
        "used; without a default, the file is flagged in red."
    )
    multi_meta_note = _(
        "<b>Mixed file types</b> — when the replacement contains fields from "
        "more than one file-type namespace "
        "(<code>{im:…}</code>, <code>{vi:…}</code>, <code>{au:…}</code>), "
        "a field whose namespace does not apply to the current file silently "
        "contributes an empty string, even without a default — but if the "
        "file matches <em>none</em> of the namespaces used in the template, "
        "the file is flagged in red. "
        "With a <em>single</em> namespace only, the file is flagged in red "
        "if the field is absent and no default is set."
    )

    # ── Available fields table ────────────────────────────────────────────────
    all_m = _("all modes")
    pat_re = _("pattern, regex")
    re_only = _("regex only")
    th_field = _("Field")
    th_avail = _("Available in")
    th_desc = _("Description")

    fields_hdr = (
        f'  <tr style="{_BG2}"><th align="left">{th_field}</th>'
        f'<th align="left">{th_avail}</th>'
        f'<th align="left">{th_desc}</th></tr>\n'
    )
    fields_rows = (
        _row3(
            "{0}",
            all_m,
            _("Full matched text (or search literal in plain-text mode)"),
            _BG1,
        )
        + _row3(
            "{1}</code>, <code><b>{2}</b>…",
            pat_re,
            _("Numbered capture groups (1-based)"),
        )
        + _row3(
            "{re:name}",
            re_only,
            _("Named group <code>(?P&lt;name&gt;…)</code> from the search regex"),
            _BG1,
        )
        + _row3(
            "{num}",
            all_m,
            _(
                "Auto-incrementing counter — default fmt is a minimum width; "
                "<em>default</em> sets the start value "
                "(e.g. <code>{num:02:10}</code> starts at 10, zero-padded to 2 digits)"
            ),
        )
        + _row3(
            "{newnum}",
            all_m,
            _(
                "Like <code>{num}</code> but skips values whose target name already "
                "exists on disk or has been assigned to another file in the same batch "
                "— guarantees no conflicts"
            ),
            _BG1,
        )
        + _row3(
            "{date}",
            all_m,
            _("Today's date — default fmt <code>%Y-%m-%d</code>"),
            _BG1,
        )
        + _row3(
            "{datetime}",
            all_m,
            _("Current date and time — default fmt <code>%Y-%m-%d_%H%M%S</code>"),
        )
        + _row3(
            "{mdatetime}",
            all_m,
            _("File modification date/time — default fmt <code>%Y-%m-%d_%H%M%S</code>"),
            _BG1,
        )
        + _row3(
            "{cdatetime}",
            all_m,
            _(
                "File creation date/time — default fmt <code>%Y-%m-%d_%H%M%S</code>"
                " (inode change time on Linux)"
            ),
        )
        + _row3("{dir}", all_m, _("Name of the immediate parent folder"), _BG1)
        + _row3(
            "{event}",
            all_m,
            _(
                "Text of the <b>Event</b> field, under the replacement"
                " (<code>--event</code> on the command line); absent when empty"
            ),
        )
        + _row3(
            "{im:Field}",
            all_m,
            _("EXIF or IPTC metadata field (images only — see list below)"),
            _BG1,
        )
        + _row3(
            "{au:Field}",
            all_m,
            _("Audio metadata field (mp3, ogg, flac… — see list below)"),
        )
        + _row3(
            "{vi:Field}",
            all_m,
            _("Video metadata field (mp4, mkv, avi… — see list below)"),
            _BG1,
        )
    )

    # ── EXIF/IPTC metadata table ───────────────────────────────────────────────
    meta_intro = _(
        "Field names are case-insensitive. "
        "When <code>{im:…}</code> is combined with <code>{vi:…}</code> or "
        "<code>{au:…}</code> in the same template, non-matching fields are "
        "silently empty — no default needed. "
        "With only <code>{im:…}</code> fields, a default is recommended to "
        "avoid flagging non-image files in red."
    )
    th_type = _("Type")
    meta_hdr = (
        f'  <tr style="{_BG2}"><th align="left">{th_field}</th>'
        f'<th align="left">{th_type}</th>'
        f'<th align="left">{th_desc}</th></tr>\n'
    )
    meta_rows = (
        _row3("DateTimeOriginal", "datetime", _("Date/time the photo was taken"), _BG1)
        + _row3("DateTimeDigitized", "datetime", _("Date/time the image was digitised"))
        + _row3(
            "DateTime",
            "datetime",
            _("Date/time the file was last changed (EXIF)"),
            _BG1,
        )
        + _row3("width", "integer", _("Image width in pixels, as displayed"))
        + _row3("height", "integer", _("Image height in pixels, as displayed"), _BG1)
        + _row3("Make", "text", _("Camera manufacturer"))
        + _row3("Model", "text", _("Camera model"), _BG1)
        + _row3("LensModel", "text", _("Lens model"))
        + _row3("ISOSpeedRatings", "integer", _("ISO speed"), _BG1)
        + _row3("FNumber", "text", _("Aperture (e.g. 2.8)"))
        + _row3("ExposureTime", "text", _("Shutter speed (e.g. 1/125)"), _BG1)
        + _row3("FocalLength", "text", _("Focal length in mm"))
        + _row3("ImageDescription", "text", _("Image description / title"), _BG1)
        + _row3("Artist", "text", _("Photographer / creator (EXIF)"))
        + _row3("Copyright", "text", _("Copyright notice"), _BG1)
        + _row3("ObjectName", "text", _("IPTC title / object name"))
        + _row3("By-line", "text", _("IPTC photographer / creator"), _BG1)
        + _row3("City", "text", _("IPTC city"))
        + _row3("Country", "text", _("IPTC country"), _BG1)
        + _row3("DateCreated", "date", _("IPTC creation date"))
        + _row3("Keywords", "text", _("IPTC keywords (semicolon-separated)"), _BG1)
    )

    # ── Audio metadata table ───────────────────────────────────────────────────
    audio_intro = _(
        "Field names are case-insensitive. "
        "Supported formats: mp3, ogg, flac, opus, aac/m4a and others"
        " supported by mutagen. "
        "When combined with <code>{im:…}</code> or <code>{vi:…}</code>, "
        "non-matching fields are silently empty. "
        "With only <code>{au:…}</code> fields, a default is recommended."
    )
    audio_rows = (
        _row3("title", "text", _("Track title"), _BG1)
        + _row3("artist", "text", _("Track artist"))
        + _row3("albumartist", "text", _("Album artist"), _BG1)
        + _row3("album", "text", _("Album name"))
        + _row3(
            "tracknumber", "integer", _("Track number (strips /total if present)"), _BG1
        )
        + _row3("discnumber", "integer", _("Disc number (strips /total if present)"))
        + _row3(
            "date",
            "date/text",
            _(
                "Release date — datetime.date when full date available"
                " (strftime formatting); plain text otherwise"
            ),
            _BG1,
        )
        + _row3("year", "integer", _("Release year (extracted from date tag)"))
        + _row3("genre", "text", _("Genre"), _BG1)
        + _row3("comment", "text", _("Comment"))
        + _row3("composer", "text", _("Composer"), _BG1)
        + _row3("bpm", "integer", _("Beats per minute"))
        + _row3("duration", "integer", _("Duration in seconds"), _BG1)
        + _row3("bitrate", "integer", _("Bitrate in kbps"))
    )

    # ── Video metadata table ───────────────────────────────────────────────────
    video_intro = _(
        "Field names are case-insensitive. "
        "Supported formats: mp4, mkv, avi, mov, webm and others"
        " supported by MediaInfo (pymediainfo). "
        "When combined with <code>{im:…}</code> or <code>{au:…}</code>, "
        "non-matching fields are silently empty. "
        "With only <code>{vi:…}</code> fields, a default is recommended."
    )
    video_rows = (
        _row3("width", "integer", _("Video width in pixels"), _BG1)
        + _row3("height", "integer", _("Video height in pixels"))
        + _row3("duration", "integer", _("Duration in seconds"), _BG1)
        + _row3("framerate", "text", _("Frame rate (e.g. 29.970)"))
        + _row3("videocodec", "text", _("Video codec name (e.g. AVC, HEVC)"), _BG1)
        + _row3("audiocodec", "text", _("Audio codec name (e.g. AAC, AC-3)"))
        + _row3("audiochannels", "integer", _("Number of audio channels"), _BG1)
        + _row3("bitrate", "integer", _("Overall bitrate in kbps"))
        + _row3("title", "text", _("Title tag"), _BG1)
        + _row3("encodeddate", "datetime", _("Encoded date/time"))
        + _row3("performer", "text", _("Performer / artist"), _BG1)
        + _row3("copyright", "text", _("Copyright notice"))
        + _row3("comment", "text", _("Comment"), _BG1)
        + _row3("description", "text", _("Description"))
        + _row3("genre", "text", _("Genre"), _BG1)
    )

    # ── Examples table ────────────────────────────────────────────────────────
    ex_rows = (
        _row2(
            "{1}_{num:04}",
            _(
                "Capture group 1 followed by a 4-digit zero-padded"
                " counter (starts at 1)"
            ),
            _BG1,
        )
        + _row2("{1}_{num:04:10}", _("Same, but counter starts at 10"))
        + _row2(
            "backup_{newnum:03}",
            _(
                "Conflict-free 3-digit counter: skips values where"
                " <code>backup_NNN</code> already exists"
            ),
            _BG1,
        )
        + _row2("{date}-{0}", _("Today's date prepended to the matched text"))
        + _row2(
            "{im:DateTimeOriginal:%Y%m%d_%H%M%S:unknown}",
            _('Shooting date/time compact; "unknown" if EXIF absent'),
            _BG1,
        )
        + _row2(
            "{im:DateTimeDigitized:%H%M:0000}",
            _('Hour+minute of digitisation; "0000" if absent'),
        )
        + _row2(
            "{im:Make::} {im:Model::}",
            _("Camera make and model (empty string if absent)"),
            _BG1,
        )
        + _row2(
            "{au:artist::unknown}_{au:title::untitled}",
            _('Audio artist and title; "unknown"/"untitled" if absent'),
        )
        + _row2(
            "{au:date:%Y%m%d:00000000}_{au:tracknumber:02:00}_{au:title::untitled}",
            _("Audio release date, zero-padded track number, title"),
            _BG1,
        )
        + _row2(
            "{vi:width::0}x{vi:height::0}_{vi:videocodec::unknown}",
            _("Video resolution and codec (e.g. 1920x1080_AVC)"),
        )
        + _row2(
            "{vi:encodeddate:%Y%m%d:00000000}_{vi:duration:04:0000}s",
            _("Video encoded date and duration in seconds"),
            _BG1,
        )
        + _row2(
            "{im:DateTimeOriginal:%Y-%m-%d:}{vi:encodeddate:%Y-%m-%d:}",
            _(
                "Shooting date for images, encoded date for videos — "
                "the non-matching field is silently empty (mixed-type template)"
            ),
        )
        + _row2("{re:year}_{re:title}", _("Named regex groups (regex mode only)"), _BG1)
        + _row2(
            "{dir}_{mdatetime:%Y%m%d}_{num:03}",
            _("Parent folder, file modification date, 3-digit counter"),
            _BG1,
        )
        + _row2("{1:&lt;12}", _("Capture group 1 left-aligned in 12 characters"))
        + _row2(
            "{im:Model:*^30}",
            _("Camera model centred in 30 characters, each word capitalised"),
            _BG1,
        )
        + _row2("{im:Make:-}", _("Camera make in lowercase, exact field length"))
        + _row2(
            "{2}-{1:%months%:00}",
            _(
                "Group 1 converted by the table “months” (e.g. January → 01);"
                " “00” when it is not in the table"
            ),
            _BG1,
        )
        + _row2(
            "{im:DateTimeOriginal:%Y-%m-%d} - {event} -"
            " {im:DateTimeOriginal:%H-%M-%S} - {newnum:02}",
            _(
                "Photos of a series: shooting date, event, shooting time and"
                " counter; set the Event field to “Sarah birthday” to name the"
                " series without changing the pattern"
            ),
        )
    )

    return (
        _HEAD
        + _h2(_("Replacement fields"))
        + _p(intro)
        + fmt_pre
        + _p(fmt_note)
        + _p(table_note)
        + _p(multi_meta_note)
        + "<hr/>\n"
        + _h3(_("Available fields"))
        + _TABLE_W
        + fields_hdr
        + fields_rows
        + "</table>\n"
        + "<hr/>\n"
        + _h3(_("Metadata fields for <code>{im:…}</code>"))
        + _p(meta_intro)
        + _TABLE_W
        + meta_hdr
        + meta_rows
        + "</table>\n"
        + "<hr/>\n"
        + _h3(_("Audio metadata fields for <code>{au:…}</code>"))
        + _p(audio_intro)
        + _TABLE_W
        + meta_hdr
        + audio_rows
        + "</table>\n"
        + "<hr/>\n"
        + _h3(_("Video metadata fields for <code>{vi:…}</code>"))
        + _p(video_intro)
        + _TABLE_W
        + meta_hdr
        + video_rows
        + "</table>\n"
        + "<hr/>\n"
        + _h3(_("Examples"))
        + _TABLE_W
        + ex_rows
        + "</table>\n"
        + _FOOT
    )


# ── Dialog ────────────────────────────────────────────────────────────────────


class PatternHelpDialog(GeometryMixin, QDialog):
    """Non-modal help window; use show() not exec()."""

    def __init__(
        self,
        html: str,
        title: str,
        state_key: str,
        window_state,
        parent=None,
    ) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle(title)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self._init_geometry(window_state, state_key)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        browser.setHtml(html)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.close)

        layout = QVBoxLayout(self)
        layout.addWidget(browser)
        layout.addWidget(buttons)

        self.resize(560, 500)
