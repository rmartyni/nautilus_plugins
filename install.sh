#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

# Installs Nautilus extensions
# Usage: ./install.sh          – install
#        ./install.sh --remove – uninstall
#        ./install.sh --uninstall – uninstall

set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXT_DIR="$HOME/.local/share/nautilus-python/extensions"
HELPER_DIR="$HOME/.local/share/nautilus-pdf-password"
MERGE_HELPER_DIR="$HOME/.local/share/nautilus-pdf-merge"
JPG_HELPER_DIR="$HOME/.local/share/nautilus-image-to-jpg"
ROTATE_HELPER_DIR="$HOME/.local/share/nautilus-jpg-rotate"
RESIZE_HELPER_DIR="$HOME/.local/share/nautilus-image-resize"
# Translations (gettext): po/<lang>.po -> <lang>/LC_MESSAGES/nautilus_tools.mo
LOCALE_DIR="$HOME/.local/share/locale"
MO_NAME="nautilus_tools.mo"

if [[ "${1:-}" == "--remove" || "${1:-}" == "--uninstall" ]]; then
    for po in "$SRC_DIR"/po/*.po; do
        rm -f "$LOCALE_DIR/$(basename "$po" .po)/LC_MESSAGES/$MO_NAME"
    done
    rm -f "$EXT_DIR/nautilus_tools_pdf_password_extension.py" "$EXT_DIR/nautilus_tools_pdf_merge_extension.py" \
          "$EXT_DIR/nautilus_tools_image_to_jpg_extension.py" "$EXT_DIR/nautilus_tools_jpg_rotate_extension.py" \
          "$EXT_DIR/nautilus_tools_image_resize_extension.py"
    rm -rf "$HELPER_DIR" "$MERGE_HELPER_DIR" "$JPG_HELPER_DIR" "$ROTATE_HELPER_DIR" "$RESIZE_HELPER_DIR"
    nautilus -q 2>/dev/null || true
    echo "Extensions removed."
    exit 0
fi

missing=()
python3 -c 'import pikepdf' 2>/dev/null || missing+=("pikepdf")
python3 -c 'import PIL' 2>/dev/null || missing+=("Pillow")
python3 -c 'import gi; gi.require_version("Gtk", "4.0")' 2>/dev/null || missing+=("GTK4 for Python (PyGObject)")
python3 -c 'import gi; gi.require_version("Nautilus", "4.0")' 2>/dev/null || missing+=("nautilus-python 4 (Nautilus 43+)")

if (( ${#missing[@]} )); then
    echo "Missing: ${missing[*]}"
    echo
    echo "  Ubuntu/Debian: sudo apt install python3-nautilus python3-pikepdf python3-pil gir1.2-gtk-4.0"
    exit 1
fi

# HEIC: pillow-heif if present, otherwise libheif's heif-dec / heif-convert.
python3 -c 'import pillow_heif' 2>/dev/null || command -v heif-dec >/dev/null || command -v heif-convert >/dev/null || {
    echo "Note: no HEIC support found, converting HEIC to JPG will not work."
    echo "  Ubuntu/Debian: sudo apt install libheif-examples, Fedora: libheif-tools."
    echo
}

command -v jpegtran >/dev/null || {
    echo "Note: jpegtran is missing, rotating JPG will always be lossy (recompression)."
    echo "  Ubuntu/Debian: libjpeg-turbo-progs, Fedora: libjpeg-turbo-utils, Arch: libjpeg-turbo."
    echo
}

if command -v msgfmt >/dev/null; then
    for po in "$SRC_DIR"/po/*.po; do
        lang="$(basename "$po" .po)"
        mkdir -p "$LOCALE_DIR/$lang/LC_MESSAGES"
        msgfmt --check-format -o "$LOCALE_DIR/$lang/LC_MESSAGES/$MO_NAME" "$po"
    done
else
    echo "Note: msgfmt is missing, the extensions will be in English only."
    echo "  Ubuntu/Debian: package gettext."
    echo
fi

install -Dm644 "$SRC_DIR/nautilus_tools_pdf_password_extension.py" "$EXT_DIR/nautilus_tools_pdf_password_extension.py"
install -Dm755 "$SRC_DIR/nautilus_tools_pdf_password_dialog.py" "$HELPER_DIR/nautilus_tools_pdf_password_dialog.py"
install -Dm644 "$SRC_DIR/nautilus_tools_pdf_merge_extension.py" "$EXT_DIR/nautilus_tools_pdf_merge_extension.py"
install -Dm755 "$SRC_DIR/nautilus_tools_pdf_merge_dialog.py" "$MERGE_HELPER_DIR/nautilus_tools_pdf_merge_dialog.py"
install -Dm644 "$SRC_DIR/nautilus_tools_image_to_jpg_extension.py" "$EXT_DIR/nautilus_tools_image_to_jpg_extension.py"
install -Dm755 "$SRC_DIR/nautilus_tools_image_to_jpg_dialog.py" "$JPG_HELPER_DIR/nautilus_tools_image_to_jpg_dialog.py"
install -Dm644 "$SRC_DIR/nautilus_tools_jpg_rotate_extension.py" "$EXT_DIR/nautilus_tools_jpg_rotate_extension.py"
install -Dm755 "$SRC_DIR/nautilus_tools_jpg_rotate.py" "$ROTATE_HELPER_DIR/nautilus_tools_jpg_rotate.py"
install -Dm644 "$SRC_DIR/nautilus_tools_image_resize_extension.py" "$EXT_DIR/nautilus_tools_image_resize_extension.py"
install -Dm755 "$SRC_DIR/nautilus_tools_image_resize.py" "$RESIZE_HELPER_DIR/nautilus_tools_image_resize.py"

nautilus -q 2>/dev/null || true
echo "Installed. Open Files and right-click:"
echo "  PDF → \"Add password to PDF…\" / \"Remove password from PDF…\""
echo "  several selected PDF files → \"Merge PDF files…\""
echo "  PNG, BMP, GIF, TIFF or HEIC images → \"Convert to JPG\""
echo "  JPG files → \"Rotate\" → left / right / 180°"
echo "  images (JPG, PNG, …) → \"Reduce size\""

