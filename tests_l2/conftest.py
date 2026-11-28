# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# L2 (integration) tests: install.sh, the installed helpers run as separate
# processes, translations and the real Nautilus API.

import gettext
import os
import pathlib
import subprocess
import types

import pytest
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
NAMES = ["pdf_password", "pdf_merge", "image_to_jpg", "jpg_rotate", "image_resize"]
EXTENSION_DIR = pathlib.Path(".local/share/nautilus-python/extensions")
LOCALE_DIR = pathlib.Path(".local/share/locale")
HELPERS = {
    "pdf_password": ".local/share/nautilus-pdf-password/nautilus_tools_pdf_password_dialog.py",
    "pdf_merge": ".local/share/nautilus-pdf-merge/nautilus_tools_pdf_merge_dialog.py",
    "image_to_jpg": ".local/share/nautilus-image-to-jpg/nautilus_tools_image_to_jpg_dialog.py",
    "jpg_rotate": ".local/share/nautilus-jpg-rotate/nautilus_tools_jpg_rotate.py",
    "image_resize": ".local/share/nautilus-image-resize/nautilus_tools_image_resize.py",
}
LANGUAGES = sorted(p.stem for p in ROOT.glob("po/*.po"))
RED = (220, 20, 20)
BLUE = (20, 20, 220)


def environment(home, language="C"):
    return dict(os.environ, HOME=str(home), LANGUAGE=language)


def install(home, *args):
    return subprocess.run(
        [str(ROOT / "install.sh"), *args],
        env=environment(home), capture_output=True, text=True, timeout=120,
    )


@pytest.fixture(scope="session")
def home(tmp_path_factory):
    """A home folder with the extensions installed by install.sh."""
    home = tmp_path_factory.mktemp("home")
    result = install(home)
    assert result.returncode == 0, result.stdout + result.stderr
    return home


@pytest.fixture
def run_helper(home):
    """Runs an installed helper the way the extensions start it."""

    def run(name, *args, language="C"):
        return subprocess.run(
            ["python3", str(home / HELPERS[name]), *map(str, args)],
            env=environment(home, language), capture_output=True, text=True, timeout=120,
        )

    return run


@pytest.fixture
def catalog(home):
    """The installed translation for a language."""
    return lambda language: gettext.translation(
        "nautilus_tools", str(home / LOCALE_DIR), languages=[language]
    )


@pytest.fixture
def make_jpg():
    """A JPG with the left half red and the right half blue."""

    def make(path, size=(64, 32)):
        width, height = size
        img = Image.new("RGB", size, BLUE)
        img.paste(RED, (0, 0, width // 2, height))
        img.save(path, "JPEG", quality=95)
        return pathlib.Path(path)

    return make


@pytest.fixture
def red_side():
    """The side of the image ("left", "right", "top", "bottom") that is red."""

    def find(path):
        with Image.open(path) as img:
            img = img.convert("RGB")
            w, h = img.size
            points = {
                "left": (w // 4, h // 2), "right": (3 * w // 4, h // 2),
                "top": (w // 2, h // 4), "bottom": (w // 2, 3 * h // 4),
            }
            red = [side for side, xy in points.items() if img.getpixel(xy)[0] > img.getpixel(xy)[2]]
            assert len(red) == 1, red
            return red[0]

    return find


class FakeFile:
    """Stands in for a Nautilus.FileInfo, which only Nautilus can create."""

    def __init__(self, path, mime):
        self.path = str(path)
        self.mime = mime

    def is_directory(self):
        return False

    def get_uri_scheme(self):
        return "file"

    def get_mime_type(self):
        return self.mime

    def get_location(self):
        return types.SimpleNamespace(get_path=lambda: self.path)


@pytest.fixture
def file_info():
    return FakeFile
