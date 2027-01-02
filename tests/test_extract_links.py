import json
from contextlib import chdir
from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.annotations import Link

from .conftest import RESOURCES_ROOT, run_cli


def test_extract_links(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Extract-links prints the URIs of the links in a PDF."""
    with chdir(tmp_path):
        run_cli(
            [
                "extract-links",
                str(RESOURCES_ROOT / "GeoBase_NHNC1_Data_Model_UML_EN.pdf"),
            ]
        )
    captured = capsys.readouterr()
    assert not captured.err
    assert "mailto:geoginfo@RNCan.gc.ca" in captured.out


def test_extract_links_json(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Extract-links can print all links as JSON."""
    with chdir(tmp_path):
        run_cli(
            [
                "extract-links",
                "--format",
                "json",
                str(RESOURCES_ROOT / "GeoBase_NHNC1_Data_Model_UML_EN.pdf"),
            ]
        )
    captured = capsys.readouterr()
    assert not captured.err
    links = json.loads(captured.out)
    assert len(links) == 2


def test_extract_links_keeps_first_rect_per_page(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """
    A URI that is linked repeatedly on a page is listed once for that page.

    The entry has the rectangle of the first link to that URI on the page.
    """
    pdf = tmp_path / "links.pdf"
    writer = PdfWriter()
    uri = "https://example.com/"
    for _ in range(2):
        writer.add_blank_page(width=200, height=200)
    for page, x in ((0, 10), (0, 40), (1, 70)):
        writer.add_annotation(page, Link(rect=(x, 10, x + 20, 30), url=uri))
    writer.write(pdf)

    run_cli(["extract-links", "--format", "json", str(pdf)])

    assert json.loads(capsys.readouterr().out) == [
        {"uri": uri, "page": 1, "rect": [10, 10, 30, 30]},
        {"uri": uri, "page": 2, "rect": [70, 10, 90, 30]},
    ]
