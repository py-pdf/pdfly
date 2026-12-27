"""
Every CLI command is called here with a typer CliRunner.

Here should only be end-to-end tests.
"""

from pathlib import Path

import pytest
from fpdf import FPDF
from PIL import ExifTags, Image
from pypdf import PageObject, PdfReader, PdfWriter
from pypdf.generic import RectangleObject

from .conftest import plain, run_cli


def test_x2pdf_succeed_to_convert_jpg(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            "sample-files/003-pdflatex-image/page-0-Im1.jpg",
            "--output",
            str(output),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    assert captured.out == ""
    assert output.exists()


def test_x2pdf_succeed_to_embed_pdfs(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            "sample-files/001-trivial/minimal-document.pdf",
            "sample-files/002-trivial-libre-office-writer/002-trivial-libre-office-writer.pdf",
            "--output",
            str(output),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    assert captured.out == ""
    assert output.exists()


def test_x2pdf_fail_to_open_file(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange & Act
    exit_code = run_cli(
        [
            "x2pdf",
            "NonExistingFile",
            "--output",
            str(tmp_path / "out.pdf"),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 1, captured
    assert "No such file or directory" in captured.out


def test_x2pdf_fail_to_convert(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange & Act
    exit_code = run_cli(
        [
            "x2pdf",
            "README.md",
            "--output",
            str(tmp_path / "out.pdf"),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 1, captured
    assert "Error: Could not convert 'README.md' to a PDF" in captured.out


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


def get_image_matrices(page: PageObject) -> list[list[float]]:
    """Return the current transformation matrix for each image on the page."""
    matrices: list[list[float]] = []

    def visitor(
        operator: bytes, _args: list[object], cm: list[float], _tm: list[float]
    ) -> None:
        if operator == b"Do":
            matrices.append(cm)

    page.extract_text(visitor_operand_before=visitor)
    return matrices


def get_image_corners(page: PageObject) -> tuple[str, str]:
    """
    Return where the top left and top right corner of the image are on the page.

    An image is drawn into the unit square, with its top row at y=1. The
    current transformation matrix places that square on the page.
    """
    a, b, c, d, e, f = get_image_matrices(page)[0]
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
    "layout",
    ["0x2", "2x0", "-1x2", "2x", "abc", "2x2x2", "1\u0662x2"],
)
def test_x2pdf_rejects_invalid_layout(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    layout: str,
) -> None:
    # Arrange
    input_file = create_input_file(tmp_path, "1.jpg", [100])
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            str(input_file),
            "--layout",
            layout,
            "--output",
            str(output),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 2, captured
    assert "COLSxROWS" in plain(captured.err)
    assert not output.exists()


@pytest.mark.parametrize(
    ("layout", "num_inputs", "expected_pages", "expected_size"),
    [
        pytest.param("2x2", 4, 1, (200, 100), id="2x2"),
        pytest.param("3x3", 9, 1, (300, 150), id="3x3"),
        pytest.param("1x2", 2, 1, (100, 100), id="1x2"),
        pytest.param("2x1", 2, 1, (200, 50), id="2x1"),
        pytest.param("1x1", 2, 2, (100, 50), id="1x1"),
        pytest.param("2X2", 4, 1, (200, 100), id="uppercase-X"),
        pytest.param("4x2", 8, 1, (400, 100), id="4x2"),
    ],
)
def test_x2pdf_layout_page_count_and_size(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    layout: str,
    num_inputs: int,
    expected_pages: int,
    expected_size: tuple[int, int],
) -> None:
    # Arrange
    inputs = [
        create_input_file(tmp_path, f"{i}.png", [100])
        for i in range(num_inputs)
    ]
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            *map(str, inputs),
            "--layout",
            layout,
            "--output",
            str(output),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    reader = PdfReader(output)
    assert len(reader.pages) == expected_pages
    page = reader.pages[0]
    assert page_size(page) == expected_size


def get_image_rects(
    page: PageObject,
) -> list[tuple[int, int, int, int]]:
    """Return rounded (x0, y0, width, height) for each image on the page."""
    rects: list[tuple[int, int, int, int]] = []
    for a, b, c, d, e, f in get_image_matrices(page):
        xs = (e, e + a, e + c, e + a + c)
        ys = (f, f + b, f + d, f + b + d)
        rects.append(
            (
                round(min(xs)),
                round(min(ys)),
                round(max(xs) - min(xs)),
                round(max(ys) - min(ys)),
            )
        )
    return rects


def page_size(page: PageObject) -> tuple[int, int]:
    return (round(page.mediabox.width), round(page.mediabox.height))


def test_x2pdf_layout_reading_order_and_centering(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange: 4 images with distinct widths so each cell identifies its input
    sizes = [(100, 40), (200, 100), (150, 60), (80, 80)]
    inputs = []
    for i, size in enumerate(sizes):
        filepath = tmp_path / f"{i}.png"
        Image.new("RGB", size, "white").save(filepath)
        inputs.append(filepath)
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            *map(str, inputs),
            "--layout",
            "2x2",
            "--output",
            str(output),
        ]
    )

    # Assert: cell size is (max_w=200, max_h=100), output is 400x200
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    page = PdfReader(output).pages[0]
    assert page_size(page) == (400, 200)
    assert get_image_rects(page) == [
        (50, 130, 100, 40),  # row 0, col 0 (top-left, centered)
        (200, 100, 200, 100),  # row 0, col 1 (top-right, fills cell)
        (25, 20, 150, 60),  # row 1, col 0 (bottom-left, centered)
        (260, 10, 80, 80),  # row 1, col 1 (bottom-right, centered)
    ]


def test_x2pdf_layout_partial_last_page(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange: 5 pages with 2x2 leaves 1 page on the second output sheet
    inputs = [create_input_file(tmp_path, f"{i}.png", [100]) for i in range(5)]
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            *map(str, inputs),
            "--layout",
            "2x2",
            "--output",
            str(output),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    reader = PdfReader(output)
    assert len(reader.pages) == 2
    last_page = reader.pages[1]
    assert page_size(last_page) == (200, 100)
    assert get_image_rects(last_page) == [
        (0, 50, 100, 50)
    ]  # top-left cell only


def test_x2pdf_layout_mixed_inputs_and_per_page_sizing(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange: 1 image (100x50) + 1 PDF with 2 pages (200x50, 120x50) + 1 image (80x50)
    # + 1 image (300x50) -> page 1 cell=(200, 50), page 2 cell=(300, 50)
    img1 = create_input_file(tmp_path, "1.png", [100])
    pdf = create_input_file(tmp_path, "doc.pdf", [200, 120])
    img2 = create_input_file(tmp_path, "2.png", [80])
    img3 = create_input_file(tmp_path, "3.png", [300])
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            str(img1),
            str(pdf),
            str(img2),
            str(img3),
            "--layout",
            "2x2",
            "--output",
            str(output),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    reader = PdfReader(output)
    assert len(reader.pages) == 2
    assert page_size(reader.pages[0]) == (400, 100)
    assert page_size(reader.pages[1]) == (600, 100)


def test_x2pdf_layout_preserves_exif_orientation_and_jpeg(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange: orientation 6 rotates 400x300 stored pixels into 300x400 upright
    rotated = tmp_path / "rotated.jpg"
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6
    Image.new("RGB", (400, 300), "white").save(rotated, exif=exif)
    upright = tmp_path / "upright.jpg"
    Image.new("RGB", (300, 400), "white").save(upright)
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            str(rotated),
            str(upright),
            "--layout",
            "2x1",
            "--output",
            str(output),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    page = PdfReader(output).pages[0]
    assert page_size(page) == (600, 400)
    assert get_image_rects(page) == [
        (0, 0, 300, 400),
        (300, 0, 300, 400),
    ]
    assert len(page.images) == 2
    for img in page.images:
        assert img.image is not None
        assert img.image.format == "JPEG"


def test_x2pdf_layout_handles_rotated_pdf_page(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange: a 200x50 PDF page rotated 90 degrees displays as 50x200
    raw = create_input_file(tmp_path, "raw.pdf", [200])
    rotated_pdf = tmp_path / "rotated.pdf"
    writer = PdfWriter(clone_from=raw)
    writer.pages[0].rotate(90)
    writer.write(rotated_pdf)
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            str(rotated_pdf),
            "--layout",
            "2x1",
            "--output",
            str(output),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    page = PdfReader(output).pages[0]
    assert page_size(page) == (100, 200)


def test_x2pdf_layout_uses_cropbox_for_cropped_pdf_page(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange: mediabox is 200x50, cropbox is 100x30 at offset (20, 10)
    raw = create_input_file(tmp_path, "raw.pdf", [200])
    cropped_pdf = tmp_path / "cropped.pdf"
    writer = PdfWriter(clone_from=raw)
    writer.pages[0].cropbox = RectangleObject((20, 10, 120, 40))
    writer.write(cropped_pdf)
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            str(cropped_pdf),
            "--layout",
            "2x1",
            "--output",
            str(output),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    page = PdfReader(output).pages[0]
    assert page_size(page) == (200, 30)


def test_x2pdf_layout_skips_invalid_file_and_lays_out_rest(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # Arrange
    img1 = create_input_file(tmp_path, "1.png", [100])
    img2 = create_input_file(tmp_path, "2.png", [100])
    output = tmp_path / "out.pdf"

    # Act
    exit_code = run_cli(
        [
            "x2pdf",
            str(img1),
            "README.md",
            str(img2),
            "--layout",
            "2x1",
            "--output",
            str(output),
        ]
    )

    # Assert
    captured = capsys.readouterr()
    assert exit_code == 1, captured
    assert "Error: Could not convert 'README.md' to a PDF" in captured.out
    reader = PdfReader(output)
    assert len(reader.pages) == 1
    assert page_size(reader.pages[0]) == (200, 50)
    assert get_image_rects(reader.pages[0]) == [
        (0, 0, 100, 50),
        (100, 0, 100, 50),
    ]
