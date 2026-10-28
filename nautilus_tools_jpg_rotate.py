#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# Rotates JPG files left, right or by 180°. Originals are moved to
# originals_jpg_YYYYMMDD_HHMMSS/ next to the rotated files.
# Lossless with jpegtran where possible, otherwise with Pillow.

import gettext
import os
import shutil
import subprocess
import sys
import tempfile
import time

from PIL import Image, ImageOps, JpegImagePlugin

_t = gettext.translation(
    "nautilus_tools", os.path.expanduser("~/.local/share/locale"), fallback=True
)
_ = _t.gettext

# Pillow < 9.1 has no Image.Transpose; the constants are directly in Image.
Transpose = getattr(Image, "Transpose", Image)

ORIENTATION_TAG = 0x0112
# Fallback only, when the original's compression settings cannot be read.
QUALITY = 95
JPEGTRAN = shutil.which("jpegtran")

ROTATIONS = {
    "left": ("270", Transpose.ROTATE_90),
    "right": ("90", Transpose.ROTATE_270),
    "180": ("180", Transpose.ROTATE_180),
}


# jpegtran options that turn a photo upright for each EXIF orientation value
# (1 = already upright).
ORIENTATION_FIX = {
    2: ["-flip", "horizontal"],
    3: ["-rotate", "180"],
    4: ["-flip", "vertical"],
    5: ["-transpose"],
    6: ["-rotate", "90"],
    7: ["-transverse"],
    8: ["-rotate", "270"],
}


def read_orientation(src):
    with Image.open(src) as img:
        return img.getexif().get(ORIENTATION_TAG, 1)


def run_jpegtran(options, src, dst):
    """Lossless jpegtran transform with all metadata copied. False when
    -perfect refuses (image size is not a multiple of the JPEG block size)."""
    result = subprocess.run(
        [JPEGTRAN, "-copy", "all", "-perfect", *options, "-outfile", dst, src],
        capture_output=True,
    )
    return result.returncode == 0


def reset_orientation_tag(path):
    """Sets the EXIF orientation of a JPEG file to 1 (upright) in place,
    without re-encoding the image. False if the EXIF data cannot be read."""
    with open(path, "r+b") as f:
        data = f.read()
        if data[:2] != b"\xff\xd8":
            return False
        pos = 2
        while pos + 4 <= len(data) and data[pos] == 0xFF:
            marker = data[pos + 1]
            if marker == 0xDA:  # start of image data: no EXIF before it
                return True
            length = int.from_bytes(data[pos + 2:pos + 4], "big")
            segment = pos + 4
            if marker == 0xE1 and data[segment:segment + 6] == b"Exif\0\0":
                tiff = segment + 6
                order = {b"II": "little", b"MM": "big"}.get(data[tiff:tiff + 2])
                if order is None:
                    return False
                ifd0 = tiff + int.from_bytes(data[tiff + 4:tiff + 8], order)
                count = int.from_bytes(data[ifd0:ifd0 + 2], order)
                for i in range(count):
                    entry = ifd0 + 2 + 12 * i
                    if int.from_bytes(data[entry:entry + 2], order) == ORIENTATION_TAG:
                        f.seek(entry + 8)  # SHORT value, stored in the entry itself
                        f.write((1).to_bytes(2, order))
                        return True
                return True  # EXIF without an orientation tag
            pos = segment + length - 2
        return False


def rotate_lossless(src, dst, angle, orientation):
    """Lossless rotation with jpegtran. A photo with an EXIF orientation tag is
    first turned upright the way viewers show it, then rotated, and the tag is
    reset, so viewers do not rotate it again. False when jpegtran is missing
    or any step fails; the caller then falls back to Pillow."""
    if not JPEGTRAN:
        return False
    if orientation not in ORIENTATION_FIX:
        return run_jpegtran(["-rotate", angle], src, dst)

    fd, upright = tempfile.mkstemp(prefix=".", suffix=".jpg", dir=os.path.dirname(dst))
    os.close(fd)
    try:
        return (
            run_jpegtran(ORIENTATION_FIX[orientation], src, upright)
            and run_jpegtran(["-rotate", angle], upright, dst)
            and reset_orientation_tag(dst)
        )
    finally:
        os.unlink(upright)


def rotate_reencode(src, dst, transpose):
    """Rotation with Pillow: recompressed, EXIF and colour profile kept.
    Uses the original's compression settings, so the file stays about the
    same size and quality instead of growing at a fixed quality."""
    with Image.open(src) as img:
        icc_profile = img.info.get("icc_profile")
        qtables = getattr(img, "quantization", None)
        subsampling = JpegImagePlugin.get_sampling(img)
        progressive = bool(img.info.get("progressive"))
        # First apply the EXIF orientation (the tag is removed).
        img = ImageOps.exif_transpose(img)
        exif = img.info.get("exif")
        rotated = img.transpose(transpose)

    if qtables:
        options = {"qtables": qtables}
        if subsampling != -1:
            options["subsampling"] = subsampling
    else:
        options = {"quality": QUALITY}
    # Smaller Huffman tables at no cost in quality.
    options["optimize"] = True
    if progressive:
        options["progressive"] = True
    if exif:
        options["exif"] = exif
    if icc_profile:
        options["icc_profile"] = icc_profile
    rotated.save(dst, "JPEG", **options)


def rotate_file(src, direction, originals_name):
    angle, transpose = ROTATIONS[direction]
    directory = os.path.dirname(src)

    # Result goes to a hidden temporary file first; the original is moved
    # only once the rotation has succeeded.
    fd, tmp = tempfile.mkstemp(prefix=".", suffix=".jpg", dir=directory)
    os.close(fd)
    try:
        if not rotate_lossless(src, tmp, angle, read_orientation(src)):
            rotate_reencode(src, tmp, transpose)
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
        win = Gtk.ApplicationWindow(application=app, title=_("Rotate JPG"))
        win.set_default_size(420, -1)
        win.set_resizable(False)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(18)
        win.set_child(box)

        title = Gtk.Label(label=_("Not all files were rotated"), xalign=0)
        title.add_css_class("heading")
        box.append(title)
        box.append(Gtk.Label(label="\n".join(lines), xalign=0, wrap=True))

        close_btn = Gtk.Button(label=_("Close"), halign=Gtk.Align.END)
        close_btn.connect("clicked", lambda *_: win.close())
        box.append(close_btn)
        win.set_default_widget(close_btn)
        win.present()

    # NON_UNIQUE: every call from the menu opens its own window.
    app = Gtk.Application(
        application_id="io.github.rmartyni.NautilusTools.JpgRotate",
        flags=Gio.ApplicationFlags.NON_UNIQUE,
    )
    app.connect("activate", on_activate)
    app.run([sys.argv[0]])


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ROTATIONS:
        print(_("Usage: {prog} left|right|180 file.jpg [...]").format(prog=os.path.basename(sys.argv[0])), file=sys.stderr)
        return 2

    direction = sys.argv[1]
    files = [os.path.abspath(p) for p in sys.argv[2:]]
    originals_name = time.strftime("originals_jpg_%Y%m%d_%H%M%S")

    errors = []
    for directory in sorted({os.path.dirname(f) for f in files}):
        if os.path.exists(os.path.join(directory, originals_name)):
            errors.append(_("Folder already exists: {name}").format(name=originals_name))

    if not errors:
        for src in files:
            try:
                rotate_file(src, direction, originals_name)
            except Exception as e:  # noqa: BLE001
                errors.append(_("Error: {name}: {error}").format(name=os.path.basename(src), error=e))

    if errors:
        show_errors(errors)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
