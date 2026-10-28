# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# Nautilus extension: "Convert to JPG" in the context menu of PNG, BMP, GIF,
# TIFF and HEIC images. Works on several selected files at once.

import gettext
import os

import gi

gi.require_version("Nautilus", "4.0")

from gi.repository import GObject, Gio, Nautilus  # noqa: E402

_t = gettext.translation(
    "nautilus_tools", os.path.expanduser("~/.local/share/locale"), fallback=True
)
_ = _t.gettext

HELPER = os.path.expanduser(
    "~/.local/share/nautilus-image-to-jpg/nautilus_tools_image_to_jpg_dialog.py"
)
IMAGE_MIMES = {
    "image/png",
    "image/bmp",
    "image/x-bmp",
    "image/x-ms-bmp",
    "image/gif",
    "image/tiff",
    "image/heic",
    "image/heif",
}


def _local_image_paths(files):
    paths = []
    for f in files:
        if f.is_directory() or f.get_uri_scheme() != "file":
            return []
        if f.get_mime_type() not in IMAGE_MIMES:
            return []
        path = f.get_location().get_path()
        if not path:
            return []
        paths.append(path)
    return paths


class ImageToJpgExtension(GObject.GObject, Nautilus.MenuProvider):
    def get_file_items(self, files):
        paths = _local_image_paths(files)
        if not paths:
            return []

        item = Nautilus.MenuItem(
            name="ImageToJpgExtension::Convert",
            label=_("Convert to JPG"),
            tip=_("Save the selected images as JPG and move the originals to originals_jpg_…"),
        )
        item.connect("activate", self._on_activate, paths)
        return [item]

    def _on_activate(self, _item, paths):
        Gio.Subprocess.new(["python3", HELPER, *paths], Gio.SubprocessFlags.NONE)
