from contextlib import chdir
from pathlib import Path
from typing import Any

import pytest
from pypdf import PageRange, PdfReader, PdfWriter

from pdfly.cat import group_page_ranges_by_file

from .conftest import (
    DOCUMENT_PARTS_SAMPLES,
    PROJECT_ROOT,
    RESOURCES_ROOT,
    get_document_parts,
    run_cli,
)


def extract_embedded_images(pdf_filepath: Path) -> list[Any]:
    reader = PdfReader(pdf_filepath)
    return [page.images for page in reader.pages]


def extract_text_pages(pdf_filepath: Path) -> list[str]:
    reader = PdfReader(pdf_filepath)
    return [page.extract_text() for page in reader.pages]


def test_cat_incorrect_number_of_args(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Cat reports missing arguments as a usage error."""
    with chdir(tmp_path):
        exit_code = run_cli(["cat"])
    assert exit_code == 2
    captured = capsys.readouterr()
    assert "Missing" in captured.err


def test_cat_without_output_writes_to_stdout(
    capsysbinary: pytest.CaptureFixture[bytes], tmp_path: Path
) -> None:
    """
    Cat writes the PDF to standard output if there is no --output option.

    This is the example "pdfly cat chapter*.pdf >book.pdf" in the help.
    """
    exit_code = run_cli(
        [
            "cat",
            str(RESOURCES_ROOT / "box.pdf"),
            str(RESOURCES_ROOT / "jpeg.pdf"),
        ]
    )
    captured = capsysbinary.readouterr()
    assert exit_code == 0, captured.err
    assert captured.out.startswith(b"%PDF-")
    out_pdf = tmp_path / "out.pdf"
    out_pdf.write_bytes(captured.out)
    reader = PdfReader(out_pdf)
    assert len(reader.pages) == 2


def test_cat_two_files_ok(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Cat concatenates two files into one PDF."""
    # Act
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "cat",
                str(RESOURCES_ROOT / "box.pdf"),
                str(RESOURCES_ROOT / "jpeg.pdf"),
                "--output",
                "./out.pdf",
            ]
        )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 0, captured
    assert not captured.err
    reader = PdfReader(tmp_path / "out.pdf")
    assert len(reader.pages) == 2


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
def test_cat_subset_invalid_args(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, page_range: str
) -> None:
    """Cat rejects malformed page ranges with an error message."""
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "cat",
                str(RESOURCES_ROOT / "jpeg.pdf"),
                page_range,
                "--output",
                "./out.pdf",
            ]
        )
    captured = capsys.readouterr()
    assert exit_code == 2, captured
    assert "Error: invalid file path or page range provided" in captured.out


@pytest.mark.parametrize(
    ("page_range", "warns"),
    [
        pytest.param("::-1", False, id="reversed"),
        pytest.param("2::-1", False, id="reversed-from-page"),
        pytest.param("8", True, id="page-after-last-page"),
        pytest.param("8:", True, id="start-after-last-page"),
        pytest.param("-9::-1", True, id="negative-start-before-first-page"),
        pytest.param(
            "0:2:-1", True, id="start-before-stop-with-negative-step"
        ),
    ],
)
def test_cat_warn_on_out_of_bounds_ranges(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    page_range: str,
    warns: bool,
) -> None:
    """Cat warns about page ranges only if they are out of bounds."""
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "cat",
                "--output",
                "./out.pdf",
                str(RESOURCES_ROOT / "input8.pdf"),
                "--",
                page_range,
            ]
        )
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    assert ("WARN" in captured.err) is warns


def test_cat_subset_ensure_reduced_size(
    tmp_path: Path, two_pages_pdf_filepath: Path
) -> None:
    """Cat extracts a single page from a file with one image per page."""
    exit_code = run_cli(
        [
            "cat",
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
            "cat",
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


def test_cat_combine_files(
    pdf_file_100: Path,
    pdf_file_abc: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Cat combines page ranges of several files in the given order."""
    with chdir(tmp_path):
        output_pdf_path = tmp_path / "out.pdf"

        # Run pdfly cat command
        exit_code = run_cli(
            [
                "cat",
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
        extracted_pages = extract_text_pages(output_pdf_path)

        # Compare the extracted text
        assert extracted_pages == [
            "1",
            "3",
            "5",
            "7",
            "9",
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
        ]


@pytest.mark.parametrize(
    ("page_range", "expected"),
    [
        pytest.param("22", ["22"], id="single-page"),
        pytest.param("0:3", ["0", "1", "2"], id="start-and-stop"),
        pytest.param(":3", ["0", "1", "2"], id="stop-only"),
        pytest.param(":", [str(el) for el in range(100)], id="all-pages"),
        pytest.param(
            "5:", [str(el) for el in list(range(100))[5:]], id="start-only"
        ),
        pytest.param(
            "::2",
            [str(el) for el in list(range(100))[::2]],
            id="every-second-page",
        ),
        pytest.param(
            "1:10:2",
            [str(el) for el in list(range(100))[1:10:2]],
            id="start-stop-and-step",
        ),
        pytest.param(
            "::1", [str(el) for el in list(range(100))[::1]], id="step-of-one"
        ),
        pytest.param(
            "::-1", [str(el) for el in list(range(100))[::-1]], id="reversed"
        ),
    ],
)
def test_cat_commands(
    capsys: pytest.CaptureFixture[str],
    pdf_file_100: Path,
    tmp_path: Path,
    page_range: str,
    expected: list[str],
) -> None:
    """Cat selects the same pages as a Python slice with the same notation."""
    with chdir(tmp_path):
        output_pdf_path = tmp_path / "out.pdf"

        # Run pdfly cat command
        exit_code = run_cli(
            [
                "cat",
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
        extracted_pages = extract_text_pages(output_pdf_path)

        # Compare the extracted text
        assert extracted_pages == expected


def test_cat_decrypt_with_password_ok(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Cat reads an encrypted file if the password is correct."""
    exit_code = run_cli(
        [
            "cat",
            "--password=openpassword",
            "sample-files/005-libreoffice-writer-password/libreoffice-writer-password.pdf",
            "--output",
            str(tmp_path / "out.pdf"),
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    assert not captured.err
    reader = PdfReader(tmp_path / "out.pdf")
    assert len(reader.pages) == 1


@pytest.mark.parametrize(
    ("order", "expected_widths"),
    [
        pytest.param(("plain", "encrypted"), [100, 200], id="plain-first"),
        pytest.param(("encrypted", "plain"), [200, 100], id="encrypted-first"),
        pytest.param(("plain",), [100], id="plain-only"),
    ],
)
def test_cat_password_with_unencrypted_inputs(
    tmp_path: Path, order: tuple[str, ...], expected_widths: list[int]
) -> None:
    """Cat accepts unencrypted inputs even when a password is supplied."""
    plain = PdfWriter()
    plain.add_blank_page(width=100, height=100)
    plain.write(tmp_path / "plain.pdf")
    encrypted = PdfWriter()
    encrypted.add_blank_page(width=200, height=100)
    encrypted.encrypt("secret", algorithm="AES-256")
    encrypted.write(tmp_path / "encrypted.pdf")
    output = tmp_path / "out.pdf"

    exit_code = run_cli(
        [
            "cat",
            "--password=secret",
            *(str(tmp_path / f"{kind}.pdf") for kind in order),
            "--output",
            str(output),
        ]
    )

    assert exit_code == 0
    reader = PdfReader(output)
    assert not reader.is_encrypted
    assert [page.mediabox.width for page in reader.pages] == expected_widths


def test_cat_decrypt_with_password_ko(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Cat reports an invalid password with an error message."""
    exit_code = run_cli(
        [
            "cat",
            "--password=INCORRECT",
            "sample-files/005-libreoffice-writer-password/libreoffice-writer-password.pdf",
            "--output",
            str(tmp_path / "out.pdf"),
        ]
    )
    captured = capsys.readouterr()
    assert exit_code == 1, captured
    assert "Error: the decrypting password provided is invalid" in captured.out


def test_cat_verbose(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Cat --verbose lists the files and page ranges on standard error."""
    exit_code = run_cli(
        [
            "cat",
            "--verbose",
            str(RESOURCES_ROOT / "input8.pdf"),
            "1:3",
            "--output",
            str(tmp_path / "out.pdf"),
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    # The verbose output goes to stderr, so it never mixes with a PDF
    # written to stdout:
    assert f"{RESOURCES_ROOT / 'input8.pdf'} 1:3" in captured.err
    assert len(PdfReader(tmp_path / "out.pdf").pages) == 2


@pytest.mark.parametrize("input_pdf", DOCUMENT_PARTS_SAMPLES[:2])
def test_cat_keeps_form_fields_and_outline(
    input_pdf: Path, tmp_path: Path
) -> None:
    """Cat keeps the form fields and bookmarks of a file."""
    output_pdf = tmp_path / "out.pdf"

    exit_code = run_cli(["cat", "-o", str(output_pdf), str(input_pdf)])

    assert exit_code == 0
    assert (
        get_document_parts(output_pdf)[:2] == get_document_parts(input_pdf)[:2]
    )


def get_bookmark_pages(path: Path) -> list[tuple[str, int | None]]:
    reader = PdfReader(path)
    bookmarks: list[tuple[str, int | None]] = []

    def walk(outline: list[Any]) -> None:
        for item in outline:
            if isinstance(item, list):
                walk(item)
            else:
                bookmarks.append(
                    (item.title, reader.get_destination_page_number(item))
                )

    walk(reader.outline)
    return bookmarks


@pytest.mark.parametrize(
    ("sample", "page_ranges", "expected_annotations"),
    [
        pytest.param(
            "012-libreoffice-form/libreoffice-form.pdf",
            ["0", "0", "0"],
            [9, 9, 9],
            id="form-fields",
        ),
        pytest.param(
            "014-outlines/mistitled_outlines_example.pdf",
            ["1", "0", "2", "0", "3"],
            [0, 9, 0, 9, 0],
            id="links",
        ),
    ],
)
def test_cat_keeps_annotations_of_repeated_pages(
    tmp_path: Path,
    sample: str,
    page_ranges: list[str],
    expected_annotations: list[int],
) -> None:
    """Every copy of a repeated page keeps its links and form fields."""
    input_pdf = PROJECT_ROOT / "sample-files" / sample
    output_pdf = tmp_path / "out.pdf"

    exit_code = run_cli(
        ["cat", "-o", str(output_pdf), str(input_pdf), *page_ranges]
    )

    assert exit_code == 0
    pages = PdfReader(output_pdf).pages
    input_pages = PdfReader(input_pdf).pages
    assert [page.extract_text() for page in pages] == [
        input_pages[int(page_num)].extract_text() for page_num in page_ranges
    ]
    assert [
        len(page.annotations or []) for page in pages
    ] == expected_annotations


def test_cat_keeps_bookmarks_if_pages_are_repeated(tmp_path: Path) -> None:
    """Bookmarks are kept once and point to the first copy of their page."""
    input_pdf = (
        PROJECT_ROOT
        / "sample-files/014-outlines/mistitled_outlines_example.pdf"
    )
    output_pdf = tmp_path / "out.pdf"
    # Page 1 is repeated, so the pages after it move back one page
    new_pages = {1: 1, 2: 3, 3: 4}

    exit_code = run_cli(
        ["cat", "-o", str(output_pdf), str(input_pdf), "0", "1", "1", "2:"]
    )

    assert exit_code == 0
    assert get_bookmark_pages(output_pdf) == [
        (title, new_pages[page])
        for title, page in get_bookmark_pages(input_pdf)
        if page is not None
    ]


def test_rm_keeps_bookmarks_on_their_pages(tmp_path: Path) -> None:
    """Bookmarks still point to their pages after rm removed a page."""
    input_pdf = (
        PROJECT_ROOT
        / "sample-files/014-outlines/mistitled_outlines_example.pdf"
    )
    output_pdf = tmp_path / "out.pdf"

    exit_code = run_cli(["rm", "-o", str(output_pdf), str(input_pdf), "2"])

    assert exit_code == 0
    # Bookmarks after the removed page move back one page, and the ones on it
    # lose their page
    expected = [
        (title, page if page < 2 else page - 1)
        for title, page in get_bookmark_pages(input_pdf)
        if page is not None and page != 2
    ]
    kept = [
        (title, page)
        for title, page in get_bookmark_pages(output_pdf)
        if page is not None
    ]
    assert kept == expected


def test_failing_input_leaves_output_unchanged(tmp_path: Path) -> None:
    """
    Cat leaves the old output file unchanged if reading an input fails.

    An input file that is not a PDF is reported as a read error.
    """
    out = tmp_path / "out.pdf"
    out.write_bytes(b"old")
    not_a_pdf = tmp_path / "not-a-pdf.pdf"
    not_a_pdf.write_text("This is not a PDF")

    with pytest.raises(RuntimeError, match="Error while reading"):
        run_cli(
            [
                "cat",
                "-o",
                str(out),
                str(RESOURCES_ROOT / "input8.pdf"),
                str(not_a_pdf),
            ]
        )

    assert out.read_bytes() == b"old"


def test_unwritable_output_is_not_a_read_error(tmp_path: Path) -> None:
    """Cat does not report an unwritable output file as a read error."""
    out = tmp_path / "missing-dir" / "out.pdf"

    with pytest.raises(FileNotFoundError):
        run_cli(["cat", "-o", str(out), str(RESOURCES_ROOT / "input8.pdf")])


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        pytest.param(["a.pdf"], [("a.pdf", [":"])], id="single-file"),
        pytest.param(
            ["a.pdf", "b.pdf"],
            [("a.pdf", [":"]), ("b.pdf", [":"])],
            id="two-files",
        ),
        pytest.param(
            ["a.pdf", "0:3", "b.pdf"],
            [("a.pdf", ["0:3"]), ("b.pdf", [":"])],
            id="range-then-file",
        ),
        pytest.param(
            ["a.pdf", "b.pdf", "-1"],
            [("a.pdf", [":"]), ("b.pdf", ["-1"])],
            id="file-then-negative-range",
        ),
        pytest.param(
            ["a.pdf", ":6", "7:", "b.pdf", "::-1"],
            [("a.pdf", [":6", "7:"]), ("b.pdf", ["::-1"])],
            id="several-ranges-per-file",
        ),
        pytest.param(
            ["a.pdf", "::2", "a.pdf", "1::2"],
            [("a.pdf", ["::2"]), ("a.pdf", ["1::2"])],
            id="same-file-twice",
        ),
    ],
)
def test_group_page_ranges_by_file(
    args: list[str], expected: list[tuple[str, list[str]]]
) -> None:
    """
    The page ranges of cat and rm are grouped with the file named before them.

    A file without a page range stands for all of its pages. A file that is
    named twice forms two groups.
    """
    groups = group_page_ranges_by_file(args)

    assert groups == [
        (filename, [PageRange(page_range) for page_range in page_ranges])
        for filename, page_ranges in expected
    ]
