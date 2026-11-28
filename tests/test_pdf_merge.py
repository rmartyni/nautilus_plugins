# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

import pikepdf
import pytest

import nautilus_tools_pdf_merge_dialog as m


def page_widths(path):
    with pikepdf.open(path) as pdf:
        return [round(float(page.mediabox[2])) for page in pdf.pages]


def test_natural_sort_compares_numbers_as_numbers():
    names = ["scan 10.pdf", "scan 2.pdf", "Scan 1.pdf"]
    assert sorted(names, key=m.natural_key) == ["Scan 1.pdf", "scan 2.pdf", "scan 10.pdf"]


def test_natural_sort_uses_file_name_only():
    paths = ["/b/page 10.pdf", "/a/page 2.pdf", "/c/page 1.pdf"]
    assert sorted(paths, key=m.natural_key) == ["/c/page 1.pdf", "/a/page 2.pdf", "/b/page 10.pdf"]


def test_default_output_name_is_free(tmp_path):
    first = str(tmp_path / "report.pdf")
    assert m.default_output_name(first, str(tmp_path)) == "report (merged).pdf"
    (tmp_path / "report (merged).pdf").write_bytes(b"")
    (tmp_path / "report (merged 2).pdf").write_bytes(b"")
    assert m.default_output_name(first, str(tmp_path)) == "report (merged 3).pdf"


def test_merge_keeps_the_given_order(tmp_path, make_pdf):
    a = make_pdf(tmp_path / "a.pdf", pages=2, width=100)
    b = make_pdf(tmp_path / "b.pdf", pages=1, width=200)
    dst = tmp_path / "out.pdf"

    m.merge_pdfs([str(b), str(a)], str(dst))

    assert page_widths(dst) == [200, 100, 100]
    assert page_widths(a) == [100, 100]  # sources unchanged


def test_merge_never_overwrites(tmp_path, make_pdf):
    a = make_pdf(tmp_path / "a.pdf")
    b = make_pdf(tmp_path / "b.pdf")
    dst = tmp_path / "out.pdf"
    dst.write_bytes(b"keep me")

    with pytest.raises(FileExistsError):
        m.merge_pdfs([str(a), str(b)], str(dst))
    assert dst.read_bytes() == b"keep me"


def test_merge_stops_at_pdf_with_password(tmp_path, make_pdf):
    a = make_pdf(tmp_path / "a.pdf")
    locked = make_pdf(tmp_path / "locked.pdf", encryption=pikepdf.Encryption(owner="o", user="u"))
    dst = tmp_path / "out.pdf"

    with pytest.raises(m.EncryptedError) as err:
        m.merge_pdfs([str(a), str(locked)], str(dst))
    assert str(err.value) == str(locked)
    assert not dst.exists()
