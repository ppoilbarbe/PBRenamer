"""Video metadata reading via pymediainfo."""

from __future__ import annotations

import datetime
import logging
from collections.abc import Callable
from typing import Any

from pbrenamer.core.meta_common import FieldInfo, FieldType

_log = logging.getLogger(__name__)

try:
    from pymediainfo import MediaInfo

    _MEDIAINFO = True
except ImportError:  # pragma: no cover — required dep; absent only outside project env
    MediaInfo = None  # type: ignore[assignment,misc]
    _MEDIAINFO = False
    _log.debug(
        "pymediainfo not available — {vi:…} metadata fields will always be empty"
    )


# MediaInfo reads numbered images (photo_0001.jpg, photo_0002.jpg…) as one
# image sequence, i.e. a video track: each file must be parsed on its own.
_PARSE_OPTIONS = {"File_TestContinuousFileNames": "0"}


def _parse(path: str):
    """MediaInfo of *path* alone, never as part of an image sequence."""
    return MediaInfo.parse(path, mediainfo_options=_PARSE_OPTIONS)


FIELD_REGISTRY: dict[str, FieldInfo] = {
    "duration": FieldInfo("Duration in seconds", FieldType.INTEGER),
    "bitrate": FieldInfo("Overall bitrate in kbps", FieldType.INTEGER),
    "width": FieldInfo("Video width in pixels", FieldType.INTEGER),
    "height": FieldInfo("Video height in pixels", FieldType.INTEGER),
    "framerate": FieldInfo("Frame rate (e.g. 29.970)", FieldType.STRING),
    "videocodec": FieldInfo("Video codec name (e.g. AVC, HEVC)", FieldType.STRING),
    "audiocodec": FieldInfo("Audio codec name (e.g. AAC)", FieldType.STRING),
    "audiochannels": FieldInfo("Number of audio channels", FieldType.INTEGER),
    "title": FieldInfo("Title tag", FieldType.STRING),
    "encodeddate": FieldInfo("Encoded date/time", FieldType.DATETIME),
    "performer": FieldInfo("Performer / artist", FieldType.STRING),
    "copyright": FieldInfo("Copyright notice", FieldType.STRING),
    "comment": FieldInfo("Comment", FieldType.STRING),
    "description": FieldInfo("Description", FieldType.STRING),
    "genre": FieldInfo("Genre", FieldType.STRING),
}


def _parse_encoded_date(raw: str) -> datetime.datetime | None:
    s = raw.strip()
    if s.upper().startswith("UTC "):
        s = s[4:]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(s[:19], fmt)
        except ValueError:
            pass
    return None


def _get_track(tracks: list, track_type: str):
    for t in tracks:
        if t.track_type == track_type:
            return t
    return None


def _str_attr(track, attr: str) -> str | None:
    v = getattr(track, attr, None)
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _int_attr(track, attr: str) -> int | None:
    v = getattr(track, attr, None)
    if v is None:
        return None
    try:
        return int(float(str(v)))
    except (ValueError, TypeError):
        return None


def _is_video(tracks: list) -> bool:
    """True if *tracks* describe a video file: a Video track, in a file that is
    not an image (safeguard: an image read as a sequence of images has a
    "video/JPEG" track, but its General track still says image/*)."""
    general = _get_track(tracks, "General")
    media_type = str(getattr(general, "internet_media_type", None) or "")
    if media_type.lower().startswith("image/"):
        return False
    return any(t.track_type == "Video" for t in tracks)


def can_read(path: str) -> bool:
    """Return True if pymediainfo finds a video track in *path*."""
    if not _MEDIAINFO:
        return False
    try:
        info = _parse(path)
        return _is_video(info.tracks)
    except Exception:  # noqa: BLE001
        return False


def _text(attr: str) -> Callable[[Any], str | None]:
    """Reader of the text attribute *attr* of a track."""
    return lambda track: _str_attr(track, attr)


def _integer(attr: str) -> Callable[[Any], int | None]:
    """Reader of the integer attribute *attr* of a track."""
    return lambda track: _int_attr(track, attr)


def _thousandths(attr: str) -> Callable[[Any], int | None]:
    """Reader of *attr* divided by 1000 and rounded (ms → s, bps → kbps)."""

    def read(track) -> int | None:
        value = getattr(track, attr, None)
        if value is None:
            return None
        try:
            return int(round(float(value) / 1000))
        except (ValueError, TypeError):
            return None

    return read


def _encoded_date(track) -> datetime.datetime | None:
    raw = getattr(track, "encoded_date", None) or getattr(track, "tagged_date", None)
    return _parse_encoded_date(str(raw)) if raw is not None else None


# Field of FIELD_REGISTRY → (MediaInfo track type, reader of that track).
_READERS: dict[str, tuple[str, Callable[[Any], Any]]] = {
    "duration": ("General", _thousandths("duration")),
    "bitrate": ("General", _thousandths("overall_bit_rate")),
    "title": ("General", _text("title")),
    "performer": ("General", _text("performer")),
    "copyright": ("General", _text("copyright")),
    "comment": ("General", _text("comment")),
    "description": ("General", _text("description")),
    "genre": ("General", _text("genre")),
    "encodeddate": ("General", _encoded_date),
    "width": ("Video", _integer("width")),
    "height": ("Video", _integer("height")),
    "framerate": ("Video", _text("frame_rate")),
    "videocodec": ("Video", _text("format")),
    "audiocodec": ("Audio", _text("format")),
    "audiochannels": ("Audio", _integer("channel_s")),
}


def read_field(path: str, field: str) -> Any | None:
    """Return the value of a video metadata field for *path*, or None if unavailable.

    *field* is case-insensitive. The returned type depends on the field:
    - DATETIME fields → datetime.datetime
    - INTEGER fields → int
    - STRING fields → str

    Returns None if pymediainfo is unavailable, the file is not a supported video
    format, or the field is absent.
    """
    if not _MEDIAINFO:
        return None
    key = field.lower()
    _log.debug("Reading video field %r from %s", key, path)
    try:
        info = _parse(path)
    except Exception as exc:  # noqa: BLE001
        _log.debug("MediaInfo.parse() failed for %s: %s", path, exc)
        return None

    tracks = info.tracks

    # vi: fields apply only to proper video files; image/audio-only files
    # (e.g. JPEG) may expose General-track metadata via MediaInfo but should
    # not match {vi:…} tokens.
    if not _is_video(tracks):
        _log.debug("No video track in %s — {vi:…} fields return None", path)
        return None

    if key not in _READERS:
        return None
    track_type, read = _READERS[key]
    track = _get_track(tracks, track_type)
    return read(track) if track is not None else None
