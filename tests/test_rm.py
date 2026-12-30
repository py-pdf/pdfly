"""Tests for the `rm` command."""

from contextlib import chdir
from pathlib import Path

import pytest
from _pytest.capture import CaptureFixture
from pypdf import PdfReader

from .conftest import (
    INVALID_HUMAN_READABLE_RANGES,
    RESOURCES_ROOT,
    plain,
    run_cli,
)
from .test_cat import extract_embedded_images, extract_text_pages


def test_rm_incorrect_number_of_args(
    capsys: CaptureFixture[str], tmp_path: Path
) -> None:
    """Rm reports a missing page range as a usage error."""
    with chdir(tmp_path):
        exit_code = run_cli(["rm", str(RESOURCES_ROOT / "box.pdf")])
    assert exit_code == 2
    captured = capsys.readouterr()
    assert "Missing" in captured.err


@pytest.mark.parametrize(
    ("page_ranges", "expected_pages"),
    [
        pytest.param([":6", "7:"], ["7"], id="help-example-keep-page-seven"),
        pytest.param(["1:3", "5"], ["1", "4", "5", "7", "8"], id="two-ranges"),
        pytest.param(["::2", "1::2"], [], id="ranges-that-cover-every-page"),
    ],
)
def test_rm_several_ranges_of_one_file(
    tmp_path: Path, page_ranges: list[str], expected_pages: list[str]
) -> None:
    """
    Rm removes all page ranges given for one file from a single copy of it.

    Before, rm wrote one copy of the file per page range, each copy missing
    only that range.
    """
    output_pdf = tmp_path / "out.pdf"

    exit_code = run_cli(
        [
            "rm",
            str(RESOURCES_ROOT / "input8.pdf"),
            *page_ranges,
            "-o",
            str(output_pdf),
        ]
    )

    assert exit_code == 0
    pages = [
        page.extract_text().strip() for page in PdfReader(output_pdf).pages
    ]
    assert pages == expected_pages


@pytest.mark.parametrize(
    ("args", "expected_pages"),
    [
        pytest.param(
            ["rm", "-o", "doc.pdf", "doc.pdf", "--", "-1"], 7, id="rm"
        ),
        pytest.param(
            ["cat", "-o", "doc.pdf", "doc.pdf", "doc.pdf"], 16, id="cat"
        ),
    ],
)
def test_output_is_input(
    tmp_path: Path, args: list[str], expected_pages: int
) -> None:
    """Rm and cat can write back to a file they read."""
    pdf = tmp_path / "doc.pdf"
    pdf.write_bytes((RESOURCES_ROOT / "input8.pdf").read_bytes())

    with chdir(tmp_path):
        exit_code = run_cli(args)

    assert exit_code == 0
    assert len(PdfReader(pdf).pages) == expected_pages


@pytest.mark.parametrize(
    "page_range",
    [
        pytest.param("a", id="letter"),
        pytest.param("-", id="only-dash"),
        pytest.param("1-", id="open-ended-dash"),
        pytest.param("1-1-1", id="three-dashed-numbers"),
        pytest.param("1:1:1:1", id="four-slice-parts"),
    ],
)
def test_rm_subset_invalid_args(
    capsys: CaptureFixture[str], tmp_path: Path, page_range: str
) -> None:
    """Rm rejects malformed page ranges with an error message."""
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "rm",
                str(RESOURCES_ROOT / "jpeg.pdf"),
                page_range,
                "--output",
                "./out.pdf",
            ]
        )
    captured = capsys.readouterr()
    assert exit_code == 2, captured
    assert "Error: invalid file path or page range provided" in captured.out


def test_rm_subset_warn_on_missing_pages(
    capsys: CaptureFixture[str], tmp_path: Path
) -> None:
    """Rm warns about a page number that the file does not have."""
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "rm",
                str(RESOURCES_ROOT / "jpeg.pdf"),
                "2",
                "--output",
                "./out.pdf",
            ]
        )
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    assert "WARN" in captured.err


def test_rm_subset_ensure_reduced_size(
    tmp_path: Path, two_pages_pdf_filepath: Path
) -> None:
    """Rm removes a single page from a file with one image per page."""
    exit_code = run_cli(
        [
            "rm",
            str(two_pages_pdf_filepath),
            "0",
            "--output",
            str(tmp_path / "page1.pdf"),
        ]
    )
    assert exit_code == 0
    # The extracted PDF should only contain ONE image:
    embedded_images = extract_embedded_images(tmp_path / "page1.pdf")
    assert len(embedded_images) == 1

    exit_code = run_cli(
        [
            "rm",
            str(two_pages_pdf_filepath),
            "1",
            "--output",
            str(tmp_path / "page2.pdf"),
        ]
    )
    assert exit_code == 0
    # The extracted PDF should only contain ONE image:
    embedded_images = extract_embedded_images(tmp_path / "page2.pdf")
    assert len(embedded_images) == 1


def test_rm_combine_files(
    pdf_file_100: Path,
    pdf_file_abc: Path,
    tmp_path: Path,
    capsys: CaptureFixture[str],
) -> None:
    """Rm combines the remaining pages of several files in the given order."""
    with chdir(tmp_path):
        output_pdf_path = tmp_path / "out.pdf"

        # Run pdfly rm command
        exit_code = run_cli(
            [
                "rm",
                str(pdf_file_100),
                "1:10:2",
                str(pdf_file_abc),
                "::2",
                str(pdf_file_abc),
                "1::2",
                "--output",
                str(output_pdf_path),
            ]
        )
        captured = capsys.readouterr()

        # Check if the command was successful
        assert exit_code == 0, captured.out

        # Extract text from the original and modified PDFs
        extracted_pages = []
        reader = PdfReader(output_pdf_path)
        extracted_pages = [page.extract_text() for page in reader.pages]

        # Compare the extracted text
        l1 = [str(el) for el in list(range(0, 10, 2)) + list(range(10, 100))]
        assert extracted_pages == l1 + [
            "b",
            "d",
            "f",
            "h",
            "j",
            "l",
            "n",
            "p",
            "r",
            "t",
            "v",
            "x",
            "z",
            "a",
            "c",
            "e",
            "g",
            "i",
            "k",
            "m",
            "o",
            "q",
            "s",
            "u",
            "w",
            "y",
        ]


@pytest.mark.parametrize(
    ("page_range", "expected"),
    [
        pytest.param(
            "22", [str(el) for el in range(100) if el != 22], id="single-page"
        ),
        pytest.param(
            "0:3", [str(el) for el in range(3, 100)], id="start-and-stop"
        ),
        pytest.param(":3", [str(el) for el in range(3, 100)], id="stop-only"),
        pytest.param(":", [], id="all-pages"),
        pytest.param("5:", ["0", "1", "2", "3", "4"], id="start-only"),
        pytest.param(
            "::2",
            [str(el) for el in list(range(100))[1::2]],
            id="every-second-page",
        ),
        pytest.param(
            "1:10:2",
            [str(el) for el in list(range(0, 10, 2)) + list(range(10, 100))],
            id="start-stop-and-step",
        ),
        pytest.param("::1", [], id="step-of-one"),
        pytest.param("::-1", [], id="reversed"),
    ],
)
def test_rm_commands(
    capsys: CaptureFixture[str],
    pdf_file_100: Path,
    tmp_path: Path,
    page_range: str,
    expected: list[str],
) -> None:
    """Rm removes the same pages as a Python slice with the same notation."""
    with chdir(tmp_path):
        output_pdf_path = tmp_path / "out.pdf"

        # Run pdfly rm command
        exit_code = run_cli(
            [
                "rm",
                str(pdf_file_100),
                page_range,
                "--output",
                str(output_pdf_path),
            ]
        )

        # Check if the command was successful
        assert exit_code == 0
        assert not capsys.readouterr().err

        # Extract text from the original and modified PDFs
        extracted_pages = []
        reader = PdfReader(output_pdf_path)
        extracted_pages = [page.extract_text() for page in reader.pages]

        # Compare the extracted text
        assert extracted_pages == expected


@pytest.mark.parametrize(
    ("page_ranges", "expected"),
    [
        pytest.param(["1"], ["2", "3", "4", "5", "6", "7", "8"], id="single"),
        pytest.param(["3-8"], ["1", "2"], id="dash-range"),
        pytest.param(["1,4-7"], ["2", "3", "8"], id="comma-list"),
        pytest.param(["1", "4-7"], ["2", "3", "8"], id="two-arguments"),
    ],
)
def test_rm_human_readable_page_ranges(
    tmp_path: Path, page_ranges: list[str], expected: list[str]
) -> None:
    """Rm --human-readable counts pages from 1 and includes both ends."""
    output_pdf = tmp_path / "out.pdf"

    exit_code = run_cli(
        [
            "rm",
            "--human-readable",
            "-o",
            str(output_pdf),
            str(RESOURCES_ROOT / "input8.pdf"),
            *page_ranges,
        ]
    )

    assert exit_code == 0
    pages = [text.strip() for text in extract_text_pages(output_pdf)]
    assert pages == expected


def test_rm_human_readable_page_ranges_of_two_files(
    pdf_file_abc: Path, tmp_path: Path
) -> None:
    """Rm --human-readable applies page ranges to the file before them."""
    output_pdf = tmp_path / "out.pdf"

    exit_code = run_cli(
        [
            "rm",
            "--human-readable",
            str(RESOURCES_ROOT / "input8.pdf"),
            "1,3-8",
            str(pdf_file_abc),
            "2-25",
            "-o",
            str(output_pdf),
        ]
    )

    assert exit_code == 0
    pages = [text.strip() for text in extract_text_pages(output_pdf)]
    assert pages == ["2", "a", "z"]


@pytest.mark.parametrize(
    ("page_range", "message"), INVALID_HUMAN_READABLE_RANGES
)
def test_rm_human_readable_rejects_invalid_ranges(
    capsys: CaptureFixture[str],
    tmp_path: Path,
    page_range: str,
    message: str,
) -> None:
    """Rm --human-readable explains what is wrong with a page range."""
    output_pdf = tmp_path / "out.pdf"

    exit_code = run_cli(
        [
            "rm",
            "--human-readable",
            "-o",
            str(output_pdf),
            str(RESOURCES_ROOT / "input8.pdf"),
            "--",
            page_range,
        ]
    )

    assert exit_code == 2
    assert message in plain(capsys.readouterr().err)
    assert not output_pdf.exists()
