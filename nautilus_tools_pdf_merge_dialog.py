#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# GTK4 window that merges several PDF files into one. Merging: pikepdf.

import gettext
import os
import re
import sys
import threading

import pikepdf

_t = gettext.translation(
    "nautilus_tools", os.path.expanduser("~/.local/share/locale"), fallback=True
)
_ = _t.gettext


class EncryptedError(Exception):
    pass


def natural_key(path):
    """Sorting as in the file manager: 'scan 2' before 'scan 10'."""
    name = os.path.basename(path).casefold()
    return [
        (1, int(t)) if t.isdigit() else (0, t)
        for t in re.split(r"(\d+)", name)
    ]


def default_output_name(first, directory):
    """Default name: 'report (merged).pdf', never overwriting."""
    base = os.path.splitext(os.path.basename(first))[0]
    candidate = _("{base} (merged).pdf").format(base=base)
    n = 2
    while os.path.exists(os.path.join(directory, candidate)):
        candidate = _("{base} (merged {n}).pdf").format(base=base, n=n)
        n += 1
    return candidate


def merge_pdfs(sources, dst):
    """Joins the pages of the PDF files in the given order and saves to dst.
    Raises FileExistsError instead of overwriting an existing dst."""
    opened = []
    out = pikepdf.new()
    try:
        for src in sources:
            try:
                pdf = pikepdf.open(src)
            except pikepdf.PasswordError as e:
                raise EncryptedError(src) from e
            opened.append(pdf)
            out.pages.extend(pdf.pages)

        # "x" creates the file only if it does not exist yet, so a file
        # appearing after the name was checked is not overwritten either.
        result = open(dst, "xb")
        try:
            with result:
                # The source files must stay open until the copied pages are saved.
                out.save(result)
        except BaseException:
            # No incomplete output file is left behind.
            os.unlink(dst)
            raise
    finally:
        out.close()
        for pdf in opened:
            pdf.close()


def main():
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gio, GLib, Gtk, Pango

    files = sorted((os.path.abspath(p) for p in sys.argv[1:]), key=natural_key)
    if len(files) < 2:
        print(_("Usage: {prog} file1.pdf file2.pdf [...]").format(prog=os.path.basename(sys.argv[0])), file=sys.stderr)
        return 2

    directory = os.path.dirname(files[0])

    class Window(Gtk.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, title=_("Merge PDF files"))
            self.set_default_size(480, -1)
            self.order = list(files)

            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            for side in ("top", "bottom", "start", "end"):
                getattr(box, f"set_margin_{side}")(18)
            self.set_child(box)

            title = Gtk.Label(
                label=_("Order of files ({count}):").format(count=len(files)), xalign=0
            )
            title.add_css_class("heading")
            box.append(title)

            self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
            self.listbox.add_css_class("boxed-list")
            scrolled = Gtk.ScrolledWindow(
                hscrollbar_policy=Gtk.PolicyType.NEVER,
                propagate_natural_height=True,
                max_content_height=360,
            )
            scrolled.set_child(self.listbox)
            box.append(scrolled)
            self.fill_list()

            name_box = Gtk.Box(spacing=12)
            name_box.append(Gtk.Label(label=_("Output file:")))
            self.name = Gtk.Entry(
                text=default_output_name(files[0], directory), hexpand=True
            )
            name_box.append(self.name)
            box.append(name_box)

            self.status = Gtk.Label(xalign=0, wrap=True)
            self.status.add_css_class("dim-label")
            box.append(self.status)

            buttons = Gtk.Box(spacing=8, halign=Gtk.Align.END)
            self.cancel_btn = Gtk.Button(label=_("Cancel"))
            self.ok_btn = Gtk.Button(label=_("Merge"))
            self.ok_btn.add_css_class("suggested-action")
            buttons.append(self.cancel_btn)
            buttons.append(self.ok_btn)
            box.append(buttons)

            self.cancel_btn.connect("clicked", lambda *_: self.close())
            self.ok_btn.connect("clicked", self.on_ok)
            self.name.connect("changed", self.validate)
            self.name.connect("activate", self.on_ok)
            self.set_default_widget(self.ok_btn)
            self.validate()

        def fill_list(self):
            while (child := self.listbox.get_first_child()) is not None:
                self.listbox.remove(child)

            last = len(self.order) - 1
            for i, path in enumerate(self.order):
                row = Gtk.Box(spacing=6)
                for side in ("top", "bottom", "start", "end"):
                    getattr(row, f"set_margin_{side}")(6)

                label = Gtk.Label(
                    label=f"{i + 1}. {os.path.basename(path)}",
                    xalign=0,
                    hexpand=True,
                    ellipsize=Pango.EllipsizeMode.END,
                    tooltip_text=path,
                )
                row.append(label)

                up = Gtk.Button(icon_name="go-up-symbolic", sensitive=i > 0)
                up.set_tooltip_text(_("Move up"))
                up.connect("clicked", self.move, i, -1)
                down = Gtk.Button(icon_name="go-down-symbolic", sensitive=i < last)
                down.set_tooltip_text(_("Move down"))
                down.connect("clicked", self.move, i, 1)
                for b in (up, down):
                    b.add_css_class("flat")
                    row.append(b)

                self.listbox.append(row)

        def move(self, _btn, index, step):
            j = index + step
            self.order[index], self.order[j] = self.order[j], self.order[index]
            self.fill_list()

        def output_path(self):
            name = self.name.get_text().strip()
            if name and not name.lower().endswith(".pdf"):
                name += ".pdf"
            return name, os.path.join(directory, name)

        def validate(self, *_args):
            name, path = self.output_path()
            if not name:
                msg, ok = _("Enter a name for the output file."), False
            elif "/" in name:
                msg, ok = _("The name cannot contain “/”."), False
            elif os.path.exists(path):
                msg, ok = _("File already exists: {name}").format(name=name), False
            else:
                msg, ok = "", True
            self.status.set_text(msg)
            self.ok_btn.set_sensitive(ok)

        def on_ok(self, *_args):
            self.validate()
            if not self.ok_btn.get_sensitive():
                return
            dst = self.output_path()[1]
            for w in (self.listbox, self.name, self.ok_btn, self.cancel_btn):
                w.set_sensitive(False)
            self.status.set_text(_("Merging…"))
            # Not a daemon thread: when the window is closed meanwhile, Python
            # waits for the current work to finish before exiting, so no
            # incomplete file is left behind.
            threading.Thread(target=self.worker, args=(list(self.order), dst)).start()

        def worker(self, sources, dst):
            try:
                merge_pdfs(sources, dst)
                msg = _("Saved: {name}").format(name=os.path.basename(dst))
            except EncryptedError as e:
                msg = _("Error: the file has a password: {name}").format(name=os.path.basename(str(e)))
            except FileExistsError:
                msg = _("File already exists: {name}").format(name=os.path.basename(dst))
            except Exception as e:  # noqa: BLE001
                msg = _("Error: {error}").format(error=e)
            GLib.idle_add(self.finish, msg)

        def finish(self, msg):
            self.status.set_text(msg)
            self.cancel_btn.set_label(_("Close"))
            self.cancel_btn.set_sensitive(True)
            self.set_default_widget(self.cancel_btn)
            self.cancel_btn.grab_focus()
            return False

    app = Gtk.Application(
        application_id="io.github.rmartyni.NautilusTools.PdfMerge",
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )
    app.connect("activate", lambda a: Window(a).present())
    return app.run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
