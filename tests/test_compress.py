"""Tests for the `compress` command."""

from pathlib import Path

import pytest
from fpdf import FPDF
from pypdf import PdfReader, PdfWriter
from typer.testing import CliRunner

from pdfly.cli import entry_point

from .conftest import (
    DOCUMENT_PARTS_SAMPLES,
    RESOURCES_ROOT,
    get_document_parts,
)

runner = CliRunner()


@pytest.mark.parametrize(
    "input_pdf_filepath",
    [
        pytest.param(path, id=path.stem)
        for path in sorted(RESOURCES_ROOT.glob("*.pdf"))
    ],
)
def test_compress_sample_files(
    input_pdf_filepath: Path, tmp_path: Path
) -> None:
    """Compress writes a PDF and reports the sizes for every resource file."""
    output_pdf_filepath = tmp_path / "compressed_output.pdf"

    result = runner.invoke(
        entry_point,
        ["compress", str(input_pdf_filepath), str(output_pdf_filepath)],
    )

    assert result.exit_code == 0, (
        f"Compression failed for {input_pdf_filepath}: {result.output}"
    )

    assert output_pdf_filepath.exists(), (
        f"Output PDF {output_pdf_filepath} does not exist."
    )

    # Verify output file is a valid PDF
    with open(output_pdf_filepath, "rb") as f:
        content = f.read()
        assert content.startswith(b"%PDF-"), (
            f"Output is not a valid PDF file: {output_pdf_filepath}"
        )

    original_size = input_pdf_filepath.stat().st_size
    final_size = output_pdf_filepath.stat().st_size
    assert f"Original Size  : {original_size:,}" in result.output
    assert f"Final Size     : {final_size:,} (" in result.output


def test_compress_no_compression_when_larger(tmp_path: Path) -> None:
    """
    Compress never writes a file that is larger than the original.

    If compressing would increase the size, the original file is copied.
    """
    # Create a small PDF that might not compress well

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    pdf.cell(
        200, 10, text="Short text", new_x="LMARGIN", new_y="NEXT", align="C"
    )

    input_pdf = tmp_path / "small.pdf"
    pdf.output(input_pdf)

    output_pdf = tmp_path / "compressed.pdf"

    result = runner.invoke(
        entry_point,
        ["compress", str(input_pdf), str(output_pdf)],
    )

    assert result.exit_code == 0

    if "No compression applied" in result.output:
        # If compression would make file larger, ensure original is copied
        assert input_pdf.stat().st_size == output_pdf.stat().st_size
        assert "would increase size" in result.output
    else:
        # If compression worked, ensure it's actually smaller or same size
        assert output_pdf.stat().st_size <= input_pdf.stat().st_size


def test_compress_file_integrity(tmp_path: Path) -> None:
    """Compressed files keep their pages and text."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    pdf.cell(
        200,
        10,
        text="Test PDF for compression",
        new_x="LMARGIN",
        new_y="NEXT",
        align="C",
    )
    pdf.cell(
        200,
        10,
        text="This is a test document.",
        new_x="LMARGIN",
        new_y="NEXT",
        align="L",
    )
    pdf.add_page()
    pdf.cell(
        200,
        10,
        text="Second page content",
        new_x="LMARGIN",
        new_y="NEXT",
        align="C",
    )

    input_pdf = tmp_path / "test.pdf"
    pdf.output(input_pdf)

    output_pdf = tmp_path / "compressed.pdf"

    result = runner.invoke(
        entry_point,
        ["compress", str(input_pdf), str(output_pdf)],
    )

    assert result.exit_code == 0

    reader = PdfReader(str(output_pdf))
    assert len(reader.pages) == 2

    page1_text = reader.pages[0].extract_text()
    page2_text = reader.pages[1].extract_text()

    assert "Test PDF for compression" in page1_text
    assert "Second page content" in page2_text


def test_compress_same_input_output_not_allowed(tmp_path: Path) -> None:
    """
    Compress exits with code 0 or 1 if the output file is the input file.

    The file is overwritten if compressing makes it smaller. Otherwise, copying
    the original file onto itself fails.
    """
    input_pdf = tmp_path / "test.pdf"

    # Create a simple PDF

    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    pdf.cell(200, 10, text="Test", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.output(input_pdf)

    # Try to compress to the same file (should work but might not compress)
    result = runner.invoke(
        entry_point,
        ["compress", str(input_pdf), str(input_pdf)],
    )

    assert result.exit_code in [0, 1]  # 0 for success, 1 for error


def test_compress_preserves_metadata(tmp_path: Path) -> None:
    """Compress keeps the title, author and subject of the document."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    pdf.cell(
        200, 10, text="Test document", new_x="LMARGIN", new_y="NEXT", align="C"
    )

    # Set some metadata
    pdf.set_title("Test Title")
    pdf.set_author("Test Author")
    pdf.set_subject("Test Subject")

    input_pdf = tmp_path / "metadata.pdf"
    pdf.output(input_pdf)

    output_pdf = tmp_path / "compressed.pdf"

    result = runner.invoke(
        entry_point,
        ["compress", str(input_pdf), str(output_pdf)],
    )

    assert result.exit_code == 0

    reader = PdfReader(str(output_pdf))
    metadata = reader.metadata

    assert metadata is not None
    assert metadata.get("/Title") == "Test Title"
    assert metadata.get("/Author") == "Test Author"
    assert metadata.get("/Subject") == "Test Subject"


def test_compress_pdf_without_metadata(tmp_path: Path) -> None:
    """Compress can shrink a PDF that has no metadata."""
    pdf = FPDF()
    pdf.set_compression(False)
    pdf.add_page()
    pdf.set_font("helvetica")
    pdf.multi_cell(w=0, text="Some text to compress. " * 50)
    input_pdf = tmp_path / "no-metadata.pdf"
    pdf.output(input_pdf)
    writer = PdfWriter(clone_from=input_pdf)
    writer.metadata = None
    writer.write(input_pdf)
    assert PdfReader(input_pdf).metadata is None
    output_pdf = tmp_path / "out.pdf"

    result = runner.invoke(
        entry_point, ["compress", str(input_pdf), str(output_pdf)]
    )

    assert result.exit_code == 0, result.output
    assert output_pdf.stat().st_size < input_pdf.stat().st_size
    reader = PdfReader(output_pdf)
    assert len(reader.pages) == 1
    assert "Some text to compress." in reader.pages[0].extract_text()


@pytest.mark.parametrize("input_pdf", DOCUMENT_PARTS_SAMPLES)
def test_compress_keeps_document_parts(
    input_pdf: Path, tmp_path: Path
) -> None:
    """
    Compress keeps form fields, bookmarks and attachments.

    compress only changes the pages. The rest of the document catalog, such
    as /AcroForm, /Outlines and the embedded files in /Names, must be kept.
    """
    output_pdf = tmp_path / "out.pdf"
    expected = get_document_parts(input_pdf)
    assert any(expected), "the sample has no form, outline or attachment"

    result = runner.invoke(
        entry_point, ["compress", str(input_pdf), str(output_pdf)]
    )

    assert result.exit_code == 0, result.output
    assert get_document_parts(output_pdf) == expected
