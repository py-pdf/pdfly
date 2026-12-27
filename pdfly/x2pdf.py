"""Convert one or more files to PDF. Each file is a page."""

from io import BytesIO
from pathlib import Path

from fpdf import FPDF
from PIL import ExifTags, Image
from pypdf import PageObject, PdfReader, PdfWriter, Transformation
from pypdf.generic import RectangleObject
from rich.console import Console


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


def main(in_filepaths: list[Path], out_filepath: Path) -> int:
    console = Console()
    exit_code = 0
    writer = PdfWriter()
    for filepath in in_filepaths:
        if filepath.suffix.lower() == ".pdf":
            for page in PdfReader(filepath).pages:
                writer.add_page(page)
            continue
        try:
            writer.add_page(image_to_pdf(filepath))
        except Exception:
            console.print(
                f"[red]Error: Could not convert '{filepath}' to a PDF."
            )
            console.print_exception(extra_lines=1, max_frames=1)
            exit_code += 1
    writer.write(out_filepath)
    return exit_code
