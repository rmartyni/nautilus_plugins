# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# Shared fixtures for the L1 (unit) tests: generated test files and a fake
# gi module, so neither Nautilus nor GTK is needed.

import importlib.util
import os
import pathlib
import sys
import types

# The modules pick their translation on import; English for the tests.
os.environ["LANGUAGE"] = "C"

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pikepdf  # noqa: E402
import pytest  # noqa: E402
from PIL import Image  # noqa: E402

ORIENTATION = 0x0112
RED = (220, 20, 20)
BLUE = (20, 20, 220)


@pytest.fixture
def make_pdf():
    """Creates a PDF with blank pages of the given width (used to tell the
    files apart after merging)."""

    def make(path, pages=1, width=200, encryption=None):
        pdf = pikepdf.new()
        for _ in range(pages):
            pdf.add_blank_page(page_size=(width, 300))
        if encryption is None:
            pdf.save(path)
        else:
            pdf.save(path, encryption=encryption)
        pdf.close()
        return pathlib.Path(path)

    return make


@pytest.fixture
def make_jpg():
    """Creates a JPG whose left half is red and right half blue, so the
    direction of a rotation can be checked. 64 x 32 fits the JPEG block size,
    which lossless jpegtran rotation needs."""

    def make(path, size=(64, 32), orientation=None, tags=None):
        width, height = size
        img = Image.new("RGB", size, BLUE)
        img.paste(RED, (0, 0, width // 2, height))
        exif = Image.Exif()
        if orientation:
            exif[ORIENTATION] = orientation
        for tag, value in (tags or {}).items():
            exif[tag] = value
        options = {"quality": 95}
        if len(exif):
            options["exif"] = exif.tobytes()
        img.save(path, "JPEG", **options)
        return pathlib.Path(path)

    return make


@pytest.fixture
def sides():
    """Colour ("red" or "blue") in the middle of each side of an image."""

    def colour(img, x, y):
        r, _g, b = img.getpixel((x, y))[:3]
        return "red" if r > b else "blue"

    def read(path):
        with Image.open(path) as img:
            img = img.convert("RGB")
            w, h = img.size
            return {
                "left": colour(img, w // 4, h // 2),
                "right": colour(img, 3 * w // 4, h // 2),
                "top": colour(img, w // 2, h // 4),
                "bottom": colour(img, w // 2, 3 * h // 4),
            }

    return read


@pytest.fixture
def hidden_files():
    """Hidden files left in a folder (temporary files that were not removed)."""
    return lambda folder: sorted(p.name for p in pathlib.Path(folder).iterdir() if p.name.startswith("."))


# --- Fake Nautilus API for the extension modules -------------------------


class FakeMenuItem:
    def __init__(self, name, label, tip=None):
        self.name = name
        self.label = label
        self.tip = tip
        self.submenu = None
        self.handlers = []

    def connect(self, signal, callback, *args):
        self.handlers.append((signal, callback, args))

    def set_submenu(self, menu):
        self.submenu = menu

    def activate(self):
        for signal, callback, args in self.handlers:
            if signal == "activate":
                callback(self, *args)


class FakeMenu:
    def __init__(self):
        self.items = []

    def append_item(self, item):
        self.items.append(item)


class FakeFile:
    """Stands in for a Nautilus.FileInfo."""

    def __init__(self, path, mime, directory=False, scheme="file"):
        self.path = path
        self.mime = mime
        self.directory = directory
        self.scheme = scheme

    def is_directory(self):
        return self.directory

    def get_uri_scheme(self):
        return self.scheme

    def get_mime_type(self):
        return self.mime

    def get_location(self):
        return types.SimpleNamespace(get_path=lambda: self.path)


@pytest.fixture
def started(monkeypatch):
    """Installs a fake gi module and returns the list of command lines the
    extensions start with Gio.Subprocess."""
    commands = []

    class MenuProvider:
        pass

    class GObjectBase:
        pass

    repository = types.ModuleType("gi.repository")
    repository.GObject = types.SimpleNamespace(GObject=GObjectBase)
    repository.Gio = types.SimpleNamespace(
        Subprocess=types.SimpleNamespace(new=lambda argv, flags: commands.append(list(argv))),
        SubprocessFlags=types.SimpleNamespace(NONE=0),
    )
    repository.Nautilus = types.SimpleNamespace(
        MenuProvider=MenuProvider, MenuItem=FakeMenuItem, Menu=FakeMenu
    )
    gi = types.ModuleType("gi")
    gi.require_version = lambda namespace, version: None
    gi.repository = repository
    monkeypatch.setitem(sys.modules, "gi", gi)
    monkeypatch.setitem(sys.modules, "gi.repository", repository)
    return commands


@pytest.fixture
def extension(started):
    """Loads nautilus_tools_<name>_extension.py with the fake gi module and
    returns an instance of its menu provider."""

    def load(name):
        path = ROOT / f"nautilus_tools_{name}_extension.py"
        spec = importlib.util.spec_from_file_location(f"ext_{name}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        provider = sys.modules["gi.repository"].Nautilus.MenuProvider
        cls = next(
            obj for obj in vars(module).values()
            if isinstance(obj, type) and issubclass(obj, provider) and obj is not provider
        )
        return module, cls()

    return load


@pytest.fixture
def file_info():
    return FakeFile
