# nautilus_tools

Nautilus (GNOME Files) context menu extensions, for everyday work with PDF
files and photos. Right-click files in Files and pick an action.

| Menu entry | Works on | What it does |
|---|---|---|
| **Add password to PDF…** | PDF files | Saves an AES-256 encrypted copy as `name_encr.pdf` |
| **Remove password from PDF…** | PDF files | Asks for the password and saves a copy without it as `name_decr.pdf` |
| **Merge PDF files…** | two or more PDFs | Joins them into one PDF, in an order you choose |
| **Convert to JPG** | PNG, BMP, GIF, TIFF, HEIC | Saves the images as JPG |
| **Rotate** → left / right / 180° | JPG | Rotates photos |
| **Reduce size** | JPG, PNG, WebP, TIFF, BMP | Shrinks images |

All actions work on several selected files at once.

## Requirements

- Nautilus 43 or newer with nautilus-python 4
- Python 3 with GTK 4 (PyGObject), Pillow and pikepdf

Ubuntu/Debian:

```bash
sudo apt install python3-nautilus python3-pikepdf python3-pil gir1.2-gtk-4.0
```

Optional:

| Package (Ubuntu/Debian) | Needed for |
|---|---|
| `libjpeg-turbo-progs` (`jpegtran`) | lossless rotation; without it rotated JPGs are recompressed |
| `libheif-examples` (`heif-convert`) | converting HEIC photos (iPhone) to JPG |
| `gettext` (`msgfmt`) | translations; without it everything is in English |

## Installation

The extensions are installed for the current user only, into
`~/.local/share/nautilus-python/extensions/` and `~/.local/share/`.

```bash
./install.sh
```

Uninstall:

```bash
./install.sh --remove
```

## How it works

Each menu entry is a small nautilus-python extension.

## Translations

Translations live in `po/<language>.po` and are compiled by `install.sh`.
To add a language:

```bash
xgettext --language=Python --keyword=_ --keyword=N_ --from-code=UTF-8 \
  -o po/nautilus_tools.pot nautilus_tools_*.py
msginit -i po/nautilus_tools.pot -l it -o po/it.po
```

Then translate `po/it.po` and run `./install.sh` again.

## Tests

Unit tests are in `tests/`.
Integration tests are in `tests_l2/';
They run on GitHub on every push through
`.github/workflows/L1-tests.yml' and 
`.github/workflows/L2-tests.yml` worflows.

## License

[GPL-3.0-or-later](LICENSE) © 2026 Radosław Martyniszyn
