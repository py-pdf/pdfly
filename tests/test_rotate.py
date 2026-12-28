from contextlib import chdir
from pathlib import Path

import pytest
from pypdf import PdfReader
from pypdf.errors import PdfStreamError

from .conftest import (
    DOCUMENT_PARTS_SAMPLES,
    RESOURCES_ROOT,
    get_document_parts,
    run_cli,
)


@pytest.mark.parametrize(
    ("args", "message"),
    [
        pytest.param(["rotate"], "Missing argument", id="no-arguments"),
        pytest.param(
            [
                "rotate",
                "-o",
                "/dev/null",
                str(RESOURCES_ROOT / "box.pdf"),
                "37",
                "extra 1",
                "extra 2",
            ],
            "unexpected extra argument",
            id="extra-arguments",
        ),
    ],
)
def test_rotate_wrong_number_of_args(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    args: list[str],
    message: str,
) -> None:
    """Rotate rejects missing and unexpected arguments."""
    with chdir(tmp_path):
        exit_code = run_cli(args)

    assert exit_code == 2
    assert message in capsys.readouterr().err


def get_page_rotations(fname: str) -> list[int]:
    reader = PdfReader(fname)
    return [page.rotation for page in reader.pages]


def diff_rotations(
    in_: list[int], out: list[int], degrees: int = 0
) -> list[int]:
    diffs = []
    for orig, rotated in zip(in_, out):
        diffs.append(rotated - (orig + degrees))
    return diffs


@pytest.mark.parametrize(
    ("degrees", "page_range", "expected_diff"),
    [
        pytest.param(
            90, [], [90, 90, 90, 90, 90, 90, 90, 90], id="no-page-range"
        ),
        pytest.param(
            90, [":"], [90, 90, 90, 90, 90, 90, 90, 90], id="every-page"
        ),
        pytest.param(
            90, ["::2"], [90, 0, 90, 0, 90, 0, 90, 0], id="even-page-indices"
        ),
        pytest.param(
            90, ["1::2"], [0, 90, 0, 90, 0, 90, 0, 90], id="odd-page-indices"
        ),
        pytest.param(
            90, [":2"], [90, 90, 0, 0, 0, 0, 0, 0], id="first-two-pages"
        ),
        pytest.param(
            -90,
            [":"],
            [-90, -90, -90, -90, -90, -90, -90, -90],
            id="negative-degrees",
        ),
        pytest.param(
            -720,
            [":"],
            [-720, -720, -720, -720, -720, -720, -720, -720],
            id="more-than-360-degrees",
        ),
    ],
)
def test_rotate_slices(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    degrees: int,
    page_range: list[str],
    expected_diff: list[int],
) -> None:
    """
    Rotate turns the pages in the page range, or all pages without one.

    Negative angles and angles of more than 360 degrees are supported.
    """
    in_fname = str(RESOURCES_ROOT / "input8.pdf")
    out_fname = "output.pdf"
    with chdir(tmp_path):
        args = [
            "rotate",
            "-o",
            f"{out_fname}",
            f"{in_fname}",
            "--",  # end options, so negative degree values work
            f"{degrees}",
            *page_range,
        ]
        exit_code = run_cli(args)
        captured = capsys.readouterr()
        assert exit_code == 0, captured.err

        in_rotations = get_page_rotations(in_fname)
        out_rotations = get_page_rotations(out_fname)
        actual_diff = diff_rotations(in_rotations, out_rotations)

    assert not any(diff_rotations(actual_diff, expected_diff))


def test_rotate_invalid_pdf(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """
    Rotate names the input file in the error if it is not a PDF.

    No output file is created.
    """
    not_a_pdf = tmp_path / "not-a-pdf.pdf"
    not_a_pdf.write_text("This is not a PDF")

    with pytest.raises(PdfStreamError):
        run_cli(
            ["rotate", "-o", str(tmp_path / "out.pdf"), str(not_a_pdf), "90"]
        )

    # Rich wraps long lines, even in the middle of a path,
    # so compare without any whitespace:
    out = "".join(capsys.readouterr().out.split())
    assert "".join(f"Error while rotating {not_a_pdf}".split()) in out
    assert not (tmp_path / "out.pdf").exists()


@pytest.mark.parametrize("input_pdf", DOCUMENT_PARTS_SAMPLES)
def test_rotate_keeps_document_parts(input_pdf: Path, tmp_path: Path) -> None:
    """
    Rotate keeps form fields, bookmarks and attachments.

    rotate only changes the pages. The rest of the document catalog, such
    as /AcroForm, /Outlines and the embedded files in /Names, must be kept.
    """
    output_pdf = tmp_path / "out.pdf"
    expected = get_document_parts(input_pdf)
    assert any(expected), "the sample has no form, outline or attachment"

    exit_code = run_cli(
        ["rotate", str(input_pdf), "90", "-o", str(output_pdf)]
    )

    assert exit_code == 0
    assert get_document_parts(output_pdf) == expected
