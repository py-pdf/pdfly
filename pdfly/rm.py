"""
Remove pages from PDF files.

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
    pdfly rm -o output.pdf document.pdf 2:5

        Remove the 3rd through 5th pages of document.pdf, producing output.pdf.

    pdfly rm -o output.pdf document.pdf -- -1

        Remove the last page of document.pdf, producing output.pdf.

    pdfly rm -o output.pdf document.pdf :-1

        Save only the last page of document.pdf to output.pdf.

    pdfly rm -o output.pdf report.pdf :6 7:

        Save only the 7th page of report.pdf to output.pdf.

    pdfly rm --human-readable -o output.pdf document.pdf 1,6-11

        Remove the first page and the 6th through 11th pages.

"""

from pathlib import Path

from pdfly.cat import main as cat_main


def main(
    filename: Path,
    fn_pgrgs: list[str],
    output: Path,
    verbose: bool,
    human_readable: bool = False,
) -> None:
    cat_main(
        filename,
        fn_pgrgs,
        output,
        verbose,
        inverted_page_selection=True,
        human_readable=human_readable,
    )
