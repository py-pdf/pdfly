"""Convert one or more files to PDF. Each file is a page."""

import re
from io import BytesIO
from pathlib import Path

from fpdf import FPDF
from PIL import ExifTags, Image
from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from pypdf.generic import RectangleObject
from rich.console import Console


def parse_layout(value: str) -> tuple[int, int]:
    """Parse a COLSxROWS grid layout string into positive (cols, rows)."""
    match = re.fullmatch(r"([1-9][0-9]*)[xX]([1-9][0-9]*)", value)
    if match is None:
        raise ValueError(
            "Layout must be in the format COLSxROWS with positive integers"
            " (e.g. 2x2)."
        )
    return int(match.group(1)), int(match.group(2))


def px_to_mm(px: float) -> float:
    px_in_inch = 72
    mm_in_inch = 25.4
    inch = px / px_in_inch
    mm = inch * mm_in_inch
    return mm


def get_exif_orientation_matrix(
    orientation: int, width: float, height: float
) -> tuple[float, float, float, float, float, float] | None:
    """
    Return the matrix which shows an image upright, if it is rotated or mirrored.

    The image fills the page from (0, 0) to (width, height), in PDF
    coordinates, which start at the bottom left. The EXIF Orientation tag
    says how to rotate and/or mirror the stored image to show it upright.
    Orientation 1 and invalid values leave it as stored.
    """
    matrices = {
        2: (-1, 0, 0, 1, width, 0),  # mirror horizontally
        3: (-1, 0, 0, -1, width, height),  # rotate by 180°
        4: (1, 0, 0, -1, 0, height),  # mirror vertically
        5: (0, -1, -1, 0, height, width),  # transpose
        6: (0, -1, 1, 0, 0, width),  # rotate by 90° clockwise
        7: (0, 1, 1, 0, 0, 0),  # transverse
        8: (0, 1, -1, 0, height, 0),  # rotate by 90° counterclockwise
    }
    return matrices.get(orientation)


def image_to_pdf(filepath: Path) -> PageObject:
    with Image.open(filepath) as image:
        w, h = image.size
        # Phone photos store their rotation in the EXIF Orientation tag
        orientation = image.getexif().get(ExifTags.Base.Orientation, 1)
    width, height = px_to_mm(w), px_to_mm(h)
    pdf = FPDF(unit="mm")
    pdf.add_page(format=(width, height))
    # The file is embedded as it is, so that a JPEG is not re-encoded
    pdf.image(filepath, x=0, y=0)
    # pypdf transforms only pages that belong to a writer
    page = PdfWriter(clone_from=BytesIO(pdf.output())).pages[0]

    width_pt, height_pt = page.mediabox.width, page.mediabox.height
    matrix = get_exif_orientation_matrix(orientation, width_pt, height_pt)
    if matrix is not None:
        page.add_transformation(Transformation(matrix))
        if orientation >= 5:  # the orientations 5 to 8 swap width and height
            page.mediabox = RectangleObject((0, 0, height_pt, width_pt))
    return page


def add_grid_pages(
    writer: PdfWriter, pages: list[PageObject], cols: int, rows: int
) -> None:
    """Arrange pages into cols x rows grids on writer."""
    per_page = cols * rows
    for start in range(0, len(pages), per_page):
        batch: list[PageObject] = []
        for src_page in pages[start : start + per_page]:
            if src_page.rotation % 360 != 0:
                tmp = PdfWriter()
                normalized = tmp.add_page(src_page)
                normalized.transfer_rotation_to_content()
                batch.append(normalized)
            else:
                batch.append(src_page)

        cell_w = max(float(p.cropbox.width) for p in batch)
        cell_h = max(float(p.cropbox.height) for p in batch)
        grid_page = writer.add_blank_page(
            width=cols * cell_w, height=rows * cell_h
        )
        for idx, src_page in enumerate(batch):
            row, col = divmod(idx, cols)
            cell_x = col * cell_w
            # PDF coordinates start at the bottom left, so row 0 is at the top
            cell_y = (rows - 1 - row) * cell_h
            box = src_page.cropbox
            tx = cell_x + (cell_w - float(box.width)) / 2 - float(box.left)
            ty = cell_y + (cell_h - float(box.height)) / 2 - float(box.bottom)
            grid_page.merge_transformed_page(
                src_page, Transformation().translate(tx=tx, ty=ty)
            )


def main(
    in_filepaths: list[Path],
    out_filepath: Path,
    layout: tuple[int, int] | None = None,
) -> int:
    console = Console()
    exit_code = 0
    pages: list[PageObject] = []
    for filepath in in_filepaths:
        if filepath.suffix.lower() == ".pdf":
            pages.extend(PdfReader(filepath).pages)
            continue
        try:
            pages.append(image_to_pdf(filepath))
        except Exception:
            console.print(
                f"[red]Error: Could not convert '{filepath}' to a PDF."
            )
            console.print_exception(extra_lines=1, max_frames=1)
            exit_code += 1

    writer = PdfWriter()
    if layout is None or layout == (1, 1):
        for page in pages:
            writer.add_page(page)
    else:
        add_grid_pages(writer, pages, layout[0], layout[1])
    writer.write(out_filepath)
    return exit_code
