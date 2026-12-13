"""Tests for video metadata reading (video_meta module)."""

from __future__ import annotations

import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pbrenamer.core import video_meta
from pbrenamer.core.meta_common import FieldType
from pbrenamer.core.video_meta import read_field

# Real MP4 generated with ffmpeg (320x240, AVC+AAC, 2 s, ultrafast/crf40).
# Fields present: width, height, duration, framerate, videocodec, audiocodec,
#                 audiochannels, bitrate, title, encodeddate.
SAMPLE_VIDEO = Path(__file__).parent / "data" / "sample_video.mp4"

# Expected values derived from pymediainfo on the generated file.
_EXPECTED_ENCODED_DATE = datetime.datetime(2024, 6, 15, 8, 30, 0)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_track(track_type: str, **attrs):
    t = MagicMock()
    t.track_type = track_type
    for k, v in attrs.items():
        setattr(t, k, v)
    return t


def _make_mediainfo(*tracks):
    mi = MagicMock()
    mi.tracks = list(tracks)
    return mi


def _read(field: str, *, general=None, video=None, audio=None) -> object:
    """Call read_field with a mocked MediaInfo.parse() result."""
    tracks = []
    if general is not None:
        tracks.append(_make_track("General", **general))
    if video is not None:
        tracks.append(_make_track("Video", **video))
    if audio is not None:
        tracks.append(_make_track("Audio", **audio))
    mi = _make_mediainfo(*tracks)
    with patch("pbrenamer.core.video_meta.MediaInfo") as mock_cls:
        mock_cls.parse.return_value = mi
        with patch.object(video_meta, "_MEDIAINFO", True):
            return read_field("/fake/video.mp4", field)


# ---------------------------------------------------------------------------
# Field registry
# ---------------------------------------------------------------------------


class TestFieldRegistry:
    def test_known_fields_present(self):
        for key in ("duration", "width", "height", "videocodec", "framerate"):
            assert key in video_meta.FIELD_REGISTRY

    def test_duration_is_integer(self):
        assert video_meta.FIELD_REGISTRY["duration"].type == FieldType.INTEGER

    def test_videocodec_is_string(self):
        assert video_meta.FIELD_REGISTRY["videocodec"].type == FieldType.STRING

    def test_encodeddate_is_datetime(self):
        assert video_meta.FIELD_REGISTRY["encodeddate"].type == FieldType.DATETIME

    def test_every_field_has_a_reader(self):
        assert set(video_meta._READERS) == set(video_meta.FIELD_REGISTRY)

    def test_editorial_fields_are_string(self):
        for key in ("performer", "copyright", "comment", "description", "genre"):
            assert video_meta.FIELD_REGISTRY[key].type == FieldType.STRING


# ---------------------------------------------------------------------------
# _parse_encoded_date
# ---------------------------------------------------------------------------


class TestParseEncodedDate:
    def test_utc_prefix(self):
        result = video_meta._parse_encoded_date("UTC 2023-07-14 10:30:00")
        assert result == datetime.datetime(2023, 7, 14, 10, 30, 0)

    def test_no_prefix(self):
        result = video_meta._parse_encoded_date("2023-07-14 10:30:00")
        assert result == datetime.datetime(2023, 7, 14, 10, 30, 0)

    def test_iso_t_separator(self):
        result = video_meta._parse_encoded_date("2023-07-14T10:30:00")
        assert result == datetime.datetime(2023, 7, 14, 10, 30, 0)

    def test_date_only(self):
        result = video_meta._parse_encoded_date("2023-07-14")
        assert result == datetime.datetime(2023, 7, 14, 0, 0, 0)

    def test_garbage_returns_none(self):
        result = video_meta._parse_encoded_date("not a date")
        assert result is None


# ---------------------------------------------------------------------------
# _get_track
# ---------------------------------------------------------------------------


class TestGetTrack:
    def test_returns_first_matching(self):
        g = _make_track("General")
        v = _make_track("Video")
        assert video_meta._get_track([g, v], "Video") is v

    def test_returns_none_when_absent(self):
        g = _make_track("General")
        assert video_meta._get_track([g], "Video") is None


# ---------------------------------------------------------------------------
# read_field — library unavailable
# ---------------------------------------------------------------------------


class TestReadFieldNoLibrary:
    def test_returns_none_when_no_mediainfo(self):
        with patch.object(video_meta, "_MEDIAINFO", False):
            assert read_field("/any/file.mp4", "width") is None


# ---------------------------------------------------------------------------
# read_field — General track fields
# ---------------------------------------------------------------------------


class TestDuration:
    def test_milliseconds_converted_to_seconds(self):
        assert _read("duration", general={"duration": 125_400}, video={}) == 125

    def test_fractional_rounded(self):
        assert _read("duration", general={"duration": 1500}, video={}) == 2

    def test_none_when_absent(self):
        assert _read("duration", general={"duration": None}, video={}) is None

    def test_none_when_no_general_track(self):
        assert _read("duration") is None

    def test_case_insensitive(self):
        assert _read("DURATION", general={"duration": 60_000}, video={}) == 60


class TestBitrate:
    def test_bits_per_second_to_kbps(self):
        assert (
            _read("bitrate", general={"overall_bit_rate": 4_000_000}, video={}) == 4000
        )

    def test_none_when_absent(self):
        assert _read("bitrate", general={"overall_bit_rate": None}, video={}) is None


class TestTitle:
    def test_returns_title(self):
        assert _read("title", general={"title": "My Movie"}, video={}) == "My Movie"

    def test_strips_whitespace(self):
        assert _read("title", general={"title": "  Clip  "}, video={}) == "Clip"

    def test_none_when_empty(self):
        assert _read("title", general={"title": ""}, video={}) is None

    def test_none_when_absent(self):
        assert _read("title", general={"title": None}, video={}) is None


class TestPerformer:
    def test_returns_performer(self):
        assert _read("performer", general={"performer": "Jane Doe"}, video={}) == (
            "Jane Doe"
        )

    def test_none_when_absent(self):
        assert _read("performer", general={"performer": None}, video={}) is None


class TestCopyright:
    def test_returns_copyright(self):
        assert (
            _read("copyright", general={"copyright": "(c) 2024 Jane Doe"}, video={})
            == "(c) 2024 Jane Doe"
        )

    def test_none_when_absent(self):
        assert _read("copyright", general={"copyright": None}, video={}) is None


class TestComment:
    def test_returns_comment(self):
        assert _read("comment", general={"comment": "Family trip"}, video={}) == (
            "Family trip"
        )

    def test_none_when_absent(self):
        assert _read("comment", general={"comment": None}, video={}) is None


class TestDescription:
    def test_returns_description(self):
        assert _read(
            "description", general={"description": "Behind the scenes"}, video={}
        ) == ("Behind the scenes")

    def test_none_when_absent(self):
        assert _read("description", general={"description": None}, video={}) is None


class TestGenre:
    def test_returns_genre(self):
        assert _read("genre", general={"genre": "Documentary"}, video={}) == (
            "Documentary"
        )

    def test_none_when_absent(self):
        assert _read("genre", general={"genre": None}, video={}) is None


class TestEncodedDate:
    def test_parses_utc_date(self):
        result = _read(
            "encodeddate",
            general={"encoded_date": "UTC 2022-03-15 08:00:00"},
            video={},
        )
        assert result == datetime.datetime(2022, 3, 15, 8, 0, 0)

    def test_none_when_absent(self):
        result = _read(
            "encodeddate",
            general={"encoded_date": None, "tagged_date": None},
            video={},
        )
        assert result is None


# ---------------------------------------------------------------------------
# read_field — Video track fields
# ---------------------------------------------------------------------------


class TestWidth:
    def test_returns_int(self):
        assert _read("width", video={"width": 1920}) == 1920

    def test_none_when_no_video_track(self):
        assert _read("width", general={"duration": 1000}) is None


class TestHeight:
    def test_returns_int(self):
        assert _read("height", video={"height": 1080}) == 1080


class TestFramerate:
    def test_returns_string(self):
        assert _read("framerate", video={"frame_rate": "29.970"}) == "29.970"

    def test_none_when_empty(self):
        assert _read("framerate", video={"frame_rate": ""}) is None


class TestVideoCodec:
    def test_returns_format(self):
        assert _read("videocodec", video={"format": "AVC"}) == "AVC"

    def test_none_when_no_video_track(self):
        assert _read("videocodec") is None


# ---------------------------------------------------------------------------
# read_field — Audio track fields
# ---------------------------------------------------------------------------


class TestAudioCodec:
    def test_returns_format(self):
        assert _read("audiocodec", video={}, audio={"format": "AAC"}) == "AAC"

    def test_none_when_no_audio_track(self):
        assert _read("audiocodec", video={}) is None

    def test_none_when_no_video_track(self):
        # Audio-only file (e.g. MP3): vi: fields must not match.
        assert _read("audiocodec", audio={"format": "MP3"}) is None


class TestAudioChannels:
    def test_returns_int(self):
        assert _read("audiochannels", video={}, audio={"channel_s": 2}) == 2

    def test_none_when_absent(self):
        assert _read("audiochannels", video={}, audio={"channel_s": None}) is None


# ---------------------------------------------------------------------------
# read_field — unknown field
# ---------------------------------------------------------------------------


class TestBitrateNoGeneralTrack:
    def test_none_when_no_general_track(self):
        assert _read("bitrate") is None


class TestEncodedDateNoGeneralTrack:
    def test_none_when_no_general_track(self):
        assert _read("encodeddate") is None


class TestDurationValueError:
    def test_non_numeric_duration_returns_none(self):
        assert _read("duration", general={"duration": "not-a-number"}, video={}) is None


class TestBitrateValueError:
    def test_non_numeric_bitrate_returns_none(self):
        assert (
            _read("bitrate", general={"overall_bit_rate": "not-a-number"}, video={})
            is None
        )


class TestIntAttr:
    def test_non_numeric_value_returns_none(self):
        track = MagicMock()
        track.width = "not-a-number"
        assert video_meta._int_attr(track, "width") is None

    def test_none_attribute_returns_none(self):
        track = MagicMock()
        track.width = None
        assert video_meta._int_attr(track, "width") is None


class TestCanRead:
    def test_returns_false_when_mediainfo_unavailable(self, tmp_path):
        f = tmp_path / "video.mp4"
        f.touch()
        with patch.object(video_meta, "_MEDIAINFO", False):
            assert video_meta.can_read(str(f)) is False

    def test_returns_true_when_video_track_found(self, tmp_path):
        f = tmp_path / "video.mp4"
        f.touch()
        mock_track = MagicMock()
        mock_track.track_type = "Video"
        mock_info = MagicMock()
        mock_info.tracks = [mock_track]
        with patch.object(video_meta, "_MEDIAINFO", True):
            with patch("pbrenamer.core.video_meta.MediaInfo") as mock_cls:
                mock_cls.parse.return_value = mock_info
                assert video_meta.can_read(str(f)) is True

    def test_returns_false_when_no_video_track(self, tmp_path):
        f = tmp_path / "audio.mp3"
        f.touch()
        mock_track = MagicMock()
        mock_track.track_type = "Audio"
        mock_info = MagicMock()
        mock_info.tracks = [mock_track]
        with patch.object(video_meta, "_MEDIAINFO", True):
            with patch("pbrenamer.core.video_meta.MediaInfo") as mock_cls:
                mock_cls.parse.return_value = mock_info
                assert video_meta.can_read(str(f)) is False

    def test_returns_false_on_exception(self, tmp_path):
        f = tmp_path / "broken.mp4"
        f.touch()
        with patch.object(video_meta, "_MEDIAINFO", True):
            with patch("pbrenamer.core.video_meta.MediaInfo") as mock_cls:
                mock_cls.parse.side_effect = Exception("parse error")
                assert video_meta.can_read(str(f)) is False


class TestUnknownField:
    def test_unknown_field_returns_none(self):
        assert _read("nonexistent", general={"duration": 1000}, video={}) is None


# ---------------------------------------------------------------------------
# read_field — no video track (image / audio-only files)
# Regression: MediaInfo can parse JPEG files and expose General-track metadata
# (e.g. encoded_date from EXIF). Without the video-track guard, {vi:encodeddate}
# would resolve on a JPEG, duplicating the date alongside {im:DateTimeDigitized}.
# ---------------------------------------------------------------------------


class TestNoVideoTrack:
    """All vi: fields must return None when no Video track is present."""

    def test_encodeddate_none_for_image_file(self):
        # Simulates a JPEG: General track with encoded_date, but no Video track.
        result = _read(
            "encodeddate", general={"encoded_date": "UTC 2024-05-29 17:30:01"}
        )
        assert result is None

    def test_duration_none_for_image_file(self):
        assert _read("duration", general={"duration": 1000}) is None

    def test_bitrate_none_for_image_file(self):
        assert _read("bitrate", general={"overall_bit_rate": 1_000_000}) is None

    def test_title_none_for_image_file(self):
        assert _read("title", general={"title": "Photo"}) is None

    def test_performer_none_for_image_file(self):
        assert _read("performer", general={"performer": "Jane Doe"}) is None

    def test_copyright_none_for_image_file(self):
        assert _read("copyright", general={"copyright": "(c) 2024"}) is None

    def test_comment_none_for_image_file(self):
        assert _read("comment", general={"comment": "Note"}) is None

    def test_description_none_for_image_file(self):
        assert _read("description", general={"description": "Desc"}) is None

    def test_genre_none_for_image_file(self):
        assert _read("genre", general={"genre": "Documentary"}) is None

    def test_width_none_for_image_file(self):
        # width is already None without a Video track; still None after fix.
        assert _read("width", general={"duration": 0}) is None

    def test_audiocodec_none_for_audio_only_file(self):
        # Audio-only file has no Video track; vi: must not match.
        assert _read("audiocodec", audio={"format": "FLAC"}) is None

    def test_width_none_for_image_with_jpeg_video_track(self):
        # A numbered JPEG read as an image sequence has a "video/JPEG" track,
        # but the General track still identifies the file as an image.
        general = {"internet_media_type": "image/jpeg"}
        video = {"width": 3056, "format": "JPEG"}
        assert _read("width", general=general, video=video) is None

    def test_can_read_false_for_image_with_jpeg_video_track(self, tmp_path):
        tracks = [
            _make_track("General", internet_media_type="image/jpeg"),
            _make_track("Video", format="JPEG"),
        ]
        with patch.object(video_meta, "_MEDIAINFO", True):
            with patch("pbrenamer.core.video_meta.MediaInfo") as mock_cls:
                mock_cls.parse.return_value = _make_mediainfo(*tracks)
                assert video_meta.can_read(str(tmp_path / "photo.jpg")) is False


# ---------------------------------------------------------------------------
# read_field — parse failure
# ---------------------------------------------------------------------------


class TestImageSequence:
    def test_numbered_images_are_not_a_video(self, tmp_path):
        # MediaInfo would read photo_0001.jpg… as one image sequence (a video).
        sample = (Path(__file__).parent / "data" / "sample_exif.jpg").read_bytes()
        for i in range(1, 41):
            (tmp_path / f"photo_{i:04}.jpg").write_bytes(sample)
        first = str(tmp_path / "photo_0001.jpg")
        assert video_meta.can_read(first) is False
        assert video_meta.read_field(first, "width") is None


class TestParseFailure:
    def test_exception_returns_none(self):
        with patch("pbrenamer.core.video_meta.MediaInfo") as mock_cls:
            mock_cls.parse.side_effect = Exception("read error")
            with patch.object(video_meta, "_MEDIAINFO", True):
                assert read_field("/bad/file.mp4", "width") is None


# ---------------------------------------------------------------------------
# Integration tests (real MP4 file)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not SAMPLE_VIDEO.exists(), reason="sample_video.mp4 not found")
class TestRealFile:
    path = str(SAMPLE_VIDEO)

    def test_width(self):
        assert read_field(self.path, "width") == 320

    def test_height(self):
        assert read_field(self.path, "height") == 240

    def test_duration(self):
        assert read_field(self.path, "duration") == 2

    def test_framerate(self):
        assert read_field(self.path, "framerate") == "25.000"

    def test_videocodec(self):
        assert read_field(self.path, "videocodec") == "AVC"

    def test_audiocodec(self):
        assert read_field(self.path, "audiocodec") == "AAC"

    def test_audiochannels(self):
        assert read_field(self.path, "audiochannels") == 1

    def test_bitrate(self):
        assert read_field(self.path, "bitrate") == 111

    def test_title(self):
        assert read_field(self.path, "title") == "PBRenamer test clip"

    def test_encodeddate(self):
        assert read_field(self.path, "encodeddate") == _EXPECTED_ENCODED_DATE

    def test_case_insensitive(self):
        assert read_field(self.path, "WIDTH") == read_field(self.path, "width")
