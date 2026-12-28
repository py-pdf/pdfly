import json
import re
from contextlib import chdir
from pathlib import Path

import pytest
from fpdf import FPDF
from pypdf import PdfWriter

from pdfly.pagemeta import find_known_format

from .conftest import RESOURCES_ROOT, run_cli


def test_pagemeta_json(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    with chdir(tmp_path):
        run_cli(
            ["pagemeta", str(RESOURCES_ROOT / "box.pdf"), "0", "-o", "json"]
        )
    captured = capsys.readouterr()
    assert not captured.err
    page_metadata = json.loads(captured.out)
    assert page_metadata["mediabox"] == [0.0, 0.0, 60.0, 60.0]
    assert page_metadata["cropbox"] == [0.0, 0.0, 60.0, 60.0]
    assert page_metadata["artbox"] == [0.0, 0.0, 60.0, 60.0]
    assert page_metadata["bleedbox"] == [0.0, 0.0, 60.0, 60.0]


def test_pagemeta_text_with_known_format(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    with chdir(tmp_path):
        run_cli(["pagemeta", str(RESOURCES_ROOT / "c.pdf"), "0"])
    captured = capsys.readouterr()
    assert not captured.err
    assert "(Letter)" in captured.out


def test_pagemeta_text_with_close_format(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    with chdir(tmp_path):
        run_cli(["pagemeta", str(RESOURCES_ROOT / "jpeg.pdf"), "0"])
    captured = capsys.readouterr()
    assert not captured.err
    assert "close to format: A4" in captured.out


@pytest.mark.parametrize(
    ("width", "height", "label"),
    [
        pytest.param(792, 612, "(Letter)", id="letter"),
        pytest.param(842, 595, "(close to format: A4)", id="rounded-a4"),
    ],
)
def test_pagemeta_recognizes_landscape_paper(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    width: int,
    height: int,
    label: str,
) -> None:
    """
    Pagemeta names the paper size of landscape pages.

    The displayed width and height keep their original order.
    """
    monkeypatch.setenv("COLUMNS", "120")
    path = tmp_path / "landscape.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width, height)
    writer.write(path)
    assert run_cli(["pagemeta", str(path), "0"]) == 0
    output = capsys.readouterr()
    assert not output.err
    assert label in output.out
    assert f"width={width:.2f} x height={height:.2f}" in output.out


def test_pagemeta_text_with_annotations_and_rotation(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.text_annotation(x=10, y=10, text="A note")
    input_pdf = tmp_path / "in.pdf"
    pdf.output(input_pdf)
    writer = PdfWriter(clone_from=input_pdf)
    writer.pages[0].rotate(90)
    writer.write(input_pdf)

    exit_code = run_cli(["pagemeta", str(input_pdf), "0"])

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    assert not captured.err
    assert re.search(r"annotations\W+1\b", captured.out)
    assert re.search(r"rotation\W+90\b", captured.out)
    assert "All annotations:" in captured.out
    assert "1. /Text at" in captured.out


def test_pagemeta_text_with_unknown_format(
    capsys: pytest.CaptureFixture[str],
) -> None:
    # box.pdf is 60x60 pt: no paper format is close to that
    exit_code = run_cli(["pagemeta", str(RESOURCES_ROOT / "box.pdf"), "0"])

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    # The size is not followed by the name of a format:
    assert re.search(
        r"width=60\.00 x height=60\.00\W*$", captured.out, re.MULTILINE
    )
    assert "format" not in captured.out
    # No annotations and no rotation: those rows are omitted
    assert "annotations" not in captured.out
    assert "rotation" not in captured.out


@pytest.mark.parametrize(
    ("width", "height", "expected"),
    [
        pytest.param(841.89, 595.28, "A4", id="exact-a4"),
        pytest.param(792, 612, "Letter", id="letter"),
        pytest.param(842, 595, "close to format: A4", id="rounded-a4"),
    ],
)
def test_landscape_page_format(
    width: float, height: float, expected: str
) -> None:
    """The format lookup recognizes landscape paper sizes."""
    assert find_known_format(width, height) == expected


def write_blank_pdf(path: Path, num_pages: int) -> Path:
    """Write a PDF whose page i is 100 + i points wide."""
    writer = PdfWriter()
    for i in range(num_pages):
        writer.add_blank_page(100 + i, 200)
    writer.write(path)
    return path


@pytest.mark.parametrize(
    ("num_pages", "page_index", "page_count", "options"),
    [
        pytest.param(1, "1", "1 page", [], id="one-page"),
        pytest.param(3, "3", "3 pages", [], id="first-invalid"),
        pytest.param(3, "7", "3 pages", [], id="far"),
        pytest.param(0, "0", "0 pages", [], id="empty-pdf"),
        pytest.param(3, "-4", "3 pages", [], id="first-invalid-negative"),
        pytest.param(3, "-9", "3 pages", [], id="far-negative"),
        pytest.param(3, "7", "3 pages", ["-o", "json"], id="json"),
    ],
)
def test_pagemeta_page_index_out_of_range(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    num_pages: int,
    page_index: str,
    page_count: str,
    options: list[str],
) -> None:
    pdf = write_blank_pdf(tmp_path / "in.pdf", num_pages)

    exit_code = run_cli(["pagemeta", str(pdf), *options, "--", page_index])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert not captured.out
    assert captured.err == (
        f"Error: page index {page_index} is out of range. The PDF has"
        f" {page_count}, and indexes start at 0.\n"
    )
    assert "Traceback" not in captured.err


@pytest.mark.parametrize(
    ("page_index", "width"),
    [
        pytest.param("2", 102, id="last"),
        pytest.param("-1", 102, id="negative-last"),
        pytest.param("-3", 100, id="negative-first"),
    ],
)
def test_pagemeta_page_index_in_range(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    page_index: str,
    width: int,
) -> None:
    monkeypatch.setenv("COLUMNS", "120")
    pdf = write_blank_pdf(tmp_path / "in.pdf", 3)

    exit_code = run_cli(["pagemeta", str(pdf), "--", page_index])

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    assert not captured.err
    assert f"width={width:.2f} x height=200.00" in captured.out


def test_pagemeta_password_protected_pdf_with_page_index_out_of_range(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    writer = PdfWriter()
    writer.add_blank_page(100, 100)
    writer.encrypt("secret")
    pdf = tmp_path / "protected.pdf"
    writer.write(pdf)

    exit_code = run_cli(["pagemeta", str(pdf), "5"])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert "password protected" in captured.err
    assert "out of range" not in captured.err
