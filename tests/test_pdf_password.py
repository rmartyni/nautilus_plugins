# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright 2026 Radosław Martyniszyn

import pikepdf
import pytest

import nautilus_tools_pdf_password_dialog as m


def test_output_paths_are_numbered():
    paths = m.output_paths_for("/docs/report.pdf")
    assert [next(paths) for _ in range(3)] == [
        "/docs/report_encr.pdf",
        "/docs/report_encr_2.pdf",
        "/docs/report_encr_3.pdf",
    ]


def test_decrypted_output_paths_are_numbered():
    paths = m.output_paths_for("/docs/report.pdf", m.DECRYPTED_SUFFIX)
    assert [next(paths) for _ in range(2)] == ["/docs/report_decr.pdf", "/docs/report_decr_2.pdf"]


def test_planned_output_path_skips_existing_files(tmp_path, make_pdf):
    src = make_pdf(tmp_path / "a.pdf")
    (tmp_path / "a_encr.pdf").write_bytes(b"other")
    assert m.planned_output_path(str(src)) == str(tmp_path / "a_encr_2.pdf")


def test_encrypt_saves_aes256_copy_and_keeps_original(tmp_path, make_pdf):
    src = make_pdf(tmp_path / "a.pdf", pages=2)
    original = src.read_bytes()

    dst = m.encrypt_pdf(str(src), "secret")

    assert dst == str(tmp_path / "a_encr.pdf")
    assert src.read_bytes() == original
    with pytest.raises(pikepdf.PasswordError):
        pikepdf.open(dst)
    with pikepdf.open(dst, password="secret") as pdf:
        assert pdf.is_encrypted
        assert pdf.encryption.R == 6  # revision 6 = AES-256
        assert len(pdf.pages) == 2


def test_encrypt_never_overwrites(tmp_path, make_pdf):
    src = make_pdf(tmp_path / "a.pdf")
    existing = tmp_path / "a_encr.pdf"
    existing.write_bytes(b"keep me")

    dst = m.encrypt_pdf(str(src), "secret")

    assert dst == str(tmp_path / "a_encr_2.pdf")
    assert existing.read_bytes() == b"keep me"


def test_encrypt_rejects_pdf_with_password(tmp_path, make_pdf):
    src = make_pdf(tmp_path / "a.pdf", encryption=pikepdf.Encryption(owner="o", user="u"))
    with pytest.raises(m.AlreadyEncryptedError):
        m.encrypt_pdf(str(src), "secret")
    assert not (tmp_path / "a_encr.pdf").exists()


def test_encrypt_rejects_pdf_with_owner_password_only(tmp_path, make_pdf):
    # Opens without a password, but is encrypted all the same.
    src = make_pdf(tmp_path / "a.pdf", encryption=pikepdf.Encryption(owner="o", user=""))
    with pytest.raises(m.AlreadyEncryptedError):
        m.encrypt_pdf(str(src), "secret")
    assert not (tmp_path / "a_encr.pdf").exists()


@pytest.mark.parametrize("password", ["u", "o"])
def test_decrypt_with_user_or_owner_password(tmp_path, make_pdf, password):
    src = make_pdf(tmp_path / "a.pdf", pages=2, encryption=pikepdf.Encryption(owner="o", user="u"))
    original = src.read_bytes()

    dst = m.decrypt_pdf(str(src), password)

    assert dst == str(tmp_path / "a_decr.pdf")
    assert src.read_bytes() == original
    with pikepdf.open(dst) as pdf:
        assert not pdf.is_encrypted
        assert len(pdf.pages) == 2


def test_decrypt_what_encrypt_made(tmp_path, make_pdf):
    src = make_pdf(tmp_path / "a.pdf")
    encrypted = m.encrypt_pdf(str(src), "secret")

    dst = m.decrypt_pdf(encrypted, "secret")

    assert dst == str(tmp_path / "a_encr_decr.pdf")
    with pikepdf.open(dst) as pdf:
        assert not pdf.is_encrypted


def test_decrypt_rejects_wrong_password(tmp_path, make_pdf):
    src = make_pdf(tmp_path / "a.pdf", encryption=pikepdf.Encryption(owner="o", user="u"))
    with pytest.raises(m.WrongPasswordError):
        m.decrypt_pdf(str(src), "wrong")
    assert not (tmp_path / "a_decr.pdf").exists()


def test_decrypt_rejects_pdf_without_password(tmp_path, make_pdf):
    src = make_pdf(tmp_path / "a.pdf")
    with pytest.raises(m.NotEncryptedError):
        m.decrypt_pdf(str(src), "secret")
    assert not (tmp_path / "a_decr.pdf").exists()


def test_decrypt_never_overwrites(tmp_path, make_pdf):
    src = make_pdf(tmp_path / "a.pdf", encryption=pikepdf.Encryption(owner="o", user="u"))
    existing = tmp_path / "a_decr.pdf"
    existing.write_bytes(b"keep me")

    dst = m.decrypt_pdf(str(src), "u")

    assert dst == str(tmp_path / "a_decr_2.pdf")
    assert existing.read_bytes() == b"keep me"
