from contextlib import chdir
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject

from .conftest import RESOURCES_ROOT, run_cli


@pytest.mark.parametrize(
    ("args", "message"),
    [
        pytest.param(
            ["2-up", str(RESOURCES_ROOT / "box.pdf")],
            "Missing argument",
            id="missing-output",
        ),
        pytest.param(
            ["2-up", str(RESOURCES_ROOT / "box.pdf"), "out.pdf", "out2.pdf"],
            "unexpected extra argument",
            id="extra-argument",
        ),
    ],
)
def test_up2_wrong_number_of_args(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    args: list[str],
    message: str,
) -> None:
    """2-up rejects a wrong number of arguments without creating any file."""
    with chdir(tmp_path):
        exit_code = run_cli(args)

    assert exit_code == 2
    assert message in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_up2_8page_file(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """2-up puts two pages side by side on a page of twice the width."""
    pdf_file = str(RESOURCES_ROOT / "input8.pdf")
    out_file_name = "out.pdf"

    in_reader = PdfReader(pdf_file)
    assert len(in_reader.pages) == 8
    in_height = in_reader.pages[0].mediabox.height
    in_width = in_reader.pages[0].mediabox.width

    # Act
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "2-up",
                pdf_file,
                out_file_name,
            ]
        )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 0, captured
    assert not captured.err

    out_reader = PdfReader(tmp_path / out_file_name)
    assert len(out_reader.pages) == 4

    out_width = out_reader.pages[0].mediabox.width
    out_height = out_reader.pages[0].mediabox.height

    assert out_width == 2 * in_width  # PR #78
    assert out_height == in_height


def test_up2_odd_page_number(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """
    2-up supports files with an odd number of pages.

    This is a regression test for issue #218.
    """
    pdf_file = "sample-files/026-latex-multicolumn/multicolumn.pdf"
    out_file_path = tmp_path / "out.pdf"

    # Ensure original page number is odd:
    in_reader = PdfReader(pdf_file)
    assert len(in_reader.pages) % 2 == 1

    # Act
    exit_code = run_cli(
        [
            "2-up",
            pdf_file,
            str(out_file_path),
        ]
    )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 0, captured
    assert not captured.err

    out_reader = PdfReader(out_file_path)
    assert len(out_reader.pages) == (len(in_reader.pages) + 1) / 2


@pytest.mark.parametrize(
    ("boxes", "crops", "expected_media", "expected_crop"),
    [
        pytest.param(
            [(0, 0, 100, 200), (0, 0, 200, 200)],
            [None, None],
            (0, 0, 300, 200),
            (0, 0, 300, 200),
            id="implicit-cropboxes",
        ),
        pytest.param(
            [(0, 0, 100, 200), (0, 0, 200, 200)],
            [(0, 0, 100, 200), (0, 0, 200, 200)],
            (0, 0, 300, 200),
            (0, 0, 300, 200),
            id="explicit-cropboxes-different-widths",
        ),
        pytest.param(
            [(0, 0, 100, 200), (0, 0, 200, 300)],
            [(5, 10, 90, 190), (10, 5, 190, 290)],
            (0, 0, 300, 300),
            (5, 5, 290, 290),
            id="cropped-pages-different-sizes",
        ),
        pytest.param(
            [(0, 0, 100, 200)],
            [None],
            (0, 0, 200, 200),
            (0, 0, 200, 200),
            id="odd-page-implicit-cropbox",
        ),
        pytest.param(
            [(10, 20, 110, 220)],
            [(15, 25, 105, 215)],
            (10, 20, 210, 220),
            (15, 25, 205, 215),
            id="odd-page-offset-cropbox",
        ),
    ],
)
def test_up2_cropbox_covers_both_halves(
    tmp_path: Path,
    boxes: list[tuple[int, int, int, int]],
    crops: list[tuple[int, int, int, int] | None],
    expected_media: tuple[int, int, int, int],
    expected_crop: tuple[int, int, int, int],
) -> None:
    """The output CropBox includes both displayed pages or the blank half."""
    input_pdf = tmp_path / "in.pdf"
    output_pdf = tmp_path / "out.pdf"
    writer = PdfWriter()
    for box, crop in zip(boxes, crops):
        page = writer.add_blank_page(
            width=box[2] - box[0], height=box[3] - box[1]
        )
        page.mediabox = RectangleObject(box)
        if crop is not None:
            page.cropbox = RectangleObject(crop)
    writer.write(input_pdf)

    exit_code = run_cli(["2-up", str(input_pdf), str(output_pdf)])

    assert exit_code == 0
    pages = PdfReader(output_pdf).pages
    assert len(pages) == 1
    assert tuple(pages[0].mediabox) == expected_media
    assert tuple(pages[0].cropbox) == expected_crop
