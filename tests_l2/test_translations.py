# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

import ast
import re
import shutil
import subprocess

import pytest

from conftest import LANGUAGES, ROOT


def code_messages():
    """The texts marked for translation with _() or N_() in the code."""
    messages = set()
    for path in ROOT.glob("nautilus_tools_*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if (
                isinstance(node, ast.Call)
                and getattr(node.func, "id", None) in ("_", "N_")
                and node.args
                and isinstance(node.args[0], ast.Constant)
            ):
                messages.add(node.args[0].value)
    return messages


def placeholders(text):
    return sorted(re.findall(r"\{\w*\}", text))


@pytest.mark.skipif(not shutil.which("msgfmt"), reason="msgfmt is not installed")
@pytest.mark.parametrize("language", LANGUAGES)
def test_po_file_is_valid(language):
    result = subprocess.run(
        ["msgfmt", "--check-format", "-o", "/dev/null", str(ROOT / "po" / f"{language}.po")],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_text_is_translated(catalog, language):
    translations = catalog(language)._catalog
    missing = sorted(m for m in code_messages() if not translations.get(m))
    assert missing == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_placeholders_match(catalog, language):
    translations = catalog(language)._catalog
    wrong = [
        (m, translations[m]) for m in code_messages()
        if m in translations and placeholders(m) != placeholders(translations[m])
    ]
    assert wrong == []


@pytest.mark.parametrize("language", LANGUAGES)
def test_no_unused_translations(catalog, language):
    unused = sorted(m for m in catalog(language)._catalog if m and m not in code_messages())
    assert unused == []
