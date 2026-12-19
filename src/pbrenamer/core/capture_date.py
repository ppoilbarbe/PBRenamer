"""Capture date of an image: shooting or digitization date, from its XMP
sidecar, its EXIF or its embedded XMP.

Dates are integers, in nanoseconds since the epoch, like in ``redate``.  An
EXIF date has no time zone: its ``OffsetTime*`` tag is used when present,
else it is read as local time.  A date without a time of day is ignored.
"""

from __future__ import annotations

import datetime
import enum
import logging
import os
import re
import xml.etree.ElementTree as ET
from collections.abc import Sequence

_log = logging.getLogger(__name__)

try:
    from PIL import Image

    _PILLOW = True
except ImportError:  # pragma: no cover — required dependency
    _PILLOW = False


class DateSource(enum.Enum):
    """Which date of the image is wanted."""

    ORIGINAL = "original"  # shooting date
    DIGITIZED = "digitized"  # digitization date (scans)


_OTHER = {
    DateSource.ORIGINAL: DateSource.DIGITIZED,
    DateSource.DIGITIZED: DateSource.ORIGINAL,
}

# EXIF tag names of each source: (date, offset, sub-seconds).
_EXIF_NAMES = {
    DateSource.ORIGINAL: (
        "DateTimeOriginal",
        "OffsetTimeOriginal",
        "SubSecTimeOriginal",
    ),
    DateSource.DIGITIZED: (
        "DateTimeDigitized",
        "OffsetTimeDigitized",
        "SubSecTimeDigitized",
    ),
}
_EXIF_TAG_IDS = {
    0x9003: "DateTimeOriginal",
    0x9004: "DateTimeDigitized",
    0x9011: "OffsetTimeOriginal",
    0x9012: "OffsetTimeDigitized",
    0x9291: "SubSecTimeOriginal",
    0x9292: "SubSecTimeDigitized",
}
_EXIF_IFD = 0x8769
_XMP_TAG = 0x02BC  # XMLPacket, TIFF

_NAMESPACES = {
    "exif": "http://ns.adobe.com/exif/1.0/",
    "photoshop": "http://ns.adobe.com/photoshop/1.0/",
    "xmp": "http://ns.adobe.com/xap/1.0/",
}
# XMP properties of each source, the first found wins.
_XMP_PROPS = {
    DateSource.ORIGINAL: ("exif:DateTimeOriginal", "photoshop:DateCreated"),
    DateSource.DIGITIZED: ("exif:DateTimeDigitized", "xmp:CreateDate"),
}

# Files Pillow cannot open, read with pyexiv2 when it is installed.
_EXIV2_EXTENSIONS = frozenset(
    {
        ".arw",
        ".avif",
        ".cr2",
        ".cr3",
        ".dng",
        ".heic",
        ".heif",
        ".nef",
        ".orf",
        ".pef",
        ".raf",
        ".rw2",
        ".srw",
    }
)

_EPOCH = datetime.datetime(1970, 1, 1, tzinfo=datetime.UTC)
_OFFSET_RE = re.compile(r"([+-])(\d{2}):?(\d{2})")
_XMP_TIME_RE = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")


# ── Date conversion ───────────────────────────────────────────────────────────


def _to_ns(date: datetime.datetime) -> int:
    """*date* in nanoseconds since the epoch; a naive date is local time."""
    if date.tzinfo is None:
        date = date.astimezone()
    return (date - _EPOCH) // datetime.timedelta(microseconds=1) * 1000


def _exif_date_ns(value: str, offset: str | None, subsec: str | None) -> int | None:
    """EXIF ``YYYY:MM:DD HH:MM:SS`` date, with its offset and sub-seconds."""
    try:
        date = datetime.datetime.strptime(value.strip("\x00 "), "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None
    if offset and (match := _OFFSET_RE.fullmatch(offset.strip("\x00 "))):
        sign, hours, minutes = match.groups()
        delta = datetime.timedelta(hours=int(hours), minutes=int(minutes))
        date = date.replace(tzinfo=datetime.timezone(-delta if sign == "-" else delta))
    fraction = 0
    digits = (subsec or "").strip("\x00 ")
    if digits.isdigit():
        fraction = int(digits[:9].ljust(9, "0"))
    try:
        return _to_ns(date) + fraction
    except (OverflowError, OSError, ValueError):
        return None


def _xmp_date_ns(value: str) -> int | None:
    """ISO 8601 XMP date; None without a time of day."""
    value = value.strip()
    if not _XMP_TIME_RE.match(value):
        return None
    try:
        return _to_ns(datetime.datetime.fromisoformat(value))
    except (OverflowError, OSError, ValueError):
        return None


# ── XMP ───────────────────────────────────────────────────────────────────────


def _xmp_properties(packet: bytes | str) -> dict[str, str]:
    """Date properties of an XMP packet, as ``prefix:Name`` → text."""
    if isinstance(packet, str):
        packet = packet.encode("utf-8")
    packet = packet.strip(b"\x00 \t\r\n")
    start = packet.find(b"<x:xmpmeta")
    if start < 0:
        start = packet.find(b"<rdf:RDF")
    if start > 0:
        packet = packet[start:]
    try:
        root = ET.fromstring(packet)
    except ET.ParseError:
        # Text after the root element (xpacket trailer, padding).
        for end_tag in (b"</x:xmpmeta>", b"</rdf:RDF>"):
            end = packet.rfind(end_tag)
            if end >= 0:
                try:
                    root = ET.fromstring(packet[: end + len(end_tag)])
                    break
                except ET.ParseError:
                    pass
        else:
            return {}
    wanted = {
        f"{{{_NAMESPACES[prefix]}}}{name}": f"{prefix}:{name}"
        for props in _XMP_PROPS.values()
        for prefix, name in (p.split(":") for p in props)
    }
    found: dict[str, str] = {}
    for element in root.iter():
        for key, value in element.attrib.items():
            if key in wanted:
                found.setdefault(wanted[key], value)
        if element.tag in wanted and element.text and element.text.strip():
            found.setdefault(wanted[element.tag], element.text)
    return found


def _sidecar_xmp(sidecars: Sequence[str]) -> dict[str, str]:
    for path in sidecars:
        if path.lower().endswith(".xmp"):
            try:
                with open(path, "rb") as f:
                    return _xmp_properties(f.read())
            except OSError as exc:
                _log.debug("Cannot read %s: %s", path, exc)
    return {}


# ── Image ─────────────────────────────────────────────────────────────────────


def _read_pillow(path: str) -> tuple[dict[str, str], bytes | str | None] | None:
    """EXIF date tags and embedded XMP packet; None if Pillow cannot open
    *path*."""
    if not _PILLOW:  # pragma: no cover
        return None
    try:
        with Image.open(path) as img:
            exif = img.getexif()
            tags: dict[str, str] = {}
            for source in (exif, exif.get_ifd(_EXIF_IFD)):
                for tag_id, name in _EXIF_TAG_IDS.items():
                    if tag_id in source and name not in tags:
                        tags[name] = str(source[tag_id])
            packet = (
                img.info.get("xmp")
                or img.info.get("XML:com.adobe.xmp")
                or exif.get(_XMP_TAG)
            )
    except Exception as exc:  # noqa: BLE001
        _log.debug("Pillow cannot read %s: %s", path, exc)
        return None
    return tags, packet


def _read_exiv2(path: str) -> tuple[dict[str, str], str | None] | None:
    """Same as _read_pillow(), with pyexiv2 (raw and HEIF files)."""
    try:
        import pyexiv2  # noqa: PLC0415
    except ImportError:
        return None
    try:
        img = pyexiv2.Image(path)
    except Exception as exc:  # noqa: BLE001
        _log.debug("pyexiv2 cannot read %s: %s", path, exc)
        return None
    try:
        try:
            exif = img.read_exif()
        except Exception:  # noqa: BLE001
            exif = {}
        try:
            packet = img.read_raw_xmp()
        except Exception:  # noqa: BLE001
            packet = None
    finally:
        img.close()
    names = set(_EXIF_TAG_IDS.values())
    tags = {
        name: str(value)
        for key, value in exif.items()
        if (name := key.rpartition(".")[2]) in names
    }
    return tags, packet


def _image_data(path: str) -> tuple[dict[str, str], dict[str, str]]:
    """EXIF date tags and embedded XMP date properties of *path*."""
    data = _read_pillow(path)
    if data is None and os.path.splitext(path)[1].lower() in _EXIV2_EXTENSIONS:
        data = _read_exiv2(path)
    if data is None:
        return {}, {}
    tags, packet = data
    return tags, (_xmp_properties(packet) if packet else {})


def _from_exif(tags: dict[str, str], source: DateSource) -> int | None:
    date, offset, subsec = _EXIF_NAMES[source]
    if date not in tags:
        return None
    return _exif_date_ns(tags[date], tags.get(offset), tags.get(subsec))


def _from_xmp(props: dict[str, str], source: DateSource) -> int | None:
    for prop in _XMP_PROPS[source]:
        if prop in props and (date := _xmp_date_ns(props[prop])) is not None:
            return date
    return None


def capture_dates(
    path: str, sidecars: Sequence[str] = ()
) -> dict[DateSource, int | None]:
    """Shooting and digitization dates of the image *path*, None when absent.

    Each date is looked for in the XMP sidecar among *sidecars* first (it
    holds the corrections made in photo managers), then in the EXIF, then in
    the embedded XMP; failing that, the other date is used.
    """
    sidecar = _sidecar_xmp(sidecars)
    tags, embedded = _image_data(path)

    def lookup(source: DateSource) -> int | None:
        for date in (
            _from_xmp(sidecar, source),
            _from_exif(tags, source),
            _from_xmp(embedded, source),
        ):
            if date is not None:
                return date
        return None

    found = {source: lookup(source) for source in DateSource}
    return {
        source: date if date is not None else found[_OTHER[source]]
        for source, date in found.items()
    }
