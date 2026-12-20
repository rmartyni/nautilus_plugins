#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# GTK4 window that sets a password on PDF files, or with --remove takes it
# off. Encryption: pikepdf, AES-256.

import gettext
import os
import sys
import threading

import pikepdf

_t = gettext.translation(
    "nautilus_tools", os.path.expanduser("~/.local/share/locale"), fallback=True
)
_ = _t.gettext


ENCRYPTED_SUFFIX = "_encr"
DECRYPTED_SUFFIX = "_decr"


class AlreadyEncryptedError(Exception):
    pass


class NotEncryptedError(Exception):
    pass


class WrongPasswordError(Exception):
    pass


def output_paths_for(src, suffix=ENCRYPTED_SUFFIX):
    """Names for the new copy next to the original: 'report_encr.pdf',
    then 'report_encr_2.pdf', 'report_encr_3.pdf', ..."""
    base, ext = os.path.splitext(src)
    yield f"{base}{suffix}{ext}"
    n = 2
    while True:
        yield f"{base}{suffix}_{n}{ext}"
        n += 1


def planned_output_path(src, suffix=ENCRYPTED_SUFFIX):
    """The name the new copy will most likely get: the first one that does
    not exist yet. Shown before saving; save_new_copy() checks again."""
    for dst in output_paths_for(src, suffix):
        if not os.path.exists(dst):
            return dst


def save_new_copy(pdf, src, suffix, **save_options):
    """Saves pdf next to src under the first free name and returns it.
    Neither the original nor any existing file is ever overwritten."""
    for dst in output_paths_for(src, suffix):
        # "x" creates the file only if it does not exist yet, so a file
        # appearing in the meantime is not overwritten either.
        try:
            out = open(dst, "xb")
        except FileExistsError:
            continue
        try:
            with out:
                pdf.save(out, **save_options)
        except BaseException:
            os.unlink(dst)
            raise
        return dst


def encrypt_pdf(src, password):
    """Saves an encrypted copy of a PDF and returns its path.
    Neither the original nor any existing file is ever overwritten."""
    try:
        pdf = pikepdf.open(src)
    except pikepdf.PasswordError as e:
        raise AlreadyEncryptedError(src) from e

    with pdf:
        if pdf.is_encrypted:
            raise AlreadyEncryptedError(src)

        encryption = pikepdf.Encryption(owner=password, user=password, R=6)
        return save_new_copy(pdf, src, ENCRYPTED_SUFFIX, encryption=encryption)


def decrypt_pdf(src, password):
    """Saves a copy of a password protected PDF without the password and
    returns its path. Neither the original nor any existing file is ever
    overwritten."""
    try:
        pdf = pikepdf.open(src, password=password)
    except pikepdf.PasswordError as e:
        raise WrongPasswordError(src) from e

    with pdf:
        if not pdf.is_encrypted:
            raise NotEncryptedError(src)
        return save_new_copy(pdf, src, DECRYPTED_SUFFIX, encryption=False)


def main():
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gio, GLib, Gtk

    args = sys.argv[1:]
    remove = bool(args) and args[0] == "--remove"
    if remove:
        args = args[1:]
    files = [os.path.abspath(p) for p in args]
    if not files:
        print(_("Usage: {prog} [--remove] file.pdf [...]").format(prog=os.path.basename(sys.argv[0])), file=sys.stderr)
        return 2
    suffix = DECRYPTED_SUFFIX if remove else ENCRYPTED_SUFFIX

    MIN_LEN = 4

    class Window(Gtk.ApplicationWindow):
        def __init__(self, app):
            title = _("Remove password from PDF") if remove else _("Add password to PDF")
            super().__init__(application=app, title=title)
            self.set_default_size(420, -1)
            self.set_resizable(False)

            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            for side in ("top", "bottom", "start", "end"):
                getattr(box, f"set_margin_{side}")(18)
            self.set_child(box)

            if len(files) == 1:
                header = _("File: {name}").format(name=os.path.basename(files[0]))
            else:
                header = _("Files: {count}").format(count=len(files))
            title = Gtk.Label(label=header, xalign=0, wrap=True)
            title.add_css_class("heading")
            box.append(title)

            # Where the new copies go, so it is clear nothing is overwritten.
            box.append(Gtk.Label(label=self.output_info(), xalign=0, wrap=True))

            grid = Gtk.Grid(row_spacing=8, column_spacing=12)
            box.append(grid)

            # One field; the eye icon shows the password to check for typos.
            self.pw = Gtk.PasswordEntry(show_peek_icon=True, hexpand=True)
            grid.attach(Gtk.Label(label=_("Password:"), xalign=1), 0, 0, 1, 1)
            grid.attach(self.pw, 1, 0, 1, 1)

            self.status = Gtk.Label(xalign=0, wrap=True)
            self.status.add_css_class("dim-label")
            box.append(self.status)

            buttons = Gtk.Box(spacing=8, halign=Gtk.Align.END)
            self.cancel_btn = Gtk.Button(label=_("Cancel"))
            ok_label = _("Remove password") if remove else _("Protect")
            self.ok_btn = Gtk.Button(label=ok_label, sensitive=False)
            self.ok_btn.add_css_class("suggested-action")
            buttons.append(self.cancel_btn)
            buttons.append(self.ok_btn)
            box.append(buttons)

            self.cancel_btn.connect("clicked", lambda *_: self.close())
            self.ok_btn.connect("clicked", self.on_ok)
            self.pw.connect("changed", self.validate)
            self.pw.connect("activate", self.on_ok)
            self.set_default_widget(self.ok_btn)
            self.pw.grab_focus()

        def output_info(self):
            MAX_LISTED = 5
            name = os.path.basename
            if len(files) == 1:
                planned = name(planned_output_path(files[0], suffix))
                if remove:
                    first = _("Copy without password: {name}").format(name=planned)
                else:
                    first = _("Encrypted copy: {name}").format(name=planned)
                lines = [first, _("The original file is not changed.")]
            else:
                lines = [_("Copies without password:") if remove else _("Encrypted copies:")]
                for src in files[:MAX_LISTED]:
                    lines.append(f"{name(src)} → {name(planned_output_path(src, suffix))}")
                if len(files) > MAX_LISTED:
                    lines.append(_("… and {count} more").format(count=len(files) - MAX_LISTED))
                lines.append(_("The original files are not changed."))
            return "\n".join(lines)

        def validate(self, *_args):
            password = self.pw.get_text()
            if not password:
                msg, ok = "", False
            elif remove:
                # Any password the file was protected with, however short.
                msg, ok = "", True
            elif len(password) < MIN_LEN:
                msg, ok = _("The password must be at least {n} characters long.").format(n=MIN_LEN), False
            else:
                msg, ok = "", True
            self.status.set_text(msg)
            self.ok_btn.set_sensitive(ok)

        def on_ok(self, *_args):
            if not self.ok_btn.get_sensitive():
                return
            password = self.pw.get_text()
            for w in (self.pw, self.ok_btn, self.cancel_btn):
                w.set_sensitive(False)
            self.status.set_text(_("Removing password…") if remove else _("Encrypting…"))
            # Not a daemon thread: when the window is closed meanwhile, Python
            # waits for the current work to finish before exiting, so no
            # incomplete file is left behind.
            threading.Thread(target=self.worker, args=(password,)).start()

        def worker(self, password):
            done, skipped, wrong, failed = [], [], [], []
            for src in files:
                try:
                    if remove:
                        done.append(decrypt_pdf(src, password))
                    else:
                        done.append(encrypt_pdf(src, password))
                except (AlreadyEncryptedError, NotEncryptedError):
                    skipped.append(src)
                except WrongPasswordError:
                    wrong.append(src)
                except Exception as e:  # noqa: BLE001
                    failed.append((src, str(e)))
            GLib.idle_add(self.finish, done, skipped, wrong, failed)

        def finish(self, done, skipped, wrong, failed):
            lines = []
            if done:
                if len(done) == 1:
                    lines.append(_("Saved: {name}").format(name=os.path.basename(done[0])))
                elif remove:
                    lines.append(_("Passwords removed: {count}").format(count=len(done)))
                else:
                    lines.append(_("Files protected: {count}").format(count=len(done)))
            for s in skipped:
                if remove:
                    msg = _("Skipped (has no password): {name}")
                else:
                    msg = _("Skipped (already has a password): {name}")
                lines.append(msg.format(name=os.path.basename(s)))
            for s in wrong:
                lines.append(_("Wrong password: {name}").format(name=os.path.basename(s)))
            for s, err in failed:
                lines.append(_("Error: {name}: {error}").format(name=os.path.basename(s), error=err))
            self.status.set_text("\n".join(lines))
            self.cancel_btn.set_label(_("Close"))
            self.cancel_btn.set_sensitive(True)
            self.set_default_widget(self.cancel_btn)
            self.cancel_btn.grab_focus()
            return False

    app = Gtk.Application(
        application_id="io.github.rmartyni.NautilusTools.PdfPassword",
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )
    app.connect("activate", lambda a: Window(a).present())
    return app.run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
