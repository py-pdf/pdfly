"""
Concatenate pages from PDF files into a single PDF file.

Page ranges refer to the previously-named file.
A file not followed by a page range means all the pages of the file.

PAGE RANGES are like Python slices.

        Remember, page indices start with zero by default.

        With --human-readable, page numbers start at 1, and ranges use commas
        and dashes instead of colons. Both ends of a range are included, e.g.
        1,6-11 means the first page and the 6th through 11th pages.

        When using page ranges that start with a negative value a
        two-hyphen symbol -- must be used to separate them from
        the command line options.

        Page range expression examples:

            :     all pages.                   -1    last page.
            22    just the 23rd page.          :-1   all but the last page.
            0:3   the first three pages.       -2    second-to-last page.
            :3    the first three pages.       -2:   last two pages.
            5:    from the sixth page onward.  -3:-1 third & second to last.

        The third, "stride" or "step" number is also recognized.

            ::2       0 2 4 ... to the end.    3:0:-1    3 2 1 but not 0.
            1:10:2    1 3 5 7 9                2::-1     2 1 0.
            ::-1      all pages in reverse order.

Examples
    pdfly cat -o output.pdf head.pdf -- content.pdf :6 7: tail.pdf -1

        Concatenate all of head.pdf, all but page seven of content.pdf,
        and the last page of tail.pdf, producing output.pdf.

    pdfly cat chapter*.pdf >book.pdf

        You can specify the output file by redirection.

    pdfly cat chapter?.pdf chapter10.pdf >book.pdf

        In case you don't want chapter 10 before chapter 2.

    pdfly cat --human-readable -o output.pdf document.pdf 1,6-11

        Extract the first page and the 6th through 11th pages.

"""

# Copyright (c) 2014, Steve Witham <switham_github@mac-guyver.com>.
# All rights reserved. This software is available under a BSD license;
# see https://github.com/py-pdf/pypdf/LICENSE

import sys
from io import BytesIO
from pathlib import Path

import typer
from pypdf import PageRange, PasswordType, PdfReader, PdfWriter
from rich.console import Console

from ._utils import PAGE_RANGE_HINT, is_page_range, parse_page_ranges


def main(
    filename: Path,
    fn_pgrgs: list[str] | None,
    output: Path | None,
    verbose: bool,
    inverted_page_selection: bool = False,
    password: str | None = None,
    human_readable: bool = False,
) -> None:
    console = Console()
    filename_page_ranges = parse_filepaths_and_pagerange_args(
        console, filename, fn_pgrgs, human_readable
    )
    # Without an output file, the PDF is written to standard output.
    # pypdf needs to seek in the stream it writes to, and stdout can be a pipe,
    # so the PDF is first written to a buffer, then copied out. The output file
    # can also be one of the inputs, so it is only opened once all are read.
    output_fh = BytesIO()

    writer = PdfWriter()
    in_fs = {}
    try:
        for filepath, page_ranges in filename_page_ranges:
            if filepath not in in_fs:
                in_fs[filepath] = open(filepath, "rb")

            reader = PdfReader(in_fs[filepath])
            if (
                password is not None
                and reader.decrypt(password) == PasswordType.NOT_DECRYPTED
            ):
                console.print(
                    "[red]Error: the decrypting password provided is invalid"
                )
                sys.exit(1)
            num_pages = len(reader.pages)
            selected_page_nums: list[int] = []
            for page_range in page_ranges:
                if verbose:
                    print(filepath, page_range, file=sys.stderr)
                start, end, step = page_range.indices(num_pages)
                if step < 0:
                    # Mirror a reverse range, so that the checks for a
                    # forward range apply to it
                    start, end = num_pages - 1 - start, num_pages - 1 - end
                if (
                    start < 0
                    or end < 0
                    or start >= num_pages
                    or end > num_pages
                    or start > end
                ):
                    print(
                        f"WARNING: Page range {page_range} is out of bounds",
                        file=sys.stderr,
                    )
                selected_page_nums.extend(
                    range(*page_range.indices(num_pages))
                )
            if inverted_page_selection:
                # All ranges of one file argument are removed from a single
                # copy of the file
                removed = set(selected_page_nums)
                selected_page_nums = [
                    page_num
                    for page_num in range(num_pages)
                    if page_num not in removed
                ]
            append_pages(writer, reader, selected_page_nums)
        writer.write(output_fh)
        pdf_bytes = output_fh.getvalue()
    except Exception as error:
        raise RuntimeError(f"Error while reading {filename}") from error
    finally:
        output_fh.close()
    if output:
        Path(output).write_bytes(pdf_bytes)
    else:
        sys.stdout.flush()
        sys.stdout.buffer.write(pdf_bytes)
        sys.stdout.buffer.flush()
    # In 3.0, input files must stay open until output is written.
    # Not closing the in_fs because this script exits now.


def append_pages(
    writer: PdfWriter, reader: PdfReader, page_nums: list[int]
) -> None:
    """
    Append the pages in the given order. Pages can be repeated.

    If a page is repeated within a single call of PdfWriter.append(), only its
    last copy keeps the links and form fields. So every page is appended once,
    then the other copies are inserted at their positions.
    """
    offset = len(writer.pages)
    # append, unlike add_page, also brings the form fields and bookmarks of
    # the selected pages
    writer.append(reader, pages=list(dict.fromkeys(page_nums)))
    seen: set[int] = set()
    for position, page_num in enumerate(page_nums, start=offset):
        if page_num in seen:
            writer.merge(
                position, reader, pages=[page_num], import_outline=False
            )
        seen.add(page_num)


def group_page_ranges_by_file(
    args: list[str],
    human_readable: bool = False,
) -> list[tuple[str, list[PageRange]]]:
    """
    Group the page ranges with the filename that precedes them.

    The first argument must be a filename. A filename that is not followed by
    a page range stands for all pages of the file. A file that is named twice
    forms two groups.
    """
    groups: list[tuple[str, list[PageRange]]] = []
    for arg in args:
        if groups and is_page_range(arg, human_readable):
            groups[-1][1].extend(parse_page_ranges(arg, human_readable))
        else:
            groups.append((arg, []))
    return [
        (filename, page_ranges or [PageRange(":")])
        for filename, page_ranges in groups
    ]


def parse_filepaths_and_pagerange_args(
    console: Console,
    filename: Path,
    fn_pgrgs: list[str] | None,
    human_readable: bool = False,
) -> list[tuple[Path, list[PageRange]]]:
    fn_pgrgs_l = [str(filename), *(fn_pgrgs or [])]
    filename_page_ranges, invalid_filepaths = [], []
    for filepath, page_ranges in group_page_ranges_by_file(
        fn_pgrgs_l, human_readable
    ):
        if Path(filepath).is_file():
            filename_page_ranges.append((Path(filepath), page_ranges))
        else:
            invalid_filepaths.append(filepath)
    if invalid_filepaths and human_readable:
        raise typer.BadParameter(
            f"'{' '.join(invalid_filepaths)}' is neither an existing file"
            f" nor a valid page range. {PAGE_RANGE_HINT}"
        )
    if invalid_filepaths:
        console.print(
            f"[red]Error: invalid file path or page range provided: {' '.join(invalid_filepaths)}"
        )
        sys.exit(2)
    return filename_page_ranges
