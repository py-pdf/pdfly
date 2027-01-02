import json
from pathlib import Path

import pytest
from fpdf import FPDF
from pypdf import PdfWriter
from pypdf.generic import (
    ArrayObject,
    BooleanObject,
    ByteStringObject,
    DictionaryObject,
    FloatObject,
    NameObject,
    NullObject,
    NumberObject,
    TextStringObject,
)

from pdfly.extract_annotations import _to_python

from .conftest import RESOURCES_ROOT, run_cli


def test_extract_annotations_input8(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Highlights are exported as JSON with their page index and position.

    Back references and appearance streams are left out.
    """
    exit_code = run_cli(
        ["extract-annotations", str(RESOURCES_ROOT / "input8.pdf")]
    )

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    assert not captured.err
    annotations = json.loads(captured.out)
    highlights = [a for a in annotations if a["/Subtype"] == "/Highlight"]
    assert len(highlights) == 1
    highlight = highlights[0]
    assert highlight["page_index"] == 6
    assert len(highlight["/Rect"]) == 4
    assert len(highlight["/QuadPoints"]) == 8
    # Back references and appearance streams are not exported:
    for annotation in annotations:
        assert not {"/P", "/Parent", "/Popup", "/AP"} & annotation.keys()


def test_extract_annotations_links_and_notes(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """The URL of links and the text of notes are exported as JSON."""
    pdf = FPDF()
    pdf.set_font("helvetica")
    pdf.add_page()
    pdf.cell(text="Nothing here")
    pdf.add_page()
    pdf.cell(text="Link", link="https://example.com")
    pdf.text_annotation(x=10, y=10, text="A note")
    input_pdf = tmp_path / "in.pdf"
    pdf.output(input_pdf)

    exit_code = run_cli(["extract-annotations", str(input_pdf)])

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    annotations = json.loads(captured.out)
    assert [a["page_index"] for a in annotations] == [1, 1]
    link = next(a for a in annotations if a["/Subtype"] == "/Link")
    assert link["/A"]["/URI"] == "https://example.com"
    note = next(a for a in annotations if a["/Subtype"] == "/Text")
    assert note["/Contents"] == "A note"


def test_extract_annotations_internal_links(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """
    The target page of an internal link is exported as its page index.

    The pages link to each other, so exporting the target pages with their
    annotations would lead back to the first page.
    """
    pdf = FPDF()
    pdf.set_font("helvetica")
    for target_page in (2, 1):
        pdf.add_page()
        pdf.cell(text="Link", link=pdf.add_link(page=target_page))
    input_pdf = tmp_path / "in.pdf"
    pdf.output(input_pdf)

    exit_code = run_cli(["extract-annotations", str(input_pdf)])

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    annotations = json.loads(captured.out)
    assert [(a["page_index"], a["/Dest"][0]) for a in annotations] == [
        (0, {"page_index": 1}),
        (1, {"page_index": 0}),
    ]


def test_extract_annotations_without_annotations(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """A PDF without annotations is exported as an empty JSON list."""
    pdf = FPDF()
    pdf.set_font("helvetica")
    pdf.add_page()
    pdf.cell(text="Nothing here")
    input_pdf = tmp_path / "in.pdf"
    pdf.output(input_pdf)

    exit_code = run_cli(["extract-annotations", str(input_pdf)])

    captured = capsys.readouterr()
    assert exit_code == 0, captured.err
    assert json.loads(captured.out) == []


def test_to_python_converts_pypdf_objects() -> None:
    """
    All types of pypdf objects can be converted to JSON-compatible values.

    Reference cycles are cut by writing the reference instead of the object.
    """
    writer = PdfWriter()
    dictionary = DictionaryObject()
    reference = writer._add_object(dictionary)
    dictionary[NameObject("/Self")] = reference
    obj = DictionaryObject(
        {
            NameObject("/Bool"): BooleanObject(True),
            NameObject("/Int"): NumberObject(3),
            NameObject("/Float"): FloatObject(1.5),
            NameObject("/Name"): NameObject("/Value"),
            NameObject("/Text"): TextStringObject("text"),
            NameObject("/Bytes"): ByteStringObject(b"\x00\xff"),
            NameObject("/Null"): NullObject(),
            NameObject("/Array"): ArrayObject([NumberObject(1)]),
            NameObject("/AP"): DictionaryObject(),  # skipped
            NameObject("/Cycle"): dictionary,
        }
    )

    result = _to_python(obj, page_indices={})

    assert result == {
        "/Bool": True,
        "/Int": 3,
        "/Float": 1.5,
        "/Name": "/Value",
        "/Text": "text",
        "/Bytes": "00ff",
        "/Null": None,
        "/Array": [1],
        # The cycle is cut by writing the reference instead of the object:
        "/Cycle": {"/Self": {"/Self": f"{reference.idnum} 0 R"}},
    }
