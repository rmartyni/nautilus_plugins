# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# Nautilus extension: "Rotate" submenu (left, right, 180°) in the context
# menu of JPG files. Works on several selected files at once.
# Requires nautilus-python 4 (Nautilus 43 or newer).

import gettext
import os

import gi

gi.require_version("Nautilus", "4.0")

from gi.repository import GObject, Gio, Nautilus  # noqa: E402

_t = gettext.translation(
    "nautilus_tools", os.path.expanduser("~/.local/share/locale"), fallback=True
)
_ = _t.gettext

HELPER = os.path.expanduser("~/.local/share/nautilus-jpg-rotate/nautilus_tools_jpg_rotate.py")
JPEG_MIME = "image/jpeg"


# N_ only marks text for translation (for xgettext); it is translated when
# the menu is built, by _(label) in get_file_items.
def N_(text):
    return text


ACTIONS = (
    ("left", N_("Rotate left")),
    ("right", N_("Rotate right")),
    ("180", N_("Rotate 180°")),
)


def _local_jpg_paths(files):
    paths = []
    for f in files:
        if f.is_directory() or f.get_uri_scheme() != "file":
            return []
        if f.get_mime_type() != JPEG_MIME:
            return []
        path = f.get_location().get_path()
        if not path:
            return []
        paths.append(path)
    return paths


class JpgRotateExtension(GObject.GObject, Nautilus.MenuProvider):
    def get_file_items(self, files):
        paths = _local_jpg_paths(files)
        if not paths:
            return []

        top = Nautilus.MenuItem(
            name="JpgRotateExtension::Rotate",
            label=_("Rotate"),
            tip=_("Rotate the selected JPG files and move the originals to originals_jpg_…"),
        )
        submenu = Nautilus.Menu()
        top.set_submenu(submenu)
        for direction, label in ACTIONS:
            item = Nautilus.MenuItem(
                name=f"JpgRotateExtension::Rotate_{direction}", label=_(label)
            )
            item.connect("activate", self._on_activate, direction, paths)
            submenu.append_item(item)
        return [top]

    def _on_activate(self, _item, direction, paths):
        Gio.Subprocess.new(
            ["python3", HELPER, direction, *paths], Gio.SubprocessFlags.NONE
        )
