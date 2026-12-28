"""Tests for the `pdf2md` command."""

import re
import sys
from contextlib import chdir
from io import BytesIO
from pathlib import Path

import pytest
from fpdf import FPDF
from PIL import Image
from pypdf import PdfReader, PdfWriter
from pypdf._page import ImageFile
from pypdf.generic import (
    ArrayObject,
    DecodedStreamObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NumberObject,
)
from pypdf.generic._font import Font, FontDescriptor

from pdfly._page_content import Style, get_page_content, get_style

from .conftest import PROJECT_ROOT, RESOURCES_ROOT, run_cli

SAMPLE_FILES = PROJECT_ROOT / "sample-files"
BODY = "This is some body text, which is what most of the page consists of."


def convert(pdf: Path, tmp_path: Path) -> str:
    output_dir = tmp_path / "out"
    assert run_cli(["pdf2md", str(pdf), "-o", str(output_dir)]) == 0
    return (output_dir / f"{pdf.stem}.md").read_text(encoding="utf-8")


def create_pdf() -> FPDF:
    pdf = FPDF(unit="pt")
    pdf.add_page()
    pdf.set_font("helvetica", size=10)
    return pdf


def save_pdf(pdf: FPDF, tmp_path: Path) -> Path:
    path = tmp_path / "input.pdf"
    pdf.output(str(path))
    return path


def convert_lines(
    lines: list[tuple[float, float, str]], tmp_path: Path, font: str = ""
) -> str:
    """Convert a page with the given strings and body text at the bottom."""
    pdf = create_pdf()
    if font:
        pdf.set_font(font, size=10)
    for x, y, text in lines:
        pdf.text(x, y, text)
    pdf.set_font("helvetica", size=10)
    pdf.text(50, 700, BODY)
    markdown = convert(save_pdf(pdf, tmp_path), tmp_path)
    assert markdown.endswith(f"\n\n{BODY}\n")
    return markdown.removesuffix(f"\n\n{BODY}\n")


def create_pdf_with_content(
    writer: PdfWriter,
    tmp_path: Path,
    content: bytes,
    xobjects: DictionaryObject,
) -> Path:
    """Create a PDF from a content stream and the XObjects that it paints."""
    page = writer.add_blank_page(300, 300)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    stream = DecodedStreamObject()
    stream.set_data(content)
    page[NameObject("/Contents")] = writer._add_object(stream)
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
            NameObject("/XObject"): xobjects,
        }
    )
    path = tmp_path / "input.pdf"
    writer.write(path)
    return path


def test_pdf2md_default_output(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """By default, pdf2md creates a folder that is named after the PDF."""
    pdf = SAMPLE_FILES / "003-pdflatex-image" / "pdflatex-image.pdf"

    with chdir(tmp_path):
        exit_code = run_cli(["pdf2md", str(pdf)])

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    assert "with 1 images." in captured.out
    output_dir = tmp_path / "pdflatex-image"
    markdown = (output_dir / "pdflatex-image.md").read_text(encoding="utf-8")
    assert markdown.startswith("# 1 Your Chapter\n\nLorem ipsum dolor")
    # The image stays between the two paragraphs that surround it
    assert "ea rebum.\n\n![](images/0000-0.jpg)\n\nStet clita" in markdown
    with Image.open(output_dir / "images" / "0000-0.jpg") as image:
        assert image.format == "JPEG"


def test_pdf2md_headings(tmp_path: Path) -> None:
    """Larger font sizes become headings, the largest one is level 1."""
    pdf = create_pdf()
    for size, y, text in (
        (24, 50, "Title of the"),
        (24, 78, "document"),
        (16, 120, "Section *1*"),
        (10, 140, BODY),
        (10, 152, BODY),
    ):
        pdf.set_font_size(size)
        pdf.text(50, y, text)

    markdown = convert(save_pdf(pdf, tmp_path), tmp_path)

    assert markdown == (
        f"# Title of the document\n\n## Section \\*1\\*\n\n{BODY} {BODY}\n"
    )


def test_pdf2md_text_styles(tmp_path: Path) -> None:
    """Bold, italic and monospaced words keep their style."""
    pdf = create_pdf()
    pdf.set_xy(50, 50)
    for family, style, text in (
        ("helvetica", "", f"{BODY} "),
        ("helvetica", "B", "bold "),
        ("helvetica", "I", "italic "),
        ("helvetica", "BI", "both "),
        ("courier", "", "code"),
        ("helvetica", "", " end"),
    ):
        pdf.set_font(family, style, size=10)
        pdf.write(12, text)

    markdown = convert(save_pdf(pdf, tmp_path), tmp_path)

    assert markdown == f"{BODY} **bold** *italic* ***both*** `code` end\n"


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(
            [(50, 50, "one"), (50, 62, "two")], "one two", id="same-paragraph"
        ),
        pytest.param(
            [(50, 50, "one"), (50, 62, "two"), (50, 84, "three")],
            "one two\n\nthree",
            id="larger-gap",
        ),
        pytest.param(
            [(50, 50, "one"), (65, 62, "two"), (50, 74, "three")],
            "one\n\ntwo three",
            id="indented-first-line",
        ),
        pytest.param(
            [(50, 50, "left"), (50, 62, "column"), (300, 50, "right")],
            "left column\n\nright",
            id="next-column",
        ),
        pytest.param(
            [(50, 50, "exam-"), (50, 62, "ple")], "example", id="hyphenated"
        ),
        pytest.param(
            [(50, 50, "Baden-"), (50, 62, "Baden")],
            "Baden- Baden",
            id="hyphen-before-capital-letter",
        ),
        pytest.param(
            [(50, 50, "one"), (70, 50, "word"), (90, 47, "2")],
            "one word2",
            id="superscript-stays-on-its-line",
        ),
        pytest.param(
            [
                (50, 50, "a"),
                (150, 50, "b"),
                (50, 62, "c"),
                (150, 62, "d"),
                (50, 74, "text"),
            ],
            "a b\\\nc d\n\ntext",
            id="table-rows",
        ),
        pytest.param(
            [(50, 50, "One ........ 1"), (50, 62, "Two ........ 2")],
            "One ........ 1\\\nTwo ........ 2",
            id="table-of-contents",
        ),
    ],
)
def test_pdf2md_paragraphs(
    tmp_path: Path, lines: list[tuple[float, float, str]], expected: str
) -> None:
    """The position of the lines decides what is one paragraph."""
    assert convert_lines(lines, tmp_path) == expected


@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        pytest.param(
            [(50, 50, "- one"), (60, 62, "more"), (50, 74, "- two")],
            "- one more\n- two",
            id="bullets",
        ),
        pytest.param(
            [(50, 50, "1."), (65, 50, "one"), (50, 62, "2) two")],
            "1. one\n2) two",
            id="numbers",
        ),
        pytest.param(
            [(80, 50, "- one"), (50, 62, "text")],
            "- one\n\ntext",
            id="text-after-list",
        ),
    ],
)
def test_pdf2md_lists(
    tmp_path: Path, lines: list[tuple[float, float, str]], expected: str
) -> None:
    """Lines that start with a bullet or a number become list items."""
    assert convert_lines(lines, tmp_path) == expected


def test_pdf2md_list_with_styled_text(tmp_path: Path) -> None:
    """The style of the text of a list item does not include its bullet."""
    pdf = create_pdf()
    pdf.text(50, 50, "-")
    pdf.set_font("helvetica", "B", size=10)
    pdf.text(60, 50, "bold")

    markdown = convert(save_pdf(pdf, tmp_path), tmp_path)

    assert markdown == "- **bold**\n"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("# no heading", "\\# no heading", id="heading"),
        pytest.param("> no quote", "\\> no quote", id="quote"),
        pytest.param("1984. A year", "1984\\. A year", id="long-number"),
        pytest.param("a * b [c] <d>", "a \\* b \\[c\\] \\<d>", id="inline"),
        pytest.param("_a_ snake_case", "\\_a\\_ snake_case", id="underscore"),
    ],
)
def test_pdf2md_escapes_text(tmp_path: Path, text: str, expected: str) -> None:
    """Characters of the text are not interpreted as Markdown."""
    assert convert_lines([(50, 50, text)], tmp_path) == expected


def test_pdf2md_code_block(tmp_path: Path) -> None:
    """Monospaced lines become a code block with indentation."""
    lines = [
        (50.0, 50.0, "def f():"),
        (74.0, 62.0, "return '```'"),
        (50.0, 86.0, "f()"),
    ]

    markdown = convert_lines(lines, tmp_path, font="courier")

    assert markdown == "````\ndef f():\n    return '```'\n\nf()\n````"


def test_pdf2md_monospaced_document(tmp_path: Path) -> None:
    """A document that only has a monospaced font is not one code block."""
    pdf = create_pdf()
    pdf.set_font("courier", size=10)
    pdf.text(50, 50, "A letter from a typewriter")

    markdown = convert(save_pdf(pdf, tmp_path), tmp_path)

    assert "```" not in markdown
    assert "A letter from a typewriter" in markdown


def test_pdf2md_multiple_columns(tmp_path: Path) -> None:
    """The columns of a page are not mixed."""
    pdf = SAMPLE_FILES / "026-latex-multicolumn" / "multicolumn.pdf"

    markdown = convert(pdf, tmp_path)

    assert markdown.startswith("# Two-Column Document with Lorem Ipsum\n")
    # Hyphenated at the end of a line in the left column
    assert "Curabitur dictum gravida mauris." in markdown
    assert "Finland 5.5 338,424 Helsinki Finnish, Swedish" in markdown


def test_pdf2md_rotated_pages(tmp_path: Path) -> None:
    """Text in every direction is converted."""
    pdf = SAMPLE_FILES / "015-arabic" / "habibi-rotated.pdf"

    markdown = convert(pdf, tmp_path)

    assert len(re.findall("habibi", markdown)) == 4
    assert len(markdown.split("\n\n")) == 4


def test_pdf2md_images(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Images go to their position, and repeated ones are written once."""
    pdf = create_pdf()
    pdf.text(50, 50, "above")
    pdf.image(RESOURCES_ROOT / "baleines.jpg", x=50, y=100, w=100)
    pdf.text(50, 300, "below")
    pdf.add_page()
    pdf.text(50, 50, "above")
    pdf.image(RESOURCES_ROOT / "pythonknight.png", x=50, y=400, w=100)
    pdf.image(RESOURCES_ROOT / "baleines.jpg", x=50, y=100, w=100)

    markdown = convert(save_pdf(pdf, tmp_path), tmp_path)

    assert markdown == (
        "above\n\n![](images/0000-0.jpg)\n\nbelow\n\n"
        "above\n\n![](images/0001-0.png)\n\n![](images/0000-0.jpg)\n"
    )
    assert "with 2 images." in " ".join(capsys.readouterr().out.split())
    names = {path.name for path in (tmp_path / "out" / "images").iterdir()}
    assert names == {"0000-0.jpg", "0001-0.png"}


@pytest.mark.parametrize(
    ("sample", "link"),
    [
        pytest.param(
            "007-imagemagick-images/imagemagick-CCITTFaxDecode.pdf",
            "![](images/0000-0.png)",
            id="tiff",
        ),
        pytest.param(
            "028-image-references-deduplication/wrong-references.pdf",
            "![](images/0002-0.png)",
            id="jpeg-2000",
        ),
        pytest.param(
            "008-reportlab-inline-image/inline-image.pdf",
            "![](images/0000-0.png)",
            id="inline-image",
        ),
    ],
)
def test_pdf2md_writes_web_images(
    tmp_path: Path, sample: str, link: str
) -> None:
    """Images are written in a format that browsers can show."""
    markdown = convert(SAMPLE_FILES / sample, tmp_path)

    assert link in markdown
    with Image.open(tmp_path / "out" / link[4:-1]) as image:
        assert image.format == "PNG"


@pytest.mark.parametrize("error", [None, ValueError("broken")], ids=str)
def test_pdf2md_skips_unreadable_images(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    error: Exception | None,
) -> None:
    """An unreadable image is skipped with a message, the text is kept."""

    def get_data(_image: ImageFile) -> None:
        if error is not None:
            raise error

    monkeypatch.setattr(ImageFile, "data", property(get_data))
    monkeypatch.setattr(ImageFile, "image", property(lambda _image: None))
    pdf = create_pdf()
    pdf.text(50, 50, "text")
    pdf.image(RESOURCES_ROOT / "baleines.jpg", x=50, y=100, w=100)

    markdown = convert(save_pdf(pdf, tmp_path), tmp_path)

    assert markdown == "text\n"
    assert not (tmp_path / "out" / "images").exists()
    assert "Skipped image 0000-0: " in capsys.readouterr().err


def test_pdf2md_converts_image_modes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Images with colors that PNG does not support are converted to RGB."""
    picture = Image.new("CMYK", (2, 2))
    data = BytesIO()
    picture.save(data, format="TIFF")
    monkeypatch.setattr(ImageFile, "name", "Im0.tiff")
    monkeypatch.setattr(ImageFile, "data", data.getvalue())
    monkeypatch.setattr(ImageFile, "image", picture)

    convert(RESOURCES_ROOT / "box.pdf", tmp_path)

    with Image.open(tmp_path / "out" / "images" / "0000-0.png") as image:
        assert image.mode == "RGB"


def test_pdf2md_form_xobjects(tmp_path: Path) -> None:
    """
    Text and images in a form XObject are placed on the page.

    The /Matrix of the form and the matrix at its Do are both applied (ISO
    32000-2:2020, 8.10.1).
    """
    writer = PdfWriter()
    image = DecodedStreamObject()
    image.set_data(b"\x00")
    image.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Image"),
            NameObject("/Width"): NumberObject(1),
            NameObject("/Height"): NumberObject(1),
            NameObject("/ColorSpace"): NameObject("/DeviceGray"),
            NameObject("/BitsPerComponent"): NumberObject(8),
        }
    )
    image_resources = DictionaryObject(
        {NameObject("/Im0"): writer._add_object(image)}
    )
    form = DecodedStreamObject()
    form.set_data(
        b"BT 10 0 Td (inner) Tj ET q 20 0 0 10 0 -20 cm /Im0 Do Q"
        b" BI /W 1 /H 1 /CS /G /BPC 8 ID \x00 EI"
    )
    form.update(
        {
            NameObject("/Type"): NameObject("/XObject"),
            NameObject("/Subtype"): NameObject("/Form"),
            NameObject("/Matrix"): ArrayObject(
                [FloatObject(value) for value in (2, 0, 0, 2, 0, 0)]
            ),
            NameObject("/Resources"): DictionaryObject(
                {NameObject("/XObject"): image_resources}
            ),
        }
    )
    pdf = create_pdf_with_content(
        writer,
        tmp_path,
        b"BT /F1 5 Tf ET q 1 0 0 1 100 200 cm /Fm0 Do Q Do",
        DictionaryObject({NameObject("/Fm0"): writer._add_object(form)}),
    )

    content = get_page_content(PdfReader(pdf).pages[0])

    assert [(span.text, span.start, span.size) for span in content.spans] == [
        ("inner", (120, 200), 10)
    ]
    assert [placed.corners for placed in content.images] == [
        [(100, 160), (140, 160), (100, 180), (140, 180)]
    ]


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        pytest.param(
            b"BT /F1 10 Tf [(one) -300 (word)] TJ ET",
            "one word",
            id="gap-in-tj-array",
        ),
        pytest.param(
            b"BT /F1 10 Tf [(ker) 20 (ning)] TJ ET", "kerning", id="kerning"
        ),
        pytest.param(b"BT /F1 10 Tf 5 Tj (text) Tj ET", "text", id="number"),
        pytest.param(b"BT /F1 10 Tf () Tj ( ) Tj ET", "", id="no-text"),
        pytest.param(
            b"BT /F1 10 Tf 0 0 0 0 9 9 Tm (a) Tj 0 0 0 0 9 5 Tm (b) Tj ET",
            "a\n\nb",
            id="no-size",
        ),
    ],
)
def test_pdf2md_content_streams(
    tmp_path: Path, content: bytes, expected: str
) -> None:
    """Strings are joined to words by their distance."""
    pdf = create_pdf_with_content(
        PdfWriter(), tmp_path, content, DictionaryObject()
    )

    assert convert(pdf, tmp_path) == f"{expected}\n"


@pytest.mark.parametrize(
    ("font", "expected"),
    [
        pytest.param(Font("/ABCDEF+CMBX12", ""), Style(bold=True), id="cmbx"),
        pytest.param(Font("/CMSL10", ""), Style(italic=True), id="cmsl"),
        pytest.param(Font("/CMTT10", ""), Style(monospaced=True), id="cmtt"),
        pytest.param(
            Font("/X", "", font_descriptor=FontDescriptor(weight="700")),
            Style(bold=True),
            id="weight",
        ),
        pytest.param(
            Font(
                "/X",
                "",
                font_descriptor=FontDescriptor(flags=1 | 1 << 6 | 1 << 18),
            ),
            Style(bold=True, italic=True, monospaced=True),
            id="flags",
        ),
        pytest.param(Font("/Times-Roman", ""), Style(), id="regular"),
    ],
)
def test_get_style(font: Font, expected: Style) -> None:
    """
    The style of a font is read from its name and its descriptor.

    The flags are defined in ISO 32000-2:2020, Table 121.
    """
    assert get_style(font) == expected


def test_pdf2md_output_is_a_file(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """A PDF without file extension does not collide with its output."""
    (tmp_path / "doc").write_bytes((RESOURCES_ROOT / "box.pdf").read_bytes())

    with chdir(tmp_path):
        exit_code = run_cli(["pdf2md", "doc"])

    assert exit_code == 1
    assert "doc is not a folder" in capsys.readouterr().err


def test_pdf2md_encrypted_pdf_creates_no_folder(tmp_path: Path) -> None:
    """No folder is created if the PDF needs a password."""
    pdf = (
        SAMPLE_FILES
        / "005-libreoffice-writer-password"
        / "libreoffice-writer-password.pdf"
    )

    exit_code = run_cli(["pdf2md", str(pdf), "-o", str(tmp_path / "out")])

    assert exit_code == 1
    assert not (tmp_path / "out").exists()


def test_pdf2md_needs_new_pypdf(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """With an old version of pypdf, pdf2md asks for a newer one."""
    monkeypatch.delitem(sys.modules, "pdfly._page_content")
    monkeypatch.setitem(
        sys.modules, "pypdf._text_extraction._interpreter", None
    )

    with chdir(tmp_path):
        exit_code = run_cli(["pdf2md", str(RESOURCES_ROOT / "box.pdf")])

    assert exit_code == 1
    assert "newer than 7.4.2" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []
