# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

import os

import pytest
from PIL import Image, features

import nautilus_tools_image_resize as m

ORIENTATION = 0x0112
MAKE = 0x010F
GPS = 0x8825


@pytest.mark.parametrize("percent", [75, 50, 40, 30])
def test_percent_is_share_of_pixels(tmp_path, make_jpg, percent):
    src = make_jpg(tmp_path / "a.jpg", size=(400, 200))
    small, fmt, _options = m.resize_image(str(src), percent)
    width, height = small.size
    assert fmt == "JPEG"
    assert width * height == pytest.approx(400 * 200 * percent / 100, rel=0.02)
    assert width / height == pytest.approx(2, rel=0.02)


def test_jpeg_keeps_original_compression(tmp_path, make_jpg):
    src = make_jpg(tmp_path / "a.jpg", size=(400, 200))
    _small, _fmt, options = m.resize_image(str(src), 50)
    assert "qtables" in options
    assert "quality" not in options


def test_gps_is_removed_other_exif_kept(tmp_path, make_jpg):
    src = make_jpg(tmp_path / "a.jpg", size=(400, 200), tags={MAKE: "TestCam", GPS: {1: "N"}})
    with Image.open(src) as img:
        assert img.getexif().get_ifd(GPS), "test photo should have a GPS location"

    m.resize_file(str(src), 50, "originals_resize_x")

    with Image.open(src) as img:
        exif = img.getexif()
        assert GPS not in exif
        assert not exif.get_ifd(GPS)
        assert exif.get(MAKE, "").rstrip("\0") == "TestCam"


def test_exif_orientation_is_applied(tmp_path, make_jpg):
    src = make_jpg(tmp_path / "a.jpg", size=(400, 200), orientation=6)

    m.resize_file(str(src), 50, "originals_resize_x")

    with Image.open(src) as img:
        assert img.size == (141, 283)
        assert img.getexif().get(ORIENTATION, 1) == 1


def test_resize_file_replaces_image_and_keeps_original(tmp_path, make_jpg, hidden_files):
    src = make_jpg(tmp_path / "a.jpg", size=(400, 200))
    os.chmod(src, 0o640)
    original = src.read_bytes()

    m.resize_file(str(src), 50, "originals_resize_x")

    with Image.open(src) as img:
        assert img.format == "JPEG"
        assert img.size == (283, 141)
    assert os.stat(src).st_mode & 0o777 == 0o640
    assert (tmp_path / "originals_resize_x" / "a.jpg").read_bytes() == original
    assert hidden_files(tmp_path) == []


def test_png_stays_png_with_transparency(tmp_path):
    src = tmp_path / "a.png"
    Image.new("RGBA", (100, 100), (255, 0, 0, 128)).save(src)

    m.resize_file(str(src), 25, "originals_resize_x")

    with Image.open(src) as img:
        assert img.format == "PNG"
        assert img.mode == "RGBA"
        assert img.size == (50, 50)


def test_tiff_keeps_compression(tmp_path):
    src = tmp_path / "a.tif"
    Image.new("RGB", (100, 100), "white").save(src, compression="tiff_lzw")

    m.resize_file(str(src), 50, "originals_resize_x")

    with Image.open(src) as img:
        assert img.format == "TIFF"
        assert img.info.get("compression") == "tiff_lzw"


@pytest.mark.skipif(not features.check("webp"), reason="Pillow without WebP")
def test_webp_stays_webp(tmp_path):
    src = tmp_path / "a.webp"
    Image.new("RGB", (100, 100), "white").save(src)

    m.resize_file(str(src), 50, "originals_resize_x")

    with Image.open(src) as img:
        assert img.format == "WEBP"


def test_mpo_photo_is_saved_as_jpeg(tmp_path):
    # Phone photos with extra images inside (Ultra HDR, depth maps).
    Image.init()
    if "MPO" not in Image.SAVE:
        pytest.skip("Pillow cannot write MPO files")
    src = tmp_path / "a.jpg"
    first = Image.new("RGB", (400, 200), "red")
    first.save(src, "MPO", save_all=True, append_images=[Image.new("RGB", (100, 50), "blue")])
    with Image.open(src) as img:
        if img.format != "MPO":
            pytest.skip("Pillow does not open the test file as MPO")

    small, fmt, options = m.resize_image(str(src), 50)
    assert fmt == "JPEG"
    assert "qtables" in options

    m.resize_file(str(src), 50, "originals_resize_x")
    with Image.open(src) as img:
        assert img.format == "JPEG"
        assert img.size == (283, 141)
