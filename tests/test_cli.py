import importlib
import runpy
import sys
from pathlib import Path
from subprocess import check_output, run

import pytest
from pypdf import PdfWriter
from pypdf import __version__ as pypdf_version
from pypdf.errors import FileNotDecryptedError
from typer.core import TyperGroup

from .conftest import run_cli


def test_pypdf_cli_can_be_invoked_as_a_module() -> None:
    """The help of pdfly is available through python -m pdfly."""
    stdout = check_output([sys.executable, "-m", "pdfly", "--help"]).decode()
    assert "pdfly [OPTIONS] COMMAND [ARGS]..." in stdout
    assert (
        "pdfly is a pure-python cli application for manipulating PDF files."
        in stdout
    )


def test_pypdf_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    """The --version option shows the version of pypdf."""
    exit_code = run_cli(["--version"])
    captured = capsys.readouterr()
    assert not captured.err
    assert pypdf_version in captured.out
    assert exit_code == 0


def test_main_module(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """
    Running the pdfly module starts the CLI.

    This is the same as `python -m pdfly --version`, but in this process,
    so that coverage measures pdfly/__main__.py.
    """
    monkeypatch.setattr(sys, "argv", ["pdfly", "--version"])

    with pytest.raises(SystemExit) as exc_info:
        runpy.run_module("pdfly", run_name="__main__")

    assert exc_info.value.code == 0
    assert pypdf_version in capsys.readouterr().out


def test_importing_main_module_does_not_run_the_cli(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Importing pdfly.__main__ does not run the CLI."""
    sys.modules.pop("pdfly.__main__", None)

    importlib.import_module("pdfly.__main__")

    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "command",
    ["extract-text", "extract-links", "pagemeta", "rotate", "cat"],
)
def test_password_protected_pdf_shows_hint_instead_of_traceback(
    tmp_path: Path, command: str
) -> None:
    """
    Commands point to pdfly decrypt if a PDF is password protected.

    The hint replaces the traceback of the pypdf exception.
    """
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.encrypt("secret")
    pdf = tmp_path / "protected.pdf"
    with pdf.open("wb") as fh:
        writer.write(fh)
    out = str(tmp_path / "out.pdf")
    arguments = {
        "pagemeta": ["0"],
        "rotate": ["90", "-o", out],
        "cat": ["-o", out],
    }

    result = run(  # noqa: S603
        [
            sys.executable,
            "-m",
            "pdfly",
            command,
            str(pdf),
            *arguments.get(command, []),
        ],
        capture_output=True,
        text=True,
    )

    assert result.returncode == 1
    assert "password protected" in result.stderr
    assert "pdfly decrypt" in result.stderr
    assert "Traceback" not in result.stderr


def test_password_protected_pdf_hint_is_shown_for_a_wrapped_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """
    The password hint is shown if another error wraps the pypdf exception.

    Commands can raise their own error from a FileNotDecryptedError.
    """

    def invoke(*_args: object) -> None:
        raise RuntimeError("wrapped") from FileNotDecryptedError("locked")

    monkeypatch.setattr(TyperGroup, "invoke", invoke)

    assert run_cli(["version"]) == 1
    assert "password protected" in capsys.readouterr().err


def test_other_errors_are_not_swallowed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Errors unrelated to password protection are still raised."""

    def invoke(*_args: object) -> None:
        raise ValueError("unrelated") from KeyError("inner")

    monkeypatch.setattr(TyperGroup, "invoke", invoke)

    with pytest.raises(ValueError, match="unrelated"):
        run_cli(["version"])
