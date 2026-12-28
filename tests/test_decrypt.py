"""Tests for the `decrypt` command."""

import sys
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from .conftest import RESOURCES_ROOT, run_cli


class FakeStdin:
    def __init__(self, data: bytes) -> None:
        self.buffer = BytesIO(data)


@pytest.fixture
def encrypted_pdf(tmp_path: Path) -> Path:
    writer = PdfWriter(clone_from=RESOURCES_ROOT / "box.pdf")
    writer.encrypt("secret", algorithm="AES-256")
    path = tmp_path / "encrypted.pdf"
    writer.write(path)
    return path


@pytest.fixture
def encrypted_pdf_with_empty_password(tmp_path: Path) -> Path:
    writer = PdfWriter(clone_from=RESOURCES_ROOT / "box.pdf")
    writer.encrypt("", algorithm="AES-256")
    path = tmp_path / "encrypted-empty-password.pdf"
    writer.write(path)
    return path


def test_decrypt_to_output_file(encrypted_pdf: Path, tmp_path: Path) -> None:
    """Decrypt writes a PDF without encryption to the output file."""
    output = tmp_path / "decrypted.pdf"

    exit_code = run_cli(
        ["decrypt", "-p", "secret", str(encrypted_pdf), str(output)]
    )

    assert exit_code == 0
    reader = PdfReader(output)
    assert not reader.is_encrypted
    assert len(reader.pages) == 1


def test_decrypt_without_output_writes_to_stdout(
    encrypted_pdf: Path, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    """Decrypt writes to standard output if there is no output file."""
    exit_code = run_cli(["decrypt", "-p", "secret", str(encrypted_pdf)])

    captured = capsysbinary.readouterr()
    assert exit_code == 0, captured.err
    assert captured.out.startswith(b"%PDF-")
    reader = PdfReader(BytesIO(captured.out))
    assert not reader.is_encrypted
    assert len(reader.pages) == 1


def test_decrypt_from_stdin(
    encrypted_pdf: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Decrypt reads the PDF from standard input if the input file is "-"."""
    monkeypatch.setattr(sys, "stdin", FakeStdin(encrypted_pdf.read_bytes()))
    output = tmp_path / "decrypted.pdf"

    exit_code = run_cli(["decrypt", "-p", "secret", "-", str(output)])

    assert exit_code == 0
    reader = PdfReader(output)
    assert not reader.is_encrypted


def test_decrypt_with_empty_password(
    encrypted_pdf_with_empty_password: Path, tmp_path: Path
) -> None:
    """Decrypt needs no --password option if the password is empty."""
    output = tmp_path / "decrypted.pdf"

    exit_code = run_cli(
        ["decrypt", str(encrypted_pdf_with_empty_password), str(output)]
    )

    assert exit_code == 0
    reader = PdfReader(output)
    assert not reader.is_encrypted
    assert len(reader.pages) == 1


@pytest.mark.parametrize(
    ("options", "message"),
    [
        pytest.param([], "Please provide the password", id="no-password"),
        pytest.param(
            ["-p", "wrong"], "Invalid password.", id="wrong-password"
        ),
    ],
)
def test_decrypt_requires_correct_password(
    encrypted_pdf: Path,
    capsys: pytest.CaptureFixture[str],
    options: list[str],
    message: str,
) -> None:
    """Decrypt reports a missing or wrong password with an error message."""
    exit_code = run_cli(["decrypt", *options, str(encrypted_pdf)])

    assert exit_code == 1
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("options", "message"),
    [
        pytest.param([], "Please provide the password", id="no-password"),
        pytest.param(
            ["-p", "secret"], "Invalid password.", id="correct-password"
        ),
    ],
)
def test_decrypt_failure_in_pypdf(
    encrypted_pdf: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    options: list[str],
    message: str,
) -> None:
    """
    Decrypt reports a password problem if pypdf fails while decrypting.

    Without --password, decrypt tries the empty password first.
    """

    def raise_error(_self: PdfReader, _password: str) -> str:
        raise ValueError("boom")

    monkeypatch.setattr(PdfReader, "decrypt", raise_error)

    exit_code = run_cli(["decrypt", *options, str(encrypted_pdf)])

    assert exit_code == 1
    assert message in capsys.readouterr().err


def test_decrypt_unencrypted_file_passthrough(
    capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    """
    Decrypt passes unencrypted files through to standard output unchanged.

    Otherwise, filter chains would break unexpectedly.
    """
    expected = (RESOURCES_ROOT / "box.pdf").read_bytes()

    exit_code = run_cli(["decrypt", str(RESOURCES_ROOT / "box.pdf")])

    captured = capsysbinary.readouterr()
    assert exit_code == 0, captured.err
    assert captured.out == expected


def test_decrypt_unencrypted_file_to_output(
    tmp_path: Path,
) -> None:
    """Decrypt copies unencrypted files to the output file unchanged."""
    expected = (RESOURCES_ROOT / "box.pdf").read_bytes()
    output = tmp_path / "output.pdf"

    exit_code = run_cli(
        ["decrypt", str(RESOURCES_ROOT / "box.pdf"), str(output)]
    )

    assert exit_code == 0
    assert output.read_bytes() == expected


def test_decrypt_missing_input_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Decrypt names the input file in the error if it does not exist."""
    exit_code = run_cli(["decrypt", str(tmp_path / "not-there.pdf")])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert "not-there.pdf" in captured.err
