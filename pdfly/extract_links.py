"""Extract all links from a PDF document."""

from pathlib import Path

from pydantic import BaseModel
from pypdf import PdfReader

from ._utils import OutputOptions


class UriLink(BaseModel):
    uri: str
    page: int
    rect: list[float]


def main(pdf: Path, output_format: OutputOptions) -> None:
    reader = PdfReader(str(pdf))
    # Links sometimes appear with duplicates /Rect,
    # so we skip duplicates and only display the 1st occurrence per (page, URI)
    links: dict[tuple[int, str], UriLink] = {}
    for page_number, page in enumerate(reader.pages, start=1):
        for annot in page.annotations or []:
            annotation = annot.get_object()
            if "/A" in annotation and "/URI" in annotation["/A"]:
                # Extract hyperlink URL
                uri = annotation["/A"]["/URI"]
                # Extract bounding rectangle
                rect = annotation.get("/Rect", "N/A")
                link = UriLink(
                    uri=uri,
                    page=page_number,
                    rect=rect,
                )
                links.setdefault((link.page, link.uri), link)

    if output_format == OutputOptions.json:
        print("[")
        for i, link in enumerate(links.values(), start=1):
            print("", link.model_dump_json() + ("," if i < len(links) else ""))
        print("]")
    else:
        for link in links.values():
            print(f"Page {link.page}: {link.uri} - Rect: {link.rect}")
