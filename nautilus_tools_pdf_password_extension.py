# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# Nautilus extension: "Add password to PDF…" and "Remove password from PDF…"
# in the context menu of PDF files.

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
    "~/.local/share/nautilus-pdf-password/nautilus_tools_pdf_password_dialog.py"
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


class PdfPasswordExtension(GObject.GObject, Nautilus.MenuProvider):
    def get_file_items(self, files):
        paths = _local_pdf_paths(files)
        if not paths:
            return []

        label = _("Add password to PDF…") if len(paths) == 1 else _("Add password to PDF files…")
        item = Nautilus.MenuItem(
            name="PdfPasswordExtension::AddPassword",
            label=label,
            tip=_("Protect the selected PDF files with a password (AES-256)"),
        )
        item.connect("activate", self._on_activate, [], paths)

        if len(paths) == 1:
            label = _("Remove password from PDF…")
        else:
            label = _("Remove password from PDF files…")
        remove_item = Nautilus.MenuItem(
            name="PdfPasswordExtension::RemovePassword",
            label=label,
            tip=_("Save copies of the selected PDF files without the password"),
        )
        remove_item.connect("activate", self._on_activate, ["--remove"], paths)
        return [item, remove_item]

    def _on_activate(self, _item, options, paths):
        Gio.Subprocess.new(["python3", HELPER, *options, *paths], Gio.SubprocessFlags.NONE)
