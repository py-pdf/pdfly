import json
import re
from contextlib import chdir
from pathlib import Path

import pytest
from fpdf import FPDF
from pypdf import PdfWriter

from .conftest import RESOURCES_ROOT, run_cli


def test_pagemeta_json(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """The JSON output of pagemeta contains the page boxes."""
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


@pytest.mark.parametrize(
    ("width", "height", "label"),
    [
        pytest.param(612, 792, "(Letter)", id="portrait-letter"),
        pytest.param(792, 612, "(Letter)", id="landscape-letter"),
        pytest.param(841.89, 595.28, "(A4)", id="landscape-exact-a4"),
        pytest.param(
            595, 842, "(close to format: A4)", id="portrait-rounded-a4"
        ),
        pytest.param(
            842, 595, "(close to format: A4)", id="landscape-rounded-a4"
        ),
    ],
)
def test_pagemeta_names_paper_size(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    width: float,
    height: float,
    label: str,
) -> None:
    """
    Pagemeta names the paper size of portrait and landscape pages.

    The displayed width and height keep their original order.
    """
    monkeypatch.setenv("COLUMNS", "120")
    path = tmp_path / "page.pdf"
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
    """Pagemeta shows the annotations and the rotation of a page."""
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
    """
    Pagemeta names no paper size if the page is not close to any.

    The rows for annotations and rotation are omitted if there are none.
    """
    # box.pdf is 60x60 pt: no paper format is close to that
    exit_code = run_cli(["pagemeta", str(RESOURCES_ROOT / "box.pdf"), "0"])

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    assert re.search(r"Attribute\W+Value", captured.out)
    # The size is not followed by the name of a format:
    assert re.search(
        r"width=60\.00 x height=60\.00\W*$", captured.out, re.MULTILINE
    )
    assert "format" not in captured.out
    # No annotations and no rotation: those rows are omitted
    assert "annotations" not in captured.out
    assert "rotation" not in captured.out
