#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# Reduces images to a percentage of their size.

import gettext
import math
import os
import sys
import tempfile
import time

from PIL import Image, ImageOps, JpegImagePlugin

_t = gettext.translation(
    "nautilus_tools", os.path.expanduser("~/.local/share/locale"), fallback=True
)
_ = _t.gettext

Resampling = getattr(Image, "Resampling", Image)

# WebP, and JPEG whose compression settings cannot be read.
QUALITY = 85
GPS_IFD_TAG = 0x8825


def resize_image(src, percent):
    """Returns the reduced image and the options to save it with."""
    with Image.open(src) as img:
        # Phone photos with extra images inside (Ultra HDR, depth maps) open
        # as MPO; they are JPEG files and are saved as such.
        fmt = "JPEG" if img.format == "MPO" else img.format
        info = dict(img.info)
        # JPEG: the original's compression, so file size follows pixel count.
        qtables = getattr(img, "quantization", None)
        subsampling = JpegImagePlugin.get_sampling(img) if fmt == "JPEG" else -1
        # Phone photos: apply the EXIF orientation (the tag is removed).
        img = ImageOps.exif_transpose(img)
        exif = img.getexif()
        exif.pop(GPS_IFD_TAG, None)  # no location in images sent on
        # percent of the pixels: each side shrinks by the square root
        scale = math.sqrt(percent / 100)
        width, height = img.size
        size = (max(1, round(width * scale)), max(1, round(height * scale)))
        small = img.resize(size, Resampling.LANCZOS)

    options = {}
    if info.get("icc_profile"):
        options["icc_profile"] = info["icc_profile"]
    if fmt == "JPEG":
        if small.mode not in ("RGB", "L", "CMYK"):
            small = small.convert("RGB")
        if qtables:
            options["qtables"] = qtables
            if subsampling != -1:
                options["subsampling"] = subsampling
        else:
            options["quality"] = QUALITY
        options["optimize"] = True
        if info.get("progressive"):
            options["progressive"] = True
    elif fmt == "PNG":
        options["optimize"] = True
    elif fmt == "WEBP":
        options["quality"] = QUALITY
    elif fmt == "TIFF" and info.get("compression") not in (None, "raw"):
        # Without this a compressed TIFF would be saved uncompressed and grow.
        options["compression"] = info["compression"]
    if fmt in ("JPEG", "PNG", "WEBP") and len(exif):
        options["exif"] = exif.tobytes()
    return small, fmt, options


def resize_file(src, percent, originals_name):
    small, fmt, options = resize_image(src, percent)
    directory = os.path.dirname(src)

    # Result goes to a hidden temporary file first; the original is moved
    # only once the reduced image has been saved.
    fd, tmp = tempfile.mkstemp(
        prefix=".", suffix=os.path.splitext(src)[1], dir=directory
    )
    os.close(fd)
    try:
        small.save(tmp, fmt, **options)
        os.chmod(tmp, os.stat(src).st_mode & 0o777)

        originals = os.path.join(directory, originals_name)
        os.makedirs(originals, exist_ok=True)
        os.rename(src, os.path.join(originals, os.path.basename(src)))
    except BaseException:
        os.unlink(tmp)
        raise
    os.rename(tmp, src)


def show_errors(lines):
    import gi

    gi.require_version("Gtk", "4.0")
    from gi.repository import Gio, Gtk

    def on_activate(app):
        win = Gtk.ApplicationWindow(application=app, title=_("Reduce size"))
        win.set_default_size(420, -1)
        win.set_resizable(False)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(18)
        win.set_child(box)

        title = Gtk.Label(label=_("Not all images were reduced"), xalign=0)
        title.add_css_class("heading")
        box.append(title)
        box.append(Gtk.Label(label="\n".join(lines), xalign=0, wrap=True))

        close_btn = Gtk.Button(label=_("Close"), halign=Gtk.Align.END)
        close_btn.connect("clicked", lambda *_args: win.close())
        box.append(close_btn)
        win.set_default_widget(close_btn)
        win.present()

    app = Gtk.Application(
        application_id="io.github.rmartyni.NautilusTools.ImageResize",
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )
    app.connect("activate", on_activate)
    app.run([sys.argv[0]])


def main():
    try:
        percent = int(sys.argv[1])
    except (IndexError, ValueError):
        percent = 0
    if len(sys.argv) < 3 or not 1 <= percent <= 99:
        print(_("Usage: {prog} percent image [...]").format(prog=os.path.basename(sys.argv[0])), file=sys.stderr)
        return 2

    files = [os.path.abspath(p) for p in sys.argv[2:]]
    originals_name = time.strftime("originals_resize_%Y%m%d_%H%M%S")

    errors = []
    for directory in sorted({os.path.dirname(f) for f in files}):
        if os.path.exists(os.path.join(directory, originals_name)):
            errors.append(_("Folder already exists: {name}").format(name=originals_name))

    if not errors:
        for src in files:
            try:
                resize_file(src, percent, originals_name)
            except Exception as e:  # noqa: BLE001
                errors.append(_("Error: {name}: {error}").format(name=os.path.basename(src), error=e))

    if errors:
        show_errors(errors)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
