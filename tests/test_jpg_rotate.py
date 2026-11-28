# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

import os
import shutil

import pytest
from PIL import Image

import nautilus_tools_jpg_rotate as m

ORIENTATION = 0x0112


# Every rotation is tested twice: losslessly with jpegtran (when installed)
# and with the Pillow fallback.
@pytest.fixture(params=["jpegtran", "pillow"])
def engine(request, monkeypatch):
    if request.param == "jpegtran":
        if not shutil.which("jpegtran"):
            pytest.skip("jpegtran is not installed")
        monkeypatch.setattr(m, "JPEGTRAN", shutil.which("jpegtran"))
    else:
        monkeypatch.setattr(m, "JPEGTRAN", None)
    return request.param


# The test photo is 64 x 32, left half red, right half blue.
@pytest.mark.parametrize(
    "direction, size, red_side",
    [
        ("right", (32, 64), "top"),     # clockwise: left edge goes to the top
        ("left", (32, 64), "bottom"),   # anticlockwise: left edge to the bottom
        ("180", (64, 32), "right"),
    ],
)
def test_rotate(tmp_path, make_jpg, sides, hidden_files, engine, direction, size, red_side):
    src = make_jpg(tmp_path / "photo.jpg")
    original = src.read_bytes()

    m.rotate_file(str(src), direction, "originals_jpg_x")

    with Image.open(src) as img:
        assert img.size == size
    assert sides(src)[red_side] == "red"
    assert (tmp_path / "originals_jpg_x" / "photo.jpg").read_bytes() == original
    assert hidden_files(tmp_path) == []


def test_rotate_photo_with_exif_orientation(tmp_path, make_jpg, sides, engine):
    # Stored 64 x 32 with orientation 6: viewers show it turned clockwise,
    # red on top. Rotating left brings it back: 64 x 32, red on the left,
    # and the tag must say "upright", so viewers do not turn it again.
    src = make_jpg(tmp_path / "photo.jpg", orientation=6)

    m.rotate_file(str(src), "left", "originals_jpg_x")

    with Image.open(src) as img:
        assert img.size == (64, 32)
        assert img.getexif().get(ORIENTATION, 1) == 1
    assert sides(src)["left"] == "red"


def test_rotate_keeps_permissions_and_exif(tmp_path, make_jpg, engine):
    src = make_jpg(tmp_path / "photo.jpg", tags={0x010F: "TestCam"})
    os.chmod(src, 0o640)

    m.rotate_file(str(src), "right", "originals_jpg_x")

    assert os.stat(src).st_mode & 0o777 == 0o640
    with Image.open(src) as img:
        assert img.getexif().get(0x010F, "").rstrip("\0") == "TestCam"


def test_read_orientation(tmp_path, make_jpg):
    assert m.read_orientation(str(make_jpg(tmp_path / "a.jpg"))) == 1
    assert m.read_orientation(str(make_jpg(tmp_path / "b.jpg", orientation=8))) == 8


def test_reset_orientation_tag(tmp_path, make_jpg):
    path = make_jpg(tmp_path / "a.jpg", orientation=8)
    size = path.stat().st_size

    assert m.reset_orientation_tag(str(path)) is True

    assert m.read_orientation(str(path)) == 1
    assert path.stat().st_size == size  # changed in place, not re-encoded
    with Image.open(path) as img:
        img.load()


def test_reset_orientation_tag_without_exif(tmp_path, make_jpg):
    path = make_jpg(tmp_path / "a.jpg")
    data = path.read_bytes()
    assert m.reset_orientation_tag(str(path)) is True
    assert path.read_bytes() == data


def test_reset_orientation_tag_on_non_jpeg(tmp_path):
    path = tmp_path / "a.jpg"
    path.write_bytes(b"not a jpeg")
    assert m.reset_orientation_tag(str(path)) is False
