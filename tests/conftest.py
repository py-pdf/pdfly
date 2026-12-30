"""Utilities and fixtures that are available automatically for all tests."""

import re
from collections.abc import Sequence
from pathlib import Path
from types import SimpleNamespace

import pytest
from fpdf import FPDF
from pypdf import PageObject, PdfReader
from pypdf.generic import Destination

from pdfly.cli import entry_point

TESTS_ROOT = Path(__file__).parent.resolve()
PROJECT_ROOT = TESTS_ROOT.parent
RESOURCES_ROOT = PROJECT_ROOT / "resources"


ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;]*m")
BOX_DRAWING = re.compile("[\u2500-\u257f]")  # the borders of Typer's messages


def plain(text: str) -> str:
    """
    Remove the colors, borders and line wrapping of the output of Typer.

    On GitHub Actions, Typer colors its error messages, which splits
    the text, e.g. "--output", with escape codes.
    """
    return " ".join(BOX_DRAWING.sub(" ", ANSI_ESCAPE.sub("", text)).split())


# Sample files with document parts outside the pages, which commands that
# change the pages must keep
DOCUMENT_PARTS_SAMPLES = [
    pytest.param(
        PROJECT_ROOT
        / "sample-files/012-libreoffice-form/libreoffice-form.pdf",
        id="form-fields",
    ),
    pytest.param(
        PROJECT_ROOT
        / "sample-files/014-outlines/mistitled_outlines_example.pdf",
        id="outline",
    ),
    pytest.param(
        PROJECT_ROOT / "sample-files/025-attachment/with-attachment.pdf",
        id="attachment",
    ),
]


# Wrong page ranges for the commands with --human-readable, and a part of the
# error message
INVALID_HUMAN_READABLE_RANGES = [
    pytest.param("0", "page numbers start at 1", id="page-zero"),
    pytest.param("0-3", "page numbers start at 1", id="range-from-page-zero"),
    pytest.param("1,0", "page numbers start at 1", id="page-zero-in-list"),
    pytest.param("11-6", "11-6 is reversed", id="reversed-range"),
    pytest.param("1,11-6", "11-6 is reversed", id="reversed-range-in-list"),
    pytest.param("1-", "valid page range", id="open-ended-dash"),
    pytest.param("5:", "valid page range", id="colon"),
    pytest.param("-1", "valid page range", id="negative-number"),
    pytest.param("1,,2", "valid page range", id="empty-list-item"),
    pytest.param("1,", "valid page range", id="trailing-comma"),
    pytest.param("1-2-3", "valid page range", id="three-dashed-numbers"),
    pytest.param("1, 2", "valid page range", id="space-after-comma"),
    pytest.param(" 1", "valid page range", id="leading-space"),
    pytest.param("a", "valid page range", id="letter"),
]


def get_outline_titles(outline: Sequence[object]) -> list[str | None]:
    titles: list[str | None] = []
    for item in outline:
        if isinstance(item, Destination):
            titles.append(item.title)
        elif isinstance(item, list):
            titles.extend(get_outline_titles(item))
    return titles


def get_document_parts(
    path: Path,
) -> tuple[list[str], list[str | None], list[str]]:
    """Return the form field names, outline titles and attachment names."""
    reader = PdfReader(path)
    return (
        sorted(reader.get_fields() or {}),
        get_outline_titles(reader.outline),
        sorted(reader.attachments),
    )


def patch_images_without_data(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    Make every page report one image whose data pypdf could not read.

    Since pypdf 7.4.0, ImageFile.data is typed as bytes | None. pypdf does
    not return None for any known PDF yet, so the image is simulated.
    """
    image = SimpleNamespace(name="Im0.png", data=None)
    monkeypatch.setattr(PageObject, "images", property(lambda _page: [image]))


def run_cli(args: list[str]) -> int | str | None:
    try:
        entry_point(args)
        return None
    except SystemExit as error:
        return error.code


@pytest.fixture
def two_pages_pdf_filepath(tmp_path: Path) -> Path:
    """A PDF with 2 pages, and a different image on each page"""
    # Note: prior to v2.7.9, fpdf2 produced incorrect /Resources dicts for each page (cf. fpdf2 PR #1133),
    # leading to an "abnormal" two_pages.pdf generated there, and for test_cat_subset_ensure_reduced_size() to fail.
    pdf = FPDF()
    pdf.add_page()
    pdf.image(RESOURCES_ROOT / "baleines.jpg")
    pdf.add_page()
    pdf.image(RESOURCES_ROOT / "pythonknight.png")
    pdf_filepath = tmp_path / "two_pages.pdf"
    pdf.output(pdf_filepath)
    return pdf_filepath


@pytest.fixture
def pdf_file_100(tmp_path: Path) -> Path:
    """A PDF with 100 pages; each has only the page index on it."""
    pdf = FPDF()

    for i in range(100):
        pdf.add_page()
        pdf.set_font("helvetica", size=12)
        pdf.cell(
            200, 10, text=f"{i}", new_x="LMARGIN", new_y="NEXT", align="C"
        )

    pdf_filepath = tmp_path / "pdf_file_100.pdf"
    pdf.output(pdf_filepath)
    return pdf_filepath


@pytest.fixture
def pdf_file_abc(tmp_path: Path) -> Path:
    """A PDF with 100 pages; each has only the page index on it."""
    pdf = FPDF()

    for char in [chr(i) for i in range(ord("a"), ord("z") + 1)]:
        pdf.add_page()
        pdf.set_font("helvetica", size=12)
        pdf.cell(
            200, 10, text=f"{char}", new_x="LMARGIN", new_y="NEXT", align="C"
        )

    pdf_filepath = tmp_path / "abc.pdf"
    pdf.output(pdf_filepath)
    return pdf_filepath
