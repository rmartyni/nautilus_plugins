# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# Nautilus extension: "Merge PDF files…" in the context menu
# when at least two PDF files are selected.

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
    "~/.local/share/nautilus-pdf-merge/nautilus_tools_pdf_merge_dialog.py"
)
PDF_MIME = "application/pdf"


def _local_pdf_paths(files):
    paths = []
    for f in files:
        if f.is_directory() or f.get_uri_scheme() != "file":
            return []
        if f.get_mime_type() != PDF_MIME:
            return []
        path = f.get_location().get_path()
        if not path:
            return []
        paths.append(path)
    return paths


class PdfMergeExtension(GObject.GObject, Nautilus.MenuProvider):
    def get_file_items(self, files):
        paths = _local_pdf_paths(files)
        if len(paths) < 2:
            return []

        item = Nautilus.MenuItem(
            name="PdfMergeExtension::Merge",
            label=_("Merge PDF files…"),
            tip=_("Merge the selected PDF files into one file"),
        )
        item.connect("activate", self._on_activate, paths)
        return [item]

    def _on_activate(self, _item, paths):
        Gio.Subprocess.new(["python3", HELPER, *paths], Gio.SubprocessFlags.NONE)
