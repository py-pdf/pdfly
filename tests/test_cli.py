import importlib
import runpy
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from subprocess import check_output

import pytest
import typer.models
from pypdf import PdfReader, PdfWriter
from pypdf import __version__ as pypdf_version
from pypdf.errors import FileNotDecryptedError
from typer.testing import CliRunner

from pdfly.cli import (
    _handle_encrypted_pdf,
    _is_encrypted_pdf,
    _wrap_command,
    entry_point,
)

from .conftest import PROJECT_ROOT, RESOURCES_ROOT, run_cli

ENCRYPTED_SAMPLE = (
    PROJECT_ROOT
    / "sample-files"
    / "005-libreoffice-writer-password"
    / "libreoffice-writer-password.pdf"
)


def test_pypdf_cli_can_be_invoked_as_a_module() -> None:
    stdout = check_output([sys.executable, "-m", "pdfly", "--help"]).decode()
    assert "pdfly [OPTIONS] COMMAND [ARGS]..." in stdout
    assert (
        "pdfly is a pure-python cli application for manipulating PDF files."
        in stdout
    )


def test_pypdf_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = run_cli(["--version"])
    captured = capsys.readouterr()
    assert not captured.err
    assert pypdf_version in captured.out
    assert exit_code == 0


def test_main_module(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Same as `python -m pdfly --version`, but in this process,
    # so that coverage measures pdfly/__main__.py
    monkeypatch.setattr(sys, "argv", ["pdfly", "--version"])

    with pytest.raises(SystemExit) as exc_info:
        runpy.run_module("pdfly", run_name="__main__")

    assert exc_info.value.code == 0
    assert pypdf_version in capsys.readouterr().out


def test_importing_main_module_does_not_run_the_cli(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sys.modules.pop("pdfly.__main__", None)

    importlib.import_module("pdfly.__main__")

    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "build_args",
    [
        pytest.param(
            lambda enc, _tmp: ["extract-text", str(enc)],
            id="extract-text",
        ),
        pytest.param(
            lambda enc, tmp: [
                "extract-images",
                str(enc),
                "--output-dir",
                str(tmp / "imgs"),
            ],
            id="extract-images",
        ),
        pytest.param(
            lambda enc, _tmp: ["extract-links", str(enc)],
            id="extract-links",
        ),
        pytest.param(
            lambda enc, tmp: [
                "extract-annotated-pages",
                str(enc),
                "-o",
                str(tmp / "out.pdf"),
            ],
            id="extract-annotated-pages",
        ),
        pytest.param(
            lambda enc, _tmp: ["pagemeta", str(enc), "0"],
            id="pagemeta",
        ),
        pytest.param(
            lambda enc, tmp: [
                "rotate",
                "-o",
                str(tmp / "out.pdf"),
                str(enc),
                "90",
            ],
            id="rotate",
        ),
        pytest.param(
            lambda enc, tmp: ["compress", str(enc), str(tmp / "out.pdf")],
            id="compress",
        ),
        pytest.param(
            lambda enc, tmp: ["uncompress", str(enc), str(tmp / "out.pdf")],
            id="uncompress",
        ),
        pytest.param(
            lambda enc, tmp: ["2-up", str(enc), str(tmp / "out.pdf")],
            id="2-up",
        ),
        pytest.param(
            lambda enc, tmp: ["cat", str(enc), "-o", str(tmp / "out.pdf")],
            id="cat",
        ),
        pytest.param(
            lambda enc, tmp: [
                "rm",
                str(enc),
                "0",
                "-o",
                str(tmp / "out.pdf"),
            ],
            id="rm",
        ),
        pytest.param(
            lambda enc, tmp: ["booklet", str(enc), str(tmp / "out.pdf")],
            id="booklet",
        ),
        pytest.param(
            lambda enc, tmp: [
                "x2pdf",
                str(RESOURCES_ROOT / "pythonknight.png"),
                str(enc),
                "-o",
                str(tmp / "out.pdf"),
            ],
            id="x2pdf",
        ),
        pytest.param(
            lambda enc, tmp: [
                "sign",
                str(enc),
                "--p12",
                str(RESOURCES_ROOT / "signing-certificate.p12"),
                "--p12-password",
                "fpdf2",
                "-o",
                str(tmp / "out.pdf"),
            ],
            id="sign",
        ),
    ],
)
def test_password_protected_pdf_shows_decrypt_hint(
    build_args: Callable[[Path, Path], list[str]],
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    # Arrange
    args = build_args(ENCRYPTED_SAMPLE, tmp_path)

    # Act
    exit_code = run_cli(args)

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 1
    assert (
        "libreoffice-writer-password.pdf is password protected."
        in captured.err
    )
    assert "pdfly decrypt --password <password>" in captured.err
    assert "FileNotDecryptedError" not in captured.err
    assert "Error while rotating" not in captured.out
    assert "invalid pdf header" not in captured.err


def test_password_protected_pdf_secondary_cat_input(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    # Arrange
    output_pdf = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "cat",
            str(RESOURCES_ROOT / "box.pdf"),
            "0",
            str(ENCRYPTED_SAMPLE),
            "-o",
            str(output_pdf),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 1
    assert (
        "libreoffice-writer-password.pdf is password protected."
        in captured.err
    )
    assert "box.pdf" not in captured.err


def test_password_protected_pdf_booklet_optional_inputs(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    # Arrange: 6-page PDF triggers centerfold; 5-page PDF triggers blank-page.
    six_pages = tmp_path / "six.pdf"
    writer = PdfWriter()
    writer.append(RESOURCES_ROOT / "input8.pdf", pages=(0, 6))
    writer.write(six_pages)

    five_pages = tmp_path / "five.pdf"
    writer = PdfWriter()
    writer.append(RESOURCES_ROOT / "input8.pdf", pages=(0, 5))
    writer.write(five_pages)

    # Act & Assert: encrypted centerfold
    exit_code = run_cli(
        [
            "booklet",
            str(six_pages),
            str(tmp_path / "out_cf.pdf"),
            "--centerfold-file",
            str(ENCRYPTED_SAMPLE),
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 1
    assert (
        "libreoffice-writer-password.pdf is password protected."
        in captured.err
    )

    # Act & Assert: encrypted blank page
    exit_code = run_cli(
        [
            "booklet",
            str(five_pages),
            str(tmp_path / "out_bp.pdf"),
            "--blank-page-file",
            str(ENCRYPTED_SAMPLE),
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 1
    assert (
        "libreoffice-writer-password.pdf is password protected."
        in captured.err
    )


def test_password_protected_pdf_subprocess_no_traceback() -> None:
    # Act
    result = subprocess.run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "pdfly",
            "extract-text",
            str(ENCRYPTED_SAMPLE),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    # Assert
    assert result.returncode == 1
    assert result.stdout == ""
    assert (
        "libreoffice-writer-password.pdf is password protected."
        in result.stderr
    )
    assert "pdfly decrypt --password <password>" in result.stderr
    assert "Traceback" not in result.stderr
    assert "FileNotDecryptedError" not in result.stderr


def test_password_protected_pdf_cli_runner() -> None:
    # Arrange
    runner = CliRunner()

    # Act
    result = runner.invoke(
        entry_point, ["extract-text", str(ENCRYPTED_SAMPLE)]
    )

    # Assert
    assert result.exit_code == 1
    assert (
        "libreoffice-writer-password.pdf is password protected."
        in result.output
    )
    assert "Traceback" not in result.output


def test_encrypted_pdf_helpers_edge_cases(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # Corrupt PDF starting with %PDF- should return False without crashing
    corrupt_pdf = tmp_path / "corrupt.pdf"
    corrupt_pdf.write_bytes(b"%PDF-1.4\nnot-valid-xref")
    assert _is_encrypted_pdf(corrupt_pdf) is False

    # Fallback when FileNotDecryptedError occurs on a non-encrypted input
    def raise_not_decrypted(_self: PdfReader) -> object:
        raise FileNotDecryptedError("File has not been decrypted")

    monkeypatch.setattr(PdfReader, "pages", property(raise_not_decrypted))
    exit_code = run_cli(["extract-text", str(RESOURCES_ROOT / "box.pdf")])
    assert exit_code == 1
    assert "box.pdf is password protected." in capsys.readouterr().err

    # Fallback when no Path parameter is present
    @_handle_encrypted_pdf
    def no_path_cmd() -> None:
        raise FileNotDecryptedError("File has not been decrypted")

    with pytest.raises(typer.Exit) as exc_info:
        no_path_cmd()
    assert exc_info.value.exit_code == 1
    assert "This PDF is password protected." in capsys.readouterr().err

    # _wrap_command ignores CommandInfo without a callback
    empty_info = typer.models.CommandInfo()
    _wrap_command(empty_info)
    assert empty_info.callback is None
