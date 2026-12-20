# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# The installed helpers run as separate processes, as started from the menu.
# Only runs without a window: errors and the dialogs open GTK windows.

import pytest
from PIL import Image


def test_rotate(tmp_path, run_helper, make_jpg, red_side):
    files = [make_jpg(tmp_path / "zdjęcie 1.jpg"), make_jpg(tmp_path / "b.jpg")]
    originals = [f.read_bytes() for f in files]

    result = run_helper("jpg_rotate", "right", *files)

    assert result.returncode == 0, result.stderr
    [folder] = tmp_path.glob("originals_jpg_*")
    for path, original in zip(files, originals):
        with Image.open(path) as img:
            assert img.size == (32, 64)
        assert red_side(path) == "top"
        assert (folder / path.name).read_bytes() == original


def test_resize(tmp_path, run_helper, make_jpg):
    jpg = make_jpg(tmp_path / "a b.jpg", size=(400, 200))
    png = tmp_path / "c.png"
    Image.new("RGBA", (100, 100), (0, 0, 255, 128)).save(png)

    result = run_helper("image_resize", "50", jpg, png)

    assert result.returncode == 0, result.stderr
    with Image.open(jpg) as img:
        assert (img.format, img.size) == ("JPEG", (283, 141))
    with Image.open(png) as img:
        assert (img.format, img.size) == ("PNG", (71, 71))
    [folder] = tmp_path.glob("originals_resize_*")
    assert sorted(p.name for p in folder.iterdir()) == ["a b.jpg", "c.png"]


@pytest.mark.parametrize(
    "name, args",
    [
        ("jpg_rotate", []),
        ("jpg_rotate", ["left"]),
        ("jpg_rotate", ["up", "{jpg}"]),
        ("image_resize", ["50"]),
        ("image_resize", ["0", "{jpg}"]),
        ("image_resize", ["100", "{jpg}"]),
        ("image_resize", ["half", "{jpg}"]),
        ("pdf_password", []),
        ("pdf_password", ["--remove"]),
        ("pdf_merge", ["{pdf}"]),
        ("image_to_jpg", []),
    ],
)
def test_wrong_arguments(tmp_path, run_helper, make_jpg, name, args):
    jpg = make_jpg(tmp_path / "a.jpg")
    original = jpg.read_bytes()
    args = [a.format(jpg=jpg, pdf=tmp_path / "a.pdf") for a in args]

    result = run_helper(name, *args)

    assert result.returncode == 2, result.stderr
    assert "Usage: " in result.stderr
    assert jpg.read_bytes() == original
    assert not list(tmp_path.glob("originals_*"))


@pytest.mark.parametrize("language", ["pl", "de"])
def test_messages_are_translated(run_helper, catalog, language):
    result = run_helper("jpg_rotate", language=language)

    usage = catalog(language).gettext("Usage: {prog} left|right|180 file.jpg [...]")
    assert usage != "Usage: {prog} left|right|180 file.jpg [...]"
    assert result.stderr.strip() == usage.format(prog="nautilus_tools_jpg_rotate.py")
