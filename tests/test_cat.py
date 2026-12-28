from contextlib import chdir
from pathlib import Path
from typing import Any

import pytest
from pypdf import PageRange, PdfReader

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
    with chdir(tmp_path):
        exit_code = run_cli(["cat"])
    assert exit_code == 2
    captured = capsys.readouterr()
    assert "Missing" in captured.err


def test_cat_without_output_writes_to_stdout(
    capsysbinary: pytest.CaptureFixture[bytes], tmp_path: Path
) -> None:
    # Same as the example "pdfly cat chapter*.pdf >book.pdf" in the help:
    # without -o, the PDF is written to standard output.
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


def test_cat_subset_ok(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "cat",
                str(RESOURCES_ROOT / "GeoBase_NHNC1_Data_Model_UML_EN.pdf"),
                "13:15",
                "--output",
                "./out.pdf",
            ]
        )
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    assert not captured.err
    reader = PdfReader(tmp_path / "out.pdf")
    assert len(reader.pages) == 2


@pytest.mark.parametrize(
    "page_range",
    ["a", "-", "1-", "1-1-1", "1:1:1:1"],
)
def test_cat_subset_invalid_args(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, page_range: str
) -> None:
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


def test_cat_subset_warn_on_missing_pages(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "cat",
                str(RESOURCES_ROOT / "jpeg.pdf"),
                "2",
                "--output",
                "./out.pdf",
            ]
        )
    captured = capsys.readouterr()
    assert exit_code == 0, captured
    assert "WARN" in captured.err


@pytest.mark.parametrize(
    ("page_range", "warns"),
    [
        ("::-1", False),
        ("2::-1", False),
        ("8:", True),
        ("-9::-1", True),
        ("0:2:-1", True),
    ],
)
def test_cat_warn_on_out_of_bounds_ranges(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    page_range: str,
    warns: bool,
) -> None:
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
    ("default_range", "overrides", "expected"),
    [
        ("0:1", [], ["0", "a"]),
        ("0:1", ["1:3", "4"], ["0", "b", "c", "e"]),
        ("-1", [], ["99", "z"]),
    ],
)
def test_cat_default_range(
    pdf_file_100: Path,
    pdf_file_abc: Path,
    tmp_path: Path,
    default_range: str,
    overrides: list[str],
    expected: list[str],
) -> None:
    output = tmp_path / "out.pdf"

    exit_code = run_cli(
        [
            "cat",
            f"--default-range={default_range}",
            "--output",
            str(output),
            str(pdf_file_100),
            str(pdf_file_abc),
            *overrides,
        ]
    )

    assert exit_code == 0
    assert extract_text_pages(output) == expected


@pytest.mark.parametrize("default_range", ["invalid", "::0"])
def test_cat_invalid_default_range(
    pdf_file_100: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    default_range: str,
) -> None:
    output = tmp_path / "out.pdf"

    exit_code = run_cli(
        [
            "cat",
            f"--default-range={default_range}",
            "--output",
            str(output),
            str(pdf_file_100),
        ]
    )

    assert exit_code == 2
    assert "Invalid value for --default-range" in capsys.readouterr().err
    assert not output.exists()


@pytest.mark.parametrize(
    ("page_range", "expected"),
    [
        ("22", ["22"]),
        ("0:3", ["0", "1", "2"]),
        (":3", ["0", "1", "2"]),
        (":", [str(el) for el in range(100)]),
        ("5:", [str(el) for el in list(range(100))[5:]]),
        ("::2", [str(el) for el in list(range(100))[::2]]),
        ("1:10:2", [str(el) for el in list(range(100))[1:10:2]]),
        ("::1", [str(el) for el in list(range(100))[::1]]),
        ("::-1", [str(el) for el in list(range(100))[::-1]]),
    ],
)
def test_cat_commands(
    pdf_file_100: Path,
    tmp_path: Path,
    page_range: str,
    expected: list[str],
) -> None:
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

        # Extract text from the original and modified PDFs
        extracted_pages = extract_text_pages(output_pdf_path)

        # Compare the extracted text
        assert extracted_pages == expected


def test_cat_decrypt_with_password_ok(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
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


def test_cat_decrypt_with_password_ko(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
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
    out = tmp_path / "missing-dir" / "out.pdf"

    with pytest.raises(FileNotFoundError):
        run_cli(["cat", "-o", str(out), str(RESOURCES_ROOT / "input8.pdf")])


def test_cat_invalid_pdf(tmp_path: Path) -> None:
    not_a_pdf = tmp_path / "not-a-pdf.pdf"
    not_a_pdf.write_text("This is not a PDF")

    with pytest.raises(RuntimeError, match="Error while reading"):
        run_cli(["cat", str(not_a_pdf), "--output", str(tmp_path / "out.pdf")])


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
