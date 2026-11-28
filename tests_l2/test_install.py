# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

import shutil
import subprocess

import pytest

from conftest import EXTENSION_DIR, HELPERS, LANGUAGES, LOCALE_DIR, NAMES, ROOT, install


def installed_paths(home):
    paths = [home / EXTENSION_DIR / f"nautilus_tools_{name}_extension.py" for name in NAMES]
    paths += [home / helper for helper in HELPERS.values()]
    paths += [home / LOCALE_DIR / lang / "LC_MESSAGES" / "nautilus_tools.mo" for lang in LANGUAGES]
    return paths


def test_extensions_are_installed(home):
    for name in NAMES:
        path = home / EXTENSION_DIR / f"nautilus_tools_{name}_extension.py"
        assert path.read_bytes() == (ROOT / path.name).read_bytes()
        assert path.stat().st_mode & 0o777 == 0o644


def test_helpers_are_installed_executable(home):
    for helper in HELPERS.values():
        path = home / helper
        assert path.read_bytes() == (ROOT / path.name).read_bytes()
        assert path.stat().st_mode & 0o777 == 0o755


def test_translations_are_compiled(home):
    assert LANGUAGES
    for lang in LANGUAGES:
        assert (home / LOCALE_DIR / lang / "LC_MESSAGES" / "nautilus_tools.mo").stat().st_size > 0


def test_install_twice(tmp_path):
    assert install(tmp_path).returncode == 0
    result = install(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert all(p.exists() for p in installed_paths(tmp_path))


@pytest.mark.parametrize("option", ["--remove", "--uninstall"])
def test_remove(tmp_path, option):
    assert install(tmp_path).returncode == 0
    # Someone else's extension in the same folder must stay.
    other = tmp_path / EXTENSION_DIR / "other_extension.py"
    other.write_text("# not ours\n")

    result = install(tmp_path, option)

    assert result.returncode == 0, result.stdout + result.stderr
    assert [p for p in installed_paths(tmp_path) if p.exists()] == []
    assert [p for p in HELPERS.values() if (tmp_path / p).parent.exists()] == []
    assert other.exists()


@pytest.mark.skipif(not shutil.which("shellcheck"), reason="shellcheck is not installed")
def test_shellcheck():
    result = subprocess.run(["shellcheck", str(ROOT / "install.sh")], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout
