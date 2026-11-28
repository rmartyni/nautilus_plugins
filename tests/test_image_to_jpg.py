# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

import os

import pytest
from PIL import Image

import nautilus_tools_image_to_jpg_dialog as m

ORIENTATION = 0x0112


def test_output_path_replaces_extension():
    assert m.output_path_for("/pics/a.png") == "/pics/a.jpg"
    assert m.output_path_for("/pics/IMG_1.HEIC") == "/pics/IMG_1.jpg"


def test_no_conflicts(tmp_path):
    sources = [str(tmp_path / "a.png"), str(tmp_path / "b.gif")]
    assert m.find_conflicts(sources, "originals_jpg_x") == []


def test_conflict_with_existing_jpg(tmp_path):
    (tmp_path / "a.jpg").write_bytes(b"")
    problems = m.find_conflicts([str(tmp_path / "a.png")], "originals_jpg_x")
    assert problems == ["File already exists: a.jpg"]


def test_conflict_with_same_output_name(tmp_path):
    problems = m.find_conflicts([str(tmp_path / "a.png"), str(tmp_path / "a.gif")], "originals_jpg_x")
    assert problems == ["Same output name for a.png and a.gif: a.jpg"]


def test_conflict_with_existing_originals_folder(tmp_path):
    (tmp_path / "originals_jpg_x").mkdir()
    problems = m.find_conflicts([str(tmp_path / "a.png")], "originals_jpg_x")
    assert problems == ["Folder already exists: originals_jpg_x"]


@pytest.mark.parametrize(
    "img",
    [
        Image.new("RGBA", (2, 2), (255, 0, 0, 0)),
        Image.new("LA", (2, 2), (0, 0)),
    ],
    ids=["RGBA", "LA"],
)
def test_transparency_becomes_white(img):
    rgb = m.to_rgb(img)
    assert rgb.mode == "RGB"
    assert rgb.getpixel((0, 0)) == (255, 255, 255)


def test_palette_transparency_becomes_white():
    img = Image.new("P", (2, 2), 0)
    img.putpalette([0, 0, 0] * 256)
    img.info["transparency"] = 0
    assert m.to_rgb(img).getpixel((0, 0)) == (255, 255, 255)


def test_opaque_colour_is_kept():
    assert m.to_rgb(Image.new("RGBA", (2, 2), (255, 0, 0, 255))).getpixel((0, 0)) == (255, 0, 0)


def test_16_bit_greyscale_is_rescaled():
    # Without rescaling, every value above 255 would turn white.
    img = Image.new("I;16", (2, 2), 32768)
    r, g, b = m.to_rgb(img).getpixel((0, 0))
    assert r == g == b
    assert 120 <= r <= 136


def test_convert_png_to_jpg(tmp_path, hidden_files):
    src = tmp_path / "a.png"
    Image.new("RGBA", (40, 20), (0, 128, 0, 255)).save(src)
    os.chmod(src, 0o640)
    dst = tmp_path / "a.jpg"

    m.convert_to_jpg(str(src), str(dst))

    with Image.open(dst) as img:
        assert img.format == "JPEG"
        assert img.mode == "RGB"
        assert img.size == (40, 20)
    assert os.stat(dst).st_mode & 0o777 == 0o640
    assert src.exists()  # moving the original is a separate step
    assert hidden_files(tmp_path) == []


def test_convert_applies_exif_orientation(tmp_path):
    src = tmp_path / "a.png"
    exif = Image.Exif()
    exif[ORIENTATION] = 6  # viewers turn it 90° clockwise
    Image.new("RGB", (40, 20), "white").save(src, exif=exif.tobytes())
    dst = tmp_path / "a.jpg"

    m.convert_to_jpg(str(src), str(dst))

    with Image.open(dst) as img:
        assert img.size == (20, 40)
        assert img.getexif().get(ORIENTATION, 1) == 1


def test_heic_without_support_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "HEIF_SUPPORT", False)
    monkeypatch.setattr(m, "HEIF_TOOL", None)
    with pytest.raises(RuntimeError):
        m.convert_to_jpg(str(tmp_path / "a.heic"), str(tmp_path / "a.jpg"))
    assert not (tmp_path / "a.jpg").exists()


def test_move_original(tmp_path):
    src = tmp_path / "a.png"
    src.write_bytes(b"png")
    m.move_original(str(src), "originals_jpg_x")
    assert not src.exists()
    assert (tmp_path / "originals_jpg_x" / "a.png").read_bytes() == b"png"
