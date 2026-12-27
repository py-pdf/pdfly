from pathlib import Path

import pytest
from fpdf import FPDF

from .conftest import RESOURCES_ROOT, run_cli

INPUT_PDF = RESOURCES_ROOT / "input8.pdf"


def test_extract_text_echo(capsys: pytest.CaptureFixture[str]) -> None:
    """The text of all pages is printed if there is no output pattern."""
    exit_code = run_cli(["extract-text", str(INPUT_PDF)])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert not captured.err
    assert captured.out == "1\n2\n3\n4\n5\n6\n7\n8\n"


def test_extract_text_to_one_file_per_page(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """The placeholder in the output pattern creates one file per page."""
    exit_code = run_cli(
        ["extract-text", str(INPUT_PDF), "-o", str(tmp_path / "page-{}.txt")]
    )

    captured = capsys.readouterr()
    assert exit_code == 0
    assert not captured.err
    assert not captured.out
    assert {
        path.name: path.read_text(encoding="utf-8")
        for path in tmp_path.iterdir()
    } == {f"page-{i:04d}.txt": f"{i + 1}\n" for i in range(8)}


def test_extract_text_overwrites_single_file(tmp_path: Path) -> None:
    """Without a placeholder, all pages go to one file, which is replaced."""
    output = tmp_path / "all.txt"
    output.write_text("old text", encoding="utf-8")

    exit_code = run_cli(["extract-text", str(INPUT_PDF), "-o", str(output)])

    assert exit_code == 0
    assert output.read_text(encoding="utf-8") == "1\n2\n3\n4\n5\n6\n7\n8\n"


@pytest.mark.parametrize(
    "file_name",
    [
        pytest.param("all.txt", id="single-file"),
        pytest.param("0000.txt", id="file-per-page"),
    ],
)
def test_extract_text_writes_utf8(tmp_path: Path, file_name: str) -> None:
    """The text files are encoded as UTF-8 on every system."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    pdf.cell(text="café")
    input_pdf = tmp_path / "input.pdf"
    pdf.output(str(input_pdf))
    pattern = tmp_path / file_name.replace("0000", "{}")

    exit_code = run_cli(["extract-text", str(input_pdf), "-o", str(pattern)])

    assert exit_code == 0
    assert (tmp_path / file_name).read_bytes().rstrip() == "café".encode()
