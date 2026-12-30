import re
from enum import Enum

import typer
from pypdf import PageRange

# Page numbers and ranges such as 6-11, separated by commas
HUMAN_READABLE_PAGE_RANGES = re.compile(
    r"[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*"
)
PAGE_RANGE_HINT = "Use page numbers, commas and dashes, e.g. 1,6-11."


class OutputOptions(Enum):
    json = "json"
    text = "text"


class HumanReadablePageRange(PageRange):
    """
    A page number or a range such as 6-11, as typed by the user.

    Page numbers start at 1 and both ends of a range are included. The text is
    kept, so that messages show it instead of the zero-based slice.
    """

    def __init__(self, text: str) -> None:
        first, _, last = text.partition("-")
        start = page_number_to_index(int(first))
        stop = int(last or first)
        if stop <= start:
            raise typer.BadParameter(
                f"the page range {text} is reversed:"
                " the first page must not be after the last page."
            )
        super().__init__(slice(start, stop))
        self.text = text

    def __str__(self) -> str:
        return self.text


def page_number_to_index(page_number: int) -> int:
    """Convert a page number that starts at 1 to a zero-based index."""
    if page_number < 1:
        raise typer.BadParameter(
            f"there is no page {page_number}: page numbers start at 1."
        )
    return page_number - 1


def is_page_range(text: str, human_readable: bool) -> bool:
    """Tell page ranges from filenames, by their notation only."""
    if human_readable:
        return HUMAN_READABLE_PAGE_RANGES.fullmatch(text) is not None
    return PageRange.valid(text)


def parse_page_ranges(text: str, human_readable: bool) -> list[PageRange]:
    """
    Parse one command line argument.

    A PageRange has no commas, so 1,6-11 becomes two of them.
    """
    if not human_readable:
        return [PageRange(text)]
    if not is_page_range(text, human_readable):
        raise typer.BadParameter(
            f"'{text}' is not a valid page range. {PAGE_RANGE_HINT}"
        )
    return [HumanReadablePageRange(part) for part in text.split(",")]


def select_page_indices(
    text: str, num_pages: int, human_readable: bool
) -> list[int]:
    """Return the zero-based indices of the selected pages, each only once."""
    # ":" is the default of the commands, so it means all pages in both
    # notations
    page_ranges = parse_page_ranges(text, human_readable and text != ":")
    return list(
        dict.fromkeys(
            page_index
            for page_range in page_ranges
            for page_index in range(*page_range.indices(num_pages))
        )
    )
