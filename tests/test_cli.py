import importlib
import runpy
import sys
from io import BytesIO, TextIOWrapper
from pathlib import Path
from subprocess import check_output, run

import pytest
from fpdf import FPDF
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


class Terminal(TextIOWrapper):
    def isatty(self) -> bool:
        return True


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param(["extract-text"], id="extract-text"),
        pytest.param(["meta"], id="meta-text"),
        pytest.param(["meta", "-o", "json"], id="meta-json"),
    ],
)
def test_redirected_output_is_utf8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, arguments: list[str]
) -> None:
    """
    Redirected output can contain characters outside the legacy code page.

    Before Python 3.15, Windows uses a code page such as cp1252 if the output
    goes to a file or a pipe. It has no character for U+2217.
    """
    pdf = FPDF()
    pdf.set_title("2 \u2217 3")
    pdf.add_page()
    pdf.set_font("symbol")
    pdf.cell(text="2 * 3")  # The symbol font shows * as U+2217
    input_pdf = tmp_path / "input.pdf"
    pdf.output(str(input_pdf))
    buffer = BytesIO()
    monkeypatch.delenv("PYTHONIOENCODING", raising=False)
    monkeypatch.setattr(sys, "stdout", TextIOWrapper(buffer, "cp1252"))

    exit_code = run_cli([*arguments, str(input_pdf)])

    sys.stdout.flush()
    assert exit_code == 0
    assert "2 \u2217 3" in buffer.getvalue().decode("utf-8")


@pytest.mark.parametrize(
    ("stream_class", "io_encoding"),
    [
        pytest.param(Terminal, "", id="terminal"),
        pytest.param(TextIOWrapper, "cp1252", id="PYTHONIOENCODING"),
    ],
)
def test_output_keeps_intended_encoding(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stream_class: type[TextIOWrapper],
    io_encoding: str,
) -> None:
    """The encoding of a terminal or of PYTHONIOENCODING is not changed."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica")
    pdf.cell(text="café")
    input_pdf = tmp_path / "input.pdf"
    pdf.output(str(input_pdf))
    buffer = BytesIO()
    monkeypatch.setenv("PYTHONIOENCODING", io_encoding)
    monkeypatch.setattr(sys, "stdout", stream_class(buffer, "cp1252"))

    exit_code = run_cli(["extract-text", str(input_pdf)])

    sys.stdout.flush()
    assert exit_code == 0
    assert buffer.getvalue().decode("cp1252").strip() == "café"
