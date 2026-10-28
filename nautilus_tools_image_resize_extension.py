# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# Nautilus extension: "Reduce size" submenu (75 %, 50 %, 40 %, 30 %) in the
# context menu of images. Works on several selected files at once.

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
    "~/.local/share/nautilus-image-resize/nautilus_tools_image_resize.py"
)

IMAGE_MIMES = {
    "image/jpeg",
    "image/png",
    "image/bmp",
    "image/x-bmp",
    "image/x-ms-bmp",
    "image/tiff",
    "image/webp",
}
PERCENTS = (75, 50, 40, 30)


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


class ImageResizeExtension(GObject.GObject, Nautilus.MenuProvider):
    def get_file_items(self, files):
        paths = _local_image_paths(files)
        if not paths:
            return []

        top = Nautilus.MenuItem(
            name="ImageResizeExtension::Resize",
            label=_("Reduce size"),
            tip=_("Reduce the selected images and move the originals to originals_resize_…"),
        )
        submenu = Nautilus.Menu()
        top.set_submenu(submenu)
        for percent in PERCENTS:
            item = Nautilus.MenuItem(
                name=f"ImageResizeExtension::Resize_{percent}",
                label=_("{percent}% of the original size").format(percent=percent),
            )
            item.connect("activate", self._on_activate, percent, paths)
            submenu.append_item(item)
        return [top]

    def _on_activate(self, _item, percent, paths):
        Gio.Subprocess.new(
            ["python3", HELPER, str(percent), *paths], Gio.SubprocessFlags.NONE
        )
