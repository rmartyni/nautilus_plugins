# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# The Nautilus extensions with a fake Nautilus API (see conftest.py): when
# the menu entries appear and which helper they start.

import os

import pytest

# Extension name, a MIME type it accepts, a MIME type it does not accept,
# and the number of files it needs at least.
EXTENSIONS = [
    ("pdf_password", "application/pdf", "image/png", 1),
    ("pdf_merge", "application/pdf", "image/png", 2),
    ("image_to_jpg", "image/png", "image/jpeg", 1),
    ("jpg_rotate", "image/jpeg", "image/png", 1),
    ("image_resize", "image/jpeg", "image/gif", 1),
]
# Top-level menu entries; the others have one.
MENU_ENTRIES = {"pdf_password": 2}


def files(file_info, mime, count=2, **kwargs):
    return [file_info(f"/home/u/f{i}", mime, **kwargs) for i in range(count)]


def leaf_items(items):
    """The menu entries that start something (submenu entries included)."""
    for item in items:
        if item.submenu:
            yield from item.submenu.items
        else:
            yield item


@pytest.mark.parametrize("name, mime, _other, minimum", EXTENSIONS)
def test_menu_for_accepted_files(extension, file_info, name, mime, _other, minimum):
    _module, provider = extension(name)
    items = provider.get_file_items(files(file_info, mime, count=minimum))
    assert len(items) == MENU_ENTRIES.get(name, 1)


@pytest.mark.parametrize("name, mime, other, minimum", EXTENSIONS)
def test_no_menu_when_one_file_does_not_fit(extension, file_info, name, mime, other, minimum):
    _module, provider = extension(name)
    selection = files(file_info, mime, count=minimum) + [file_info("/home/u/x", other)]
    assert provider.get_file_items(selection) == []


@pytest.mark.parametrize("name, mime, _other, minimum", EXTENSIONS)
def test_no_menu_for_folders(extension, file_info, name, mime, _other, minimum):
    _module, provider = extension(name)
    assert provider.get_file_items(files(file_info, mime, count=minimum, directory=True)) == []


@pytest.mark.parametrize("name, mime, _other, minimum", EXTENSIONS)
def test_no_menu_for_remote_files(extension, file_info, name, mime, _other, minimum):
    _module, provider = extension(name)
    assert provider.get_file_items(files(file_info, mime, count=minimum, scheme="sftp")) == []


@pytest.mark.parametrize("name, mime, _other, minimum", EXTENSIONS)
def test_menu_starts_installed_helper(extension, file_info, started, name, mime, _other, minimum):
    module, provider = extension(name)
    selection = files(file_info, mime, count=minimum)

    for item in leaf_items(provider.get_file_items(selection)):
        item.activate()

    assert started
    for command in started:
        assert command[:2] == ["python3", module.HELPER]
        assert command[-minimum:] == [f.path for f in selection]
    assert module.HELPER.startswith(os.path.expanduser("~/.local/share/"))


def test_merge_needs_two_files(extension, file_info):
    _module, provider = extension("pdf_merge")
    assert provider.get_file_items(files(file_info, "application/pdf", count=1)) == []


def test_password_label_for_one_and_several_files(extension, file_info):
    _module, provider = extension("pdf_password")
    one = provider.get_file_items(files(file_info, "application/pdf", count=1))
    several = provider.get_file_items(files(file_info, "application/pdf", count=3))
    assert [item.label for item in one] == ["Add password to PDF…", "Remove password from PDF…"]
    assert [item.label for item in several] == [
        "Add password to PDF files…",
        "Remove password from PDF files…",
    ]


def test_password_add_and_remove_start_helper(extension, file_info, started):
    _module, provider = extension("pdf_password")
    add, remove = provider.get_file_items(files(file_info, "application/pdf"))

    add.activate()
    remove.activate()

    assert [command[2:] for command in started] == [
        ["/home/u/f0", "/home/u/f1"],
        ["--remove", "/home/u/f0", "/home/u/f1"],
    ]


@pytest.mark.parametrize("mime", ["image/png", "image/bmp", "image/gif", "image/tiff", "image/heic", "image/heif"])
def test_convert_to_jpg_accepts(extension, file_info, mime):
    _module, provider = extension("image_to_jpg")
    assert provider.get_file_items(files(file_info, mime, count=1))


def test_rotate_submenu(extension, file_info, started):
    _module, provider = extension("jpg_rotate")
    selection = files(file_info, "image/jpeg")
    [top] = provider.get_file_items(selection)

    assert [item.label for item in top.submenu.items] == ["Rotate left", "Rotate right", "Rotate 180°"]
    top.submenu.items[0].activate()
    assert started[0][2:] == ["left", "/home/u/f0", "/home/u/f1"]


def test_resize_submenu(extension, file_info, started):
    _module, provider = extension("image_resize")
    selection = files(file_info, "image/png", count=1)
    [top] = provider.get_file_items(selection)

    assert [item.label for item in top.submenu.items] == [
        "75% of the original size",
        "50% of the original size",
        "40% of the original size",
        "30% of the original size",
    ]
    top.submenu.items[1].activate()
    assert started[0][2:] == ["50", "/home/u/f0"]
