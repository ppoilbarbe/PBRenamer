"""Tests for reading the capture date of images (EXIF, XMP, XMP sidecar)."""

from __future__ import annotations

import datetime

import pytest
from PIL import Image

from pbrenamer.core import capture_date
from pbrenamer.core.capture_date import DateSource

S = 10**9
ORIGINAL, DIGITIZED = DateSource.ORIGINAL, DateSource.DIGITIZED

_EXIF_IDS = {
    "DateTimeOriginal": 0x9003,
    "DateTimeDigitized": 0x9004,
    "OffsetTimeOriginal": 0x9011,
    "OffsetTimeDigitized": 0x9012,
    "SubSecTimeOriginal": 0x9291,
    "SubSecTimeDigitized": 0x9292,
}


def _utc(*args) -> int:
    date = datetime.datetime(*args, tzinfo=datetime.UTC)
    return int(date.timestamp()) * S


def _local(*args) -> int:
    return int(datetime.datetime(*args).timestamp()) * S


def xmp_packet(**props: str) -> bytes:
    """An XMP packet with *props* (``exif_DateTimeOriginal="…"``) as
    attributes, wrapped in its xpacket header and trailer."""
    attrs = " ".join(
        f'{key.replace("_", ":", 1)}="{value}"' for key, value in props.items()
    )
    return (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
        '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about=""'
        ' xmlns:exif="http://ns.adobe.com/exif/1.0/"'
        ' xmlns:photoshop="http://ns.adobe.com/photoshop/1.0/"'
        ' xmlns:xmp="http://ns.adobe.com/xap/1.0/"'
        f" {attrs}/>"
        "</rdf:RDF></x:xmpmeta>\n" + " " * 64 + '\n<?xpacket end="w"?>'
    ).encode()


def jpeg(path, xmp: bytes | None = None, **tags: str) -> str:
    """A small JPEG with the EXIF date *tags* (by name) and the *xmp*."""
    exif = Image.Exif()
    ifd = exif.get_ifd(0x8769)
    for name, value in tags.items():
        ifd[_EXIF_IDS[name]] = value
    options = {"exif": exif}
    if xmp is not None:
        options["xmp"] = xmp
    Image.new("RGB", (4, 4)).save(path, **options)
    return str(path)


class TestExif:
    def test_local_time_without_offset(self, tmp_path):
        path = jpeg(tmp_path / "a.jpg", DateTimeOriginal="2021:06:15 10:20:30")
        dates = capture_date.capture_dates(path)
        assert dates[ORIGINAL] == _local(2021, 6, 15, 10, 20, 30)
        # The other date stands in for the missing one.
        assert dates[DIGITIZED] == dates[ORIGINAL]

    def test_offset_and_subseconds(self, tmp_path):
        path = jpeg(
            tmp_path / "a.jpg",
            DateTimeOriginal="2021:06:15 10:20:30",
            OffsetTimeOriginal="+02:00",
            SubSecTimeOriginal="25",
            DateTimeDigitized="2022:01:01 00:00:00",
            OffsetTimeDigitized="-05:30",
        )
        dates = capture_date.capture_dates(path)
        assert dates[ORIGINAL] == _utc(2021, 6, 15, 8, 20, 30) + 250_000_000
        assert dates[DIGITIZED] == _utc(2022, 1, 1, 5, 30)

    @pytest.mark.parametrize("value", ["0000:00:00 00:00:00", "    :  :     :  :  "])
    def test_blank_date(self, tmp_path, value):
        path = jpeg(tmp_path / "a.jpg", DateTimeOriginal=value)
        assert capture_date.capture_dates(path) == {ORIGINAL: None, DIGITIZED: None}

    def test_not_an_image(self, tmp_path):
        path = tmp_path / "a.txt"
        path.write_text("text")
        dates = capture_date.capture_dates(str(path))
        assert dates == {ORIGINAL: None, DIGITIZED: None}

    def test_missing_file(self, tmp_path):
        dates = capture_date.capture_dates(str(tmp_path / "gone.jpg"))
        assert dates == {ORIGINAL: None, DIGITIZED: None}


class TestXmp:
    def test_embedded(self, tmp_path):
        xmp = xmp_packet(
            photoshop_DateCreated="2020-03-04T05:06:07+01:00",
            xmp_CreateDate="2020-03-05T00:00:00Z",
        )
        path = jpeg(tmp_path / "a.jpg", xmp=xmp)
        dates = capture_date.capture_dates(path)
        assert dates[ORIGINAL] == _utc(2020, 3, 4, 4, 6, 7)
        assert dates[DIGITIZED] == _utc(2020, 3, 5)

    def test_exif_before_embedded_xmp(self, tmp_path):
        xmp = xmp_packet(exif_DateTimeOriginal="2020-03-04T05:06:07Z")
        path = jpeg(
            tmp_path / "a.jpg",
            xmp=xmp,
            DateTimeOriginal="2021:06:15 10:20:30",
            OffsetTimeOriginal="+00:00",
        )
        assert capture_date.capture_dates(path)[ORIGINAL] == _utc(
            2021, 6, 15, 10, 20, 30
        )

    def test_sidecar_first(self, tmp_path):
        path = jpeg(
            tmp_path / "a.jpg",
            DateTimeOriginal="2021:06:15 10:20:30",
            OffsetTimeOriginal="+00:00",
        )
        sidecar = tmp_path / "a.xmp"
        sidecar.write_bytes(xmp_packet(exif_DateTimeOriginal="2019-12-31T23:59:59Z"))
        info = tmp_path / "a.info"
        info.write_text("not xml")
        dates = capture_date.capture_dates(path, [str(info), str(sidecar)])
        assert dates[ORIGINAL] == _utc(2019, 12, 31, 23, 59, 59)

    def test_sidecar_as_elements_local_time(self, tmp_path):
        path = tmp_path / "a.png"
        Image.new("RGB", (4, 4)).save(path)
        sidecar = tmp_path / "a.xmp"
        sidecar.write_text(
            '<x:xmpmeta xmlns:x="adobe:ns:meta/">'
            '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
            '<rdf:Description xmlns:exif="http://ns.adobe.com/exif/1.0/">'
            "<exif:DateTimeDigitized>2018-07-08T09:10:11.5</exif:DateTimeDigitized>"
            "</rdf:Description></rdf:RDF></x:xmpmeta>"
        )
        dates = capture_date.capture_dates(str(path), [str(sidecar)])
        expected = _local(2018, 7, 8, 9, 10, 11) + 500_000_000
        assert dates == {ORIGINAL: expected, DIGITIZED: expected}

    @pytest.mark.parametrize("value", ["2020-03-04", "2020-03", "2020", "garbage"])
    def test_date_without_time_ignored(self, tmp_path, value):
        path = jpeg(tmp_path / "a.jpg", xmp=xmp_packet(photoshop_DateCreated=value))
        assert capture_date.capture_dates(path)[ORIGINAL] is None

    def test_broken_sidecar(self, tmp_path):
        path = jpeg(tmp_path / "a.jpg", DateTimeOriginal="2021:06:15 10:20:30")
        sidecar = tmp_path / "a.xmp"
        sidecar.write_text("<x:xmpmeta><unclosed>")
        dates = capture_date.capture_dates(path, [str(sidecar)])
        assert dates[ORIGINAL] == _local(2021, 6, 15, 10, 20, 30)


class TestExiv2Fallback:
    def test_used_for_raw_files_only(self, tmp_path, monkeypatch):
        calls = []

        def read(path):
            calls.append(path)
            return {"DateTimeOriginal": "2021:06:15 10:20:30"}, None

        monkeypatch.setattr(capture_date, "_read_exiv2", read)
        raw = tmp_path / "a.cr3"
        raw.write_bytes(b"\0" * 16)
        other = tmp_path / "a.bin"
        other.write_bytes(b"\0" * 16)
        assert capture_date.capture_dates(str(raw))[ORIGINAL] == _local(
            2021, 6, 15, 10, 20, 30
        )
        assert capture_date.capture_dates(str(other))[ORIGINAL] is None
        assert calls == [str(raw)]
