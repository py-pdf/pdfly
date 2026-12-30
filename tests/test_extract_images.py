from contextlib import chdir
from pathlib import Path

import pytest

from .conftest import (
    INVALID_HUMAN_READABLE_RANGES,
    RESOURCES_ROOT,
    patch_images_without_data,
    plain,
    run_cli,
)


def test_extract_images_monochrome(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """
    Extract-images can extract a monochrome image.

    There used to be a bug for this case:
    https://github.com/py-pdf/pypdf/issues/2176
    """
    with chdir(tmp_path):
        run_cli(["extract-images", str(RESOURCES_ROOT / "box.pdf")])
    captured = capsys.readouterr()
    assert not captured.err
    assert "Extracted 1 images" in captured.out


def test_extract_images_custom_output_dir(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Extract-images creates the --output-dir and writes the images to it."""
    output_dir = tmp_path / "new" / "images"
    run_cli(
        [
            "extract-images",
            str(RESOURCES_ROOT / "box.pdf"),
            "--output-dir",
            str(output_dir),
        ]
    )
    captured = capsys.readouterr()
    assert not captured.err
    assert output_dir.is_dir()
    assert "- " + str(output_dir) in captured.out
    assert len(list(output_dir.iterdir())) == 1


@pytest.mark.parametrize(
    ("page_range", "expected"),
    [
        pytest.param([], "Extracted 3 images", id="default"),
        pytest.param(
            ["0"], "Extracted 2 images", id="first-page-with-two-images"
        ),
        pytest.param(
            ["8"], "Extracted 1 images", id="later-page-with-one-image"
        ),
        pytest.param(["1:8"], "No image found.", id="pages-without-images"),
        pytest.param(["-11:"], "Extracted 1 images", id="negative-start"),
        pytest.param([":"], "Extracted 3 images", id="all-pages"),
    ],
)
def test_extract_images_page_range(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    page_range: list[str],
    expected: str,
) -> None:
    """Extract-images uses all pages unless a page range is given."""
    with chdir(tmp_path):
        run_cli(
            [
                "extract-images",
                str(RESOURCES_ROOT / "GeoBase_NHNC1_Data_Model_UML_EN.pdf"),
                "--",
                *page_range,
            ]
        )
    captured = capsys.readouterr()
    assert not captured.err
    assert expected in captured.out
    if page_range == ["8"]:
        assert all(p.name.startswith("0008-") for p in tmp_path.iterdir())


def test_extract_images_skips_image_without_data(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """
    An image whose data pypdf could not read is skipped with a message.

    pypdf 7.4.0 types ImageFile.data as bytes | None.
    """
    patch_images_without_data(monkeypatch)

    with chdir(tmp_path):
        exit_code = run_cli(
            ["extract-images", str(RESOURCES_ROOT / "box.pdf")]
        )

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    assert "Skipped 0000-Im0.png" in captured.err
    assert "No image found." in captured.out
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    ("page_range", "expected_prefixes"),
    [
        pytest.param(["1"], ["0000", "0000"], id="single-page"),
        pytest.param(["2-9"], ["0008"], id="dash-range"),
        pytest.param(["1,9"], ["0000", "0000", "0008"], id="comma-list"),
        pytest.param(["1,1-3"], ["0000", "0000"], id="overlapping-list"),
        pytest.param([], ["0000", "0000", "0008"], id="no-range"),
    ],
)
def test_extract_images_human_readable_page_ranges(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    page_range: list[str],
    expected_prefixes: list[str],
) -> None:
    """
    Extract-images --human-readable counts pages from 1.

    The sample has two images on page 1 and one on page 9. The images of a page
    that is selected twice are extracted once. The file names start with the
    zero-based page index, as without the option.
    """
    exit_code = run_cli(
        [
            "extract-images",
            "--human-readable",
            "--output-dir",
            str(tmp_path),
            str(RESOURCES_ROOT / "GeoBase_NHNC1_Data_Model_UML_EN.pdf"),
            *page_range,
        ]
    )

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    assert f"Extracted {len(expected_prefixes)} images" in captured.out
    names = sorted(path.name for path in tmp_path.iterdir())
    assert [name.split("-")[0] for name in names] == expected_prefixes


@pytest.mark.parametrize(
    ("page_range", "message"), INVALID_HUMAN_READABLE_RANGES
)
def test_extract_images_human_readable_rejects_invalid_ranges(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    page_range: str,
    message: str,
) -> None:
    """Extract-images --human-readable explains what is wrong with a range."""
    exit_code = run_cli(
        [
            "extract-images",
            "--human-readable",
            "--output-dir",
            str(tmp_path),
            str(RESOURCES_ROOT / "box.pdf"),
            "--",
            page_range,
        ]
    )

    assert exit_code == 2
    assert message in plain(capsys.readouterr().err)
    assert list(tmp_path.iterdir()) == []
