# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# The extensions with the real Nautilus API (gir1.2-nautilus-4.0) instead of
# the fake one in the L1 tests. Nautilus itself does not run; the selected
# files are FakeFile objects, since only Nautilus can create FileInfo.

import importlib.util
import os
import time

import pytest
from PIL import Image

from conftest import EXTENSION_DIR, NAMES

gi = pytest.importorskip("gi")
try:
    gi.require_version("Nautilus", "4.0")
    from gi.repository import Nautilus
except (ValueError, ImportError):
    pytest.skip("Nautilus 4.0 introspection data is not installed", allow_module_level=True)

MIMES = {
    "pdf_password": "application/pdf",
    "pdf_merge": "application/pdf",
    "image_to_jpg": "image/png",
    "jpg_rotate": "image/jpeg",
    "image_resize": "image/jpeg",
}

_loaded = {}


@pytest.fixture
def extension(home):
    """The installed extension, loaded the way nautilus-python loads it:
    HOME and LANGUAGE are read on import (helper path, translation)."""

    def load(name, language="C"):
        key = (name, language)
        if key not in _loaded:
            saved = {k: os.environ.get(k) for k in ("HOME", "LANGUAGE")}
            os.environ.update(HOME=str(home), LANGUAGE=language)
            try:
                path = home / EXTENSION_DIR / f"nautilus_tools_{name}_extension.py"
                spec = importlib.util.spec_from_file_location(f"l2_{name}_{language}", path)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
            finally:
                for k, v in saved.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
            cls = next(
                obj for obj in vars(module).values()
                if isinstance(obj, type) and issubclass(obj, Nautilus.MenuProvider)
                and obj is not Nautilus.MenuProvider
            )
            _loaded[key] = (module, cls())
        return _loaded[key]

    return load


def selection(file_info, tmp_path, name, count=2):
    return [file_info(tmp_path / f"f{i}", MIMES[name]) for i in range(count)]


def labels(items):
    return [item.props.label for item in items]


@pytest.mark.parametrize("name", NAMES)
def test_menu_items_are_real_nautilus_objects(extension, file_info, tmp_path, name):
    _module, provider = extension(name)

    items = provider.get_file_items(selection(file_info, tmp_path, name))

    assert len(items) == (2 if name == "pdf_password" else 1)
    for item in items:
        assert isinstance(item, Nautilus.MenuItem)
        assert item.props.label


@pytest.mark.parametrize("name", NAMES)
def test_helper_path_points_to_installed_helper(extension, home, name):
    module, _provider = extension(name)
    assert os.path.isfile(module.HELPER)
    assert module.HELPER.startswith(str(home))


@pytest.mark.parametrize(
    "name, entries",
    [
        ("jpg_rotate", ["Rotate left", "Rotate right", "Rotate 180°"]),
        ("image_resize", [f"{p}% of the original size" for p in (75, 50, 40, 30)]),
    ],
)
def test_submenus(extension, file_info, tmp_path, name, entries):
    _module, provider = extension(name)
    [top] = provider.get_file_items(selection(file_info, tmp_path, name))
    assert labels(top.props.menu.get_items()) == entries


@pytest.mark.parametrize("language", ["pl", "de"])
def test_menu_is_translated(extension, file_info, tmp_path, catalog, language):
    _module, provider = extension("jpg_rotate", language)
    [top] = provider.get_file_items(selection(file_info, tmp_path, "jpg_rotate"))
    translation = catalog(language)
    assert top.props.label == translation.gettext("Rotate") != "Rotate"
    assert labels(top.props.menu.get_items())[0] == translation.gettext("Rotate left")


def test_menu_entry_rotates_the_photo(extension, file_info, tmp_path, make_jpg, red_side):
    # The whole path: menu entry → Gio.Subprocess → installed helper → file.
    photo = make_jpg(tmp_path / "photo.jpg")
    _module, provider = extension("jpg_rotate")
    [top] = provider.get_file_items([file_info(photo, "image/jpeg")])
    right = next(i for i in top.props.menu.get_items() if i.props.label == "Rotate right")

    right.activate()

    deadline = time.monotonic() + 30
    while not (list(tmp_path.glob("originals_jpg_*/photo.jpg")) and photo.exists()):
        assert time.monotonic() < deadline, "the helper did not finish in 30 s"
        time.sleep(0.1)
    with Image.open(photo) as img:
        assert img.size == (32, 64)
    assert red_side(photo) == "top"
