#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# GTK4 window showing the progress of converting images to JPG

import gettext
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from PIL import Image, ImageOps

_t = gettext.translation(
    "nautilus_tools", os.path.expanduser("~/.local/share/locale"), fallback=True
)
_ = _t.gettext

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIF_SUPPORT = True
except ImportError:
    HEIF_SUPPORT = False

QUALITY = 92
HEIF_EXTS = {".heic", ".heif"}
# libheif's command line decoder; newer libheif calls it heif-dec.
HEIF_TOOL = shutil.which("heif-dec") or shutil.which("heif-convert")


def output_path_for(src):
    return os.path.splitext(src)[0] + ".jpg"


def find_conflicts(sources, originals_name):
    """Problems that prevent starting the conversion (nothing gets overwritten)."""
    problems = []
    seen = {}
    for src in sources:
        dst = output_path_for(src)
        if os.path.exists(dst):
            problems.append(_("File already exists: {name}").format(name=os.path.basename(dst)))
        elif dst in seen:
            problems.append(
                _("Same output name for {first} and {second}: {output}").format(
                    first=os.path.basename(seen[dst]),
                    second=os.path.basename(src),
                    output=os.path.basename(dst),
                )
            )
        seen[dst] = src
    for directory in sorted({os.path.dirname(s) for s in sources}):
        if os.path.exists(os.path.join(directory, originals_name)):
            problems.append(_("Folder already exists: {name}").format(name=originals_name))
    return problems


def to_rgb(img):
    """RGB for saving as JPG; transparency becomes a white background."""
    if img.mode in ("I;16", "I;16B", "I;16L"):
        # 16-bit greyscale: without rescaling, convert("RGB") gives plain white.
        img = img.convert("I").point(lambda v: v / 256).convert("L")
    if img.mode in ("RGBA", "LA", "PA") or (
        img.mode == "P" and "transparency" in img.info
    ):
        rgba = img.convert("RGBA")
        rgb = Image.new("RGB", rgba.size, "white")
        rgb.paste(rgba, mask=rgba.getchannel("A"))
        return rgb
    return img.convert("RGB")


def convert_heif_with_tool(src, dst):
    """HEIC/HEIF without pillow-heif: converts with libheif's heif-dec /
    heif-convert. libheif applies the image orientation itself. A file with
    several images gives several JPGs; only the primary one is kept."""
    with tempfile.TemporaryDirectory(prefix=".heif-", dir=os.path.dirname(dst)) as tmpdir:
        out = os.path.join(tmpdir, "image.jpg")
        result = subprocess.run(
            [HEIF_TOOL, "-q", str(QUALITY), src, out],
            capture_output=True,
            text=True,
        )
        produced = sorted(f for f in os.listdir(tmpdir) if f.lower().endswith(".jpg"))
        if result.returncode != 0 or not produced:
            details = (result.stderr or result.stdout).strip()
            raise RuntimeError(_("HEIC conversion failed: {error}").format(error=details))
        main = out if os.path.exists(out) else os.path.join(tmpdir, produced[0])
        os.chmod(main, os.stat(src).st_mode & 0o777)
        os.replace(main, dst)


def convert_to_jpg(src, dst):
    """Saves the first frame of the image as JPG (with EXIF and colour profile)."""
    if os.path.splitext(src)[1].lower() in HEIF_EXTS and not HEIF_SUPPORT:
        if HEIF_TOOL:
            convert_heif_with_tool(src, dst)
            return
        raise RuntimeError(_("HEIC is not supported (install libheif-examples)"))

    with Image.open(src) as img:
        icc_profile = img.info.get("icc_profile")
        # Apply the EXIF orientation, so phone photos do not end up sideways.
        img = ImageOps.exif_transpose(img)
        exif = img.info.get("exif")
        rgb = to_rgb(img)

    options = {"quality": QUALITY}
    if exif:
        options["exif"] = exif
    if icc_profile:
        options["icc_profile"] = icc_profile

    # Write to a hidden temporary file, so that an error does not leave
    # an incomplete JPG.
    fd, tmp = tempfile.mkstemp(prefix=".", suffix=".jpg", dir=os.path.dirname(dst))
    os.close(fd)
    try:
        rgb.save(tmp, "JPEG", **options)
        os.chmod(tmp, os.stat(src).st_mode & 0o777)
    except BaseException:
        os.unlink(tmp)
        raise
    os.replace(tmp, dst)


def move_original(src, originals_name):
    directory = os.path.join(os.path.dirname(src), originals_name)
    os.makedirs(directory, exist_ok=True)
    os.rename(src, os.path.join(directory, os.path.basename(src)))


def main():
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gio, GLib, Gtk

    files = [os.path.abspath(p) for p in sys.argv[1:]]
    if not files:
        print(_("Usage: {prog} image [...]").format(prog=os.path.basename(sys.argv[0])), file=sys.stderr)
        return 2

    originals_name = time.strftime("originals_jpg_%Y%m%d_%H%M%S")

    class Window(Gtk.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, title=_("Convert to JPG"))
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

            self.progress = Gtk.ProgressBar(show_text=True)
            box.append(self.progress)

            self.status = Gtk.Label(xalign=0, wrap=True)
            self.status.add_css_class("dim-label")
            box.append(self.status)

            buttons = Gtk.Box(spacing=8, halign=Gtk.Align.END)
            self.close_btn = Gtk.Button(label=_("Close"), sensitive=False)
            buttons.append(self.close_btn)
            box.append(buttons)

            self.close_btn.connect("clicked", lambda *_: self.close())

            problems = find_conflicts(files, originals_name)
            if problems:
                self.progress.set_visible(False)
                self.finish([_("Nothing was converted.")] + problems)
            else:
                # Not a daemon thread: when the window is closed meanwhile, Python
                # waits for the current work to finish before exiting, so no
                # incomplete file is left behind.
                threading.Thread(target=self.worker).start()

        def worker(self):
            done, failed = [], []
            for i, src in enumerate(files):
                GLib.idle_add(self.update, i, src)
                try:
                    convert_to_jpg(src, output_path_for(src))
                except Exception as e:  # noqa: BLE001
                    failed.append((src, str(e)))
                    continue
                try:
                    move_original(src, originals_name)
                except OSError as e:
                    failed.append((src, _("the original was not moved: {error}").format(error=e)))
                    continue
                done.append(src)
            GLib.idle_add(self.work_finished, done, failed)

        def update(self, index, src):
            self.progress.set_fraction(index / len(files))
            self.progress.set_text(_("{done} of {total}").format(done=index + 1, total=len(files)))
            self.status.set_text(os.path.basename(src))
            return False

        def work_finished(self, done, failed):
            self.progress.set_fraction(1.0)
            self.progress.set_text(_("{done} of {total}").format(done=len(done), total=len(files)))
            lines = []
            if len(done) == 1:
                lines.append(_("Saved: {name}").format(name=os.path.basename(output_path_for(done[0]))))
            elif done:
                lines.append(_("Files converted: {count}").format(count=len(done)))
            if done:
                lines.append(_("Originals: {name}/").format(name=originals_name))
            for src, err in failed:
                lines.append(_("Error: {name}: {error}").format(name=os.path.basename(src), error=err))
            self.finish(lines)
            return False

        def finish(self, lines):
            self.status.set_text("\n".join(lines))
            self.close_btn.set_sensitive(True)
            self.set_default_widget(self.close_btn)
            self.close_btn.grab_focus()

    app = Gtk.Application(
        application_id="io.github.rmartyni.NautilusTools.ImageToJpg",
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )
    app.connect("activate", lambda a: Window(a).present())
    return app.run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
