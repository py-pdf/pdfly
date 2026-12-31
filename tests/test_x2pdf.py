"""
Every CLI command is called here with a typer CliRunner.

Here should only be end-to-end tests.
"""

from pathlib import Path

import pytest
from fpdf import FPDF
from PIL import ExifTags, Image
from pypdf import PageObject, PdfReader

from .conftest import run_cli


@pytest.mark.parametrize(
    "inputs",
    [
        pytest.param(
            ["sample-files/003-pdflatex-image/page-0-Im1.jpg"], id="jpeg"
        ),
        pytest.param(
            [
                "sample-files/001-trivial/minimal-document.pdf",
                "sample-files/002-trivial-libre-office-writer/002-trivial-libre-office-writer.pdf",
            ],
            id="two-pdfs",
        ),
    ],
)
def test_x2pdf_converts_sample_files(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, inputs: list[str]
) -> None:
    """Images and PDFs from other programs can be converted with x2pdf."""
    # Arrange
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(["x2pdf", *inputs, "--output", str(output)])

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    assert captured.out == ""
    assert output.exists()


@pytest.mark.parametrize(
    ("input_file", "message"),
    [
        pytest.param(
            "NonExistingFile", "No such file or directory", id="missing-file"
        ),
        pytest.param(
            "README.md",
            "Error: Could not convert 'README.md' to a PDF",
            id="unsupported-file-type",
        ),
    ],
)
def test_x2pdf_invalid_input(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    input_file: str,
    message: str,
) -> None:
    """x2pdf reports input files that are missing or cannot be converted."""
    exit_code = run_cli(
        ["x2pdf", input_file, "--output", str(tmp_path / "out.pdf")]
    )

    captured = capsys.readouterr()
    assert exit_code == 1, captured
    assert message in captured.out


def create_input_file(tmp_path: Path, name: str, widths: list[int]) -> Path:
    """
    Create an image (one width) or a PDF (one page per width).

    Each page gets a unique width, which identifies it in the output:
    x2pdf converts an image with a width of N pixels to a page with a width
    of N points.
    """
    if name.lower().endswith(".pdf"):
        pdf = FPDF(unit="pt")
        for width in widths:
            pdf.add_page(format=(width, 50))
        filepath = tmp_path / name
        pdf.output(str(filepath))
        return filepath
    (width,) = widths
    filepath = tmp_path / name
    Image.new("RGB", (width, 50), "white").save(filepath)
    return filepath


@pytest.mark.parametrize(
    ("inputs", "expected_widths"),
    [
        pytest.param(
            [("1.jpg", [100]), ("2.jpg", [200]), ("3.jpg", [300])],
            [100, 200, 300],
            id="images",
        ),
        pytest.param(
            [("doc.pdf", [400, 500, 600])],
            [400, 500, 600],
            id="pages-of-one-pdf",
        ),
        pytest.param(
            [("1.jpg", [100]), ("doc.pdf", [400, 500]), ("2.png", [200])],
            [100, 400, 500, 200],
            id="pdf-between-images",
        ),
        pytest.param(
            [("1.jpg", [100]), ("DOC.PDF", [400, 500])],
            [100, 400, 500],
            id="uppercase-pdf-extension",
        ),
    ],
)
def test_x2pdf_keeps_the_order_of_the_input_pages(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    inputs: list[tuple[str, list[int]]],
    expected_widths: list[int],
) -> None:
    """x2pdf keeps the order of the input images and PDF pages."""
    # Arrange
    filepaths = [
        create_input_file(tmp_path, name, widths) for name, widths in inputs
    ]
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        ["x2pdf", *map(str, filepaths), "--output", str(output)]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    widths = [round(page.mediabox.width) for page in PdfReader(output).pages]
    assert widths == expected_widths


def get_image_corners(page: PageObject) -> tuple[str, str]:
    """
    Return where the top left and top right corner of the image are on the page.

    An image is drawn into the unit square, with its top row at y=1. The
    current transformation matrix places that square on the page.
    """
    matrices = []
    page.extract_text(
        visitor_operand_before=lambda operator, _args, cm, _tm: (
            matrices.append(cm) if operator == b"Do" else None
        )
    )
    a, b, c, d, e, f = matrices[0]
    width, height = page.mediabox.width, page.mediabox.height

    def get_corner_name(x: float, y: float) -> str:
        vertical = "top" if round(y) == round(height) else "bottom"
        horizontal = "right" if round(x) == round(width) else "left"
        return f"{vertical}-{horizontal}"

    return (
        get_corner_name(c + e, d + f),  # image space (0, 1)
        get_corner_name(a + c + e, b + d + f),  # image space (1, 1)
    )


@pytest.mark.parametrize(
    ("orientation", "expected_size", "expected_corners"),
    [
        pytest.param(1, (400, 300), ("top-left", "top-right"), id="1-upright"),
        pytest.param(
            2,
            (400, 300),
            ("top-right", "top-left"),
            id="2-mirror-horizontally",
        ),
        pytest.param(
            3, (400, 300), ("bottom-right", "bottom-left"), id="3-rotate-180"
        ),
        pytest.param(
            4,
            (400, 300),
            ("bottom-left", "bottom-right"),
            id="4-mirror-vertically",
        ),
        pytest.param(
            5, (300, 400), ("top-left", "bottom-left"), id="5-transpose"
        ),
        pytest.param(
            6,
            (300, 400),
            ("top-right", "bottom-right"),
            id="6-rotate-90-clockwise",
        ),
        pytest.param(
            7, (300, 400), ("bottom-right", "top-right"), id="7-transverse"
        ),
        pytest.param(
            8,
            (300, 400),
            ("bottom-left", "top-left"),
            id="8-rotate-90-counterclockwise",
        ),
        pytest.param(
            0, (400, 300), ("top-left", "top-right"), id="0-invalid-is-ignored"
        ),
    ],
)
def test_x2pdf_applies_exif_orientation(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    orientation: int,
    expected_size: tuple[int, int],
    expected_corners: tuple[str, str],
) -> None:
    """
    x2pdf shows photos upright according to their EXIF orientation.

    Phones store a portrait photo as landscape pixels plus an EXIF
    Orientation tag, e.g. 6 for "rotate 90° clockwise". The page gets the
    size of the image as it is displayed, not as it is stored. The JPEG is
    embedded without re-encoding, and the orientation is applied by the
    transformation matrix. The EXIF spec defines the orientations 1 to 8;
    other values do not change how the image is displayed.
    """
    photo = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = orientation
    Image.new("RGB", (400, 300), "white").save(photo, exif=exif)
    output = tmp_path / "out.pdf"

    exit_code = run_cli(["x2pdf", str(photo), "--output", str(output)])

    captured = capsys.readouterr()
    assert exit_code == 0, captured
    page = PdfReader(output).pages[0]
    assert (round(page.mediabox.width), round(page.mediabox.height)) == (
        expected_size
    )
    assert get_image_corners(page) == expected_corners
    image = page.images[0].image
    assert image is not None
    assert image.format == "JPEG"  # embedded without re-encoding


@pytest.mark.parametrize(
    ("page_format", "expected_size"),
    [
        pytest.param("A4", (595.28, 841.89), id="a4-default-portrait"),
        pytest.param("a4-portrait", (595.28, 841.89), id="a4-portrait"),
        pytest.param("A4-landscape", (841.89, 595.28), id="a4-landscape"),
        pytest.param("Letter", (612.0, 792.0), id="letter"),
        pytest.param("letter-landscape", (792.0, 612.0), id="letter-land"),
        pytest.param("Legal", (612.0, 1008.0), id="legal"),
        pytest.param("B5", (498.90, 708.66), id="iso-b5"),
        pytest.param("c4-landscape", (918.43, 649.13), id="iso-c4-landscape"),
        pytest.param("210x297", (595.28, 841.89), id="custom-mm"),
        pytest.param("100.5x200.5", (284.88, 568.35), id="custom-float-mm"),
    ],
)
def test_x2pdf_format_sets_page_size(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    page_format: str,
    expected_size: tuple[float, float],
) -> None:
    """x2pdf --format sets the output page size for images and PDFs."""
    img = create_input_file(tmp_path, "img.jpg", [400])
    pdf_in = create_input_file(tmp_path, "doc.pdf", [300, 500])
    output = tmp_path / "out.pdf"

    exit_code = run_cli(
        [
            "x2pdf",
            str(img),
            str(pdf_in),
            "--format",
            page_format,
            "--output",
            str(output),
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0, captured
    pages = PdfReader(output).pages
    assert len(pages) == 3
    for page in pages:
        assert float(page.mediabox.width) == pytest.approx(
            expected_size[0], abs=0.1
        )
        assert float(page.mediabox.height) == pytest.approx(
            expected_size[1], abs=0.1
        )


def test_x2pdf_format_preserves_jpeg_and_exif(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    """x2pdf --format fits EXIF-rotated JPEGs without re-encoding."""
    photo = tmp_path / "photo.jpg"
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6
    Image.new("RGB", (400, 300), "white").save(photo, exif=exif)
    output = tmp_path / "out.pdf"

    exit_code = run_cli(
        ["x2pdf", str(photo), "--format", "A4", "--output", str(output)]
    )

    captured = capsys.readouterr()
    assert exit_code == 0, captured
    page = PdfReader(output).pages[0]
    assert float(page.mediabox.width) == pytest.approx(595.28, abs=0.1)
    assert float(page.mediabox.height) == pytest.approx(841.89, abs=0.1)
    image = page.images[0].image
    assert image is not None
    assert image.format == "JPEG"


@pytest.mark.parametrize(
    "bad_format",
    [
        pytest.param("unknown", id="unknown-name"),
        pytest.param("A11", id="out-of-range-iso"),
        pytest.param("A4-diagonal", id="bad-orientation"),
        pytest.param("0x297", id="zero-dimension"),
        pytest.param("210x", id="incomplete-custom"),
    ],
)
def test_x2pdf_invalid_format(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    bad_format: str,
) -> None:
    """x2pdf rejects invalid --format values with a CLI error."""
    img = create_input_file(tmp_path, "img.jpg", [200])
    output = tmp_path / "out.pdf"

    exit_code = run_cli(
        ["x2pdf", str(img), "--format", bad_format, "--output", str(output)]
    )

    captured = capsys.readouterr()
    assert exit_code != 0, captured
    assert not output.exists()
