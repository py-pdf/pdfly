"""Convert one or more files to PDF. Each file is a page."""

import re
from io import BytesIO
from pathlib import Path

from fpdf import FPDF
from PIL import ExifTags, Image
from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from pypdf.generic import RectangleObject
from rich.console import Console

MM_IN_INCH = 25.4
PT_IN_INCH = 72.0

PAPER_SIZES_MM: dict[str, tuple[float, float]] = {
    # ISO 216 A-series (portrait, width x height in mm)
    "a0": (841, 1189),
    "a1": (594, 841),
    "a2": (420, 594),
    "a3": (297, 420),
    "a4": (210, 297),
    "a5": (148, 210),
    "a6": (105, 148),
    "a7": (74, 105),
    "a8": (52, 74),
    "a9": (37, 52),
    "a10": (26, 37),
    # ISO 216 B-series
    "b0": (1000, 1414),
    "b1": (707, 1000),
    "b2": (500, 707),
    "b3": (353, 500),
    "b4": (250, 353),
    "b5": (176, 250),
    "b6": (125, 176),
    "b7": (88, 125),
    "b8": (62, 88),
    "b9": (44, 62),
    "b10": (31, 44),
    # ISO 269 C-series
    "c0": (917, 1297),
    "c1": (648, 917),
    "c2": (458, 648),
    "c3": (324, 458),
    "c4": (229, 324),
    "c5": (162, 229),
    "c6": (114, 162),
    "c7": (81, 114),
    "c8": (57, 81),
    "c9": (40, 57),
    "c10": (28, 40),
    # North American loose sizes
    "letter": (215.9, 279.4),
    "legal": (215.9, 355.6),
}

CUSTOM_FORMAT_RE = re.compile(r"^(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)$")


def px_to_mm(px: float) -> float:
    inch = px / PT_IN_INCH
    return inch * MM_IN_INCH


def mm_to_pt(mm: float) -> float:
    return mm * PT_IN_INCH / MM_IN_INCH


def parse_page_format(page_format: str) -> tuple[float, float]:
    """
    Parse a page format string into ``(width, height)`` in points.

    Accepts ISO A/B/C sizes (``A0``-``A10``, ``B0``-``B10``, ``C0``-``C10``),
    ``Letter``, and ``Legal`` with an optional ``-portrait`` or
    ``-landscape`` suffix (case-insensitive, defaulting to portrait), as well
    as custom millimeter dimensions like ``210x297``.
    """
    normalized = page_format.strip().lower()
    if match := CUSTOM_FORMAT_RE.match(normalized):
        width_mm, height_mm = float(match.group(1)), float(match.group(2))
        if width_mm <= 0 or height_mm <= 0:
            raise ValueError(
                f"Invalid format '{page_format}': dimensions must be positive."
            )
        return mm_to_pt(width_mm), mm_to_pt(height_mm)

    name, sep, orientation = normalized.partition("-")
    if sep and orientation not in {"portrait", "landscape"}:
        raise ValueError(
            f"Invalid orientation '{orientation}' in format '{page_format}'. "
            "Use 'portrait' or 'landscape'."
        )
    if name not in PAPER_SIZES_MM:
        raise ValueError(
            f"Unknown page format '{page_format}'. Use a standard size "
            "(e.g. A4, A4-landscape, Letter, Legal) or WxH in mm "
            "(e.g. 210x297)."
        )

    width_mm, height_mm = PAPER_SIZES_MM[name]
    if orientation == "landscape":
        width_mm, height_mm = height_mm, width_mm
    return mm_to_pt(width_mm), mm_to_pt(height_mm)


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


def add_page_fitted(
    writer: PdfWriter,
    page: PageObject,
    page_size_pt: tuple[float, float],
) -> None:
    """Add a page to writer, scaled to fit and centered on page_size_pt."""
    target_w, target_h = page_size_pt
    src_w = float(page.mediabox.width)
    src_h = float(page.mediabox.height)
    if src_w <= 0 or src_h <= 0:
        writer.add_page(page)
        return

    scale = min(target_w / src_w, target_h / src_h)
    tx = (target_w - src_w * scale) / 2 - float(page.mediabox.left) * scale
    ty = (target_h - src_h * scale) / 2 - float(page.mediabox.bottom) * scale

    blank = writer.add_blank_page(width=target_w, height=target_h)
    transform = Transformation().scale(scale, scale).translate(tx, ty)
    blank.merge_transformed_page(page, transform)


def main(
    in_filepaths: list[Path],
    out_filepath: Path,
    page_format: str | None = None,
) -> int:
    console = Console()
    exit_code = 0
    page_size_pt = (
        parse_page_format(page_format) if page_format is not None else None
    )
    writer = PdfWriter()

    def _append(page: PageObject) -> None:
        if page_size_pt is None:
            writer.add_page(page)
        else:
            add_page_fitted(writer, page, page_size_pt)

    for filepath in in_filepaths:
        if filepath.suffix.lower() == ".pdf":
            for page in PdfReader(filepath).pages:
                _append(page)
            continue
        try:
            _append(image_to_pdf(filepath))
        except Exception:
            console.print(
                f"[red]Error: Could not convert '{filepath}' to a PDF."
            )
            console.print_exception(extra_lines=1, max_frames=1)
            exit_code += 1
    writer.write(out_filepath)
    return exit_code
