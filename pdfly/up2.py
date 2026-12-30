"""
Put each pair of pages side by side on one page.

Pages 1 and 2 become the left and right half of the first output page,
pages 3 and 4 the left and right half of the second one, and so on.
If the number of pages is odd, the right half of the last output page
stays blank. The page order is not changed; use `pdfly booklet` to
reorder the pages for booklet printing.

Example:
    pdfly 2-up input.pdf output.pdf

"""

from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import FloatObject, RectangleObject


def main(pdf: Path, output: Path) -> None:
    reader = PdfReader(str(pdf))
    writer = PdfWriter()
    for i in range(0, len(reader.pages), 2):
        # pypdf >= 7 only allows merging into pages owned by a writer
        lhs = writer.add_page(reader.pages[i])
        width = float(lhs.mediabox.width)
        # Read the original CropBox before expanding the MediaBox. If the
        # CropBox is implicit, it would otherwise default to the expanded box.
        left_crop = RectangleObject(lhs.cropbox)
        if i + 1 < len(reader.pages):
            rhs = reader.pages[i + 1]
            right_crop = rhs.cropbox
            lhs.merge_translated_page(rhs, tx=width, ty=0, expand=True)
            # Include both visible areas, using the translation just applied.
            lhs.cropbox = RectangleObject(
                (
                    min(left_crop.left, right_crop.left + width),
                    min(left_crop.bottom, right_crop.bottom),
                    max(left_crop.right, right_crop.right + width),
                    max(left_crop.top, right_crop.top),
                )
            )
        else:
            # Extend both boxes by the original page width for the blank half.
            lhs.mediabox[2] = FloatObject(lhs.mediabox.right + width)
            lhs.cropbox = RectangleObject(
                (
                    left_crop.left,
                    left_crop.bottom,
                    left_crop.right + width,
                    left_crop.top,
                )
            )
    with open(output, "wb") as fp:
        writer.write(fp)
    print(f"{output} was created")
