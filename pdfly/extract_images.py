"""
Extract images from PDF without resampling or altering.

Adapted from work by Sylvain Pelissier
http://stackoverflow.com/questions/2693820/extract-images-from-pdf-without-resampling-in-python

Example:
    pdfly extract-images input.pdf
        Extract the images from all pages

    pdfly extract-images input.pdf --output-dir images
        Extract the images into the images directory

    pdfly extract-images input.pdf 2
        Extract the images from the third page only

    pdfly extract-images input.pdf 0:3
        Extract the images from the first three pages

    pdfly extract-images input.pdf -- -1
        Extract the images from the last page

    pdfly extract-images --human-readable input.pdf 1,6-11
        Extract the images from the first page and the 6th through 11th pages

PAGE RANGES are like Python slices: page indices start with zero by default.
When using page ranges that start with a negative value, a two-hyphen
symbol -- must be used to separate them from the command line options.

With --human-readable, page numbers start at 1, and ranges use commas and
dashes instead of colons. Both ends of a range are included. The names of the
extracted files still start with the zero-based page index.

"""

import sys
from pathlib import Path

from pypdf import PdfReader

from ._utils import select_page_indices


def main(
    pdf: Path,
    page_range: str = ":",
    output_dir: Path | None = None,
    human_readable: bool = False,
) -> None:
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
    reader = PdfReader(str(pdf))
    page_indices = select_page_indices(
        page_range, len(reader.pages), human_readable
    )
    extracted_images: list[str] = []
    for page_index in page_indices:
        page0 = reader.pages[page_index]
        for image_file_object in page0.images:
            file_name = f"{page_index:04d}-{image_file_object.name}"
            path = (
                Path(file_name)
                if output_dir is None
                else output_dir / file_name
            )
            data = image_file_object.data
            if data is None:
                print(
                    f"Skipped {file_name}: pypdf could not read its data.",
                    file=sys.stderr,
                )
                continue
            with open(path, "wb") as fp:
                fp.write(data)
            extracted_images.append(str(path))

    if len(extracted_images) == 0:
        print("No image found.")
    else:
        print(f"Extracted {len(extracted_images)} images:")
        for extracted_path in extracted_images:
            print(f"- {extracted_path}")
