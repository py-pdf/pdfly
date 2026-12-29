"""
Convert a PDF to Markdown, including its images.

The output is a folder with a Markdown file and the images:

    input/
        input.md
        images/
            0000-0.png
            0003-0.jpg

Headings, paragraphs, lists, code and bold or italic text are recognized by
the fonts and the positions of the text, as most PDFs do not contain this
information. The result is thus a good start, but not always perfect.
Tables are not reconstructed: each of their rows becomes a line of text.

Examples
    pdfly pdf2md input.pdf
        Write input/input.md and the images to input/images/

    pdfly pdf2md input.pdf --output-dir notes
        Write notes/input.md and the images to notes/images/

"""

from __future__ import annotations

import re
import sys
from collections import Counter
from dataclasses import dataclass
from io import BytesIO
from itertools import pairwise
from statistics import median
from typing import TYPE_CHECKING

from pypdf import PdfReader

if TYPE_CHECKING:
    from pathlib import Path

    from pypdf._page import ImageFile

    from ._page_content import PageContent, PlacedImage, Span, Style

IMAGE_DIR = "images"
MAX_HEADING_LEVEL = 6
# Browsers, and thus most Markdown viewers, cannot show e.g. JPEG 2000 or TIFF
WEB_IMAGE_TYPES = {"gif", "jpeg", "jpg", "png", "webp"}
PNG_MODES = {"1", "L", "LA", "P", "RGB", "RGBA", "I;16"}

# All distances are relative to the font size, unless stated otherwise
MIN_HEADING_SIZE = 1.15  # relative to the size of the body text
MAX_BASELINE_SHIFT = 0.5  # sub- and superscripts stay on their line
MAX_BACKWARD_MOVE = 1.0  # more starts a new line, less is kerning
MAX_LINE_PITCH = 2.2  # lines further apart are never one paragraph
DEFAULT_LINE_PITCH = 1.2
MIN_PARAGRAPH_INDENT = 0.8
PARAGRAPH_GAP = 1.25  # relative to the usual line pitch of the page
CELL_GAP = 1.5  # wider than the spaces of justified text
WORD_GAP = 0.475  # relative to the width of a space, as in pypdf

BULLET = re.compile(r"[•◦▪▫‣●○■□∙·\uf0b7\uf0a7–*-]\s+(?=\S)")  # noqa: RUF001
NUMBER = re.compile(r"\d{1,3}[.)]\s+(?=\S)")
DOT_LEADER = re.compile(r"(?:\. ?){5}")  # as in a table of contents
# An underscore inside of a word has no meaning in Markdown
SPECIAL_CHARACTERS = re.compile(r"([\\`*\[\]<]|(?<![^\W_])_|_(?![^\W_]))")
BLOCK_START = re.compile(r"(?:#{1,6}(?=\s|$)|[-+](?=\s|$)|>|~~~|[-=]{2,}$)")
LONG_NUMBER = re.compile(r"(\d+)([.)])(?=\s|$)")
HYPHENATED_END = re.compile(r"(?<=[^\W\d_])[-\u00ad\u2010]$")


@dataclass
class Line:
    """Strings on one baseline; x and y are along and across the baseline."""

    spans: list[Span]
    direction: tuple[float, float]
    x: float
    y: float
    end_x: float

    @property
    def size(self) -> float:
        """The font size that most characters of the line have."""
        return get_most_common_size(self.spans)

    @property
    def is_monospaced(self) -> bool:
        return all(
            span.style.monospaced for span in self.spans if span.text.strip()
        )

    @property
    def is_row(self) -> bool:
        """Whether this looks like a row of a table, not like a sentence."""
        spans = [span for span in self.spans if span.text.strip()]
        return bool(DOT_LEADER.search(self.get_text())) or any(
            project(span.start, self.direction)[0]
            - project(previous.end, self.direction)[0]
            > CELL_GAP * self.size
            for previous, span in pairwise(spans)
        )

    def get_segments(self) -> list[tuple[str, Style]]:
        """Get the text with its style, with spaces for the word gaps."""
        segments: list[tuple[str, Style]] = []
        end_x = self.x
        for span in self.spans:
            x = project(span.start, self.direction)[0]
            text = span.text
            if segments and x - end_x > WORD_GAP * span.space_width:
                text = f" {text}"
            segments.append((text, span.style))
            end_x = project(span.end, self.direction)[0]
        return segments

    def get_text(self) -> str:
        text = "".join(text for text, _ in self.get_segments())
        return " ".join(text.split())


@dataclass
class Block:
    """Consecutive lines that form a heading, a paragraph and so on."""

    kind: str  # heading, code, item, row or paragraph
    lines: list[Line]
    level: int = 0  # of a heading


@dataclass
class DocumentStyle:
    """The font sizes and the font type that the document uses."""

    body_size: float
    heading_sizes: list[float]
    is_monospaced: bool

    def get_heading_level(self, line: Line) -> int:
        """Get the level of a heading, or 0 for other text."""
        if line.size not in self.heading_sizes:
            return 0
        return min(
            self.heading_sizes.index(line.size) + 1,
            MAX_HEADING_LEVEL,
        )


def main(pdf: Path, output_dir: Path) -> int:
    try:
        from ._page_content import get_page_content
    except ImportError:
        print(
            "Error: pdf2md needs a version of pypdf that is newer than 7.4.2.",
            file=sys.stderr,
        )
        return 1

    if output_dir.exists() and not output_dir.is_dir():
        print(
            f"Error: {output_dir} is not a folder. Use --output-dir.",
            file=sys.stderr,
        )
        return 1

    reader = PdfReader(pdf)
    contents = [get_page_content(page) for page in reader.pages]

    output_dir.mkdir(parents=True, exist_ok=True)
    image_writer = ImageWriter(output_dir)
    markdown = convert_to_markdown(contents, image_writer)
    markdown_path = output_dir / f"{pdf.stem}.md"
    markdown_path.write_text(markdown, encoding="utf-8")
    print(f"Wrote {markdown_path} with {image_writer.count} images.")
    return 0


class ImageWriter:
    """Write images to the output folder, each of them only once."""

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = output_dir
        self.count = 0
        self._links: dict[tuple[int, int], str] = {}

    def write(self, placed: PlacedImage, page_index: int, number: int) -> str:
        """Write the image and return its link, or "" if it is unreadable."""
        reference = placed.image.indirect_reference
        key = (reference.idnum, reference.generation) if reference else None
        if key in self._links:
            return self._links[key]
        link = self._write_file(placed, f"{page_index:04d}-{number}")
        if key is not None:
            self._links[key] = link
        return link

    def _write_file(self, placed: PlacedImage, stem: str) -> str:
        try:
            data, extension = get_web_image(placed.image)
        except Exception as error:
            # One broken image is no reason to lose the rest of the document
            print(f"Skipped image {stem}: {error}", file=sys.stderr)
            return ""
        path = self.output_dir / IMAGE_DIR / f"{stem}.{extension}"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
        self.count += 1
        return f"![]({IMAGE_DIR}/{path.name})"


def get_web_image(image: ImageFile) -> tuple[bytes, str]:
    """Get the data and extension of an image; as PNG if browsers need it."""
    # The name comes from the PDF, so nothing but a known extension is used
    extension = image.name.rpartition(".")[2].lower()
    if image.data is not None and extension in WEB_IMAGE_TYPES:
        return image.data, extension
    picture = image.image
    if picture is None:
        raise ValueError("pypdf could not read its data.")
    if picture.mode not in PNG_MODES:
        picture = picture.convert("RGB")
    buffer = BytesIO()
    picture.save(buffer, format="PNG")
    return buffer.getvalue(), "png"


def convert_to_markdown(
    contents: list[PageContent], image_writer: ImageWriter
) -> str:
    """Convert the content of all pages and write the images."""
    pages = [create_lines(content.spans) for content in contents]
    style = get_document_style([line for lines in pages for line in lines])
    parts: list[tuple[str, str]] = []  # kind and Markdown
    for page_index, (content, lines) in enumerate(zip(contents, pages)):
        blocks = create_blocks(lines, style)
        images: dict[int, list[str]] = {}
        for number, placed in enumerate(content.images):
            link = image_writer.write(placed, page_index, number)
            if link:
                position = find_image_position(placed, blocks)
                images.setdefault(position, []).append(link)
        for position in range(len(blocks) + 1):
            parts.extend(("image", link) for link in images.get(position, []))
            if position < len(blocks):
                block = blocks[position]
                parts.append((block.kind, render_block(block)))
    return join_parts(parts)


def join_parts(parts: list[tuple[str, str]]) -> str:
    """Join blocks by a blank line, but the items of a list by a newline."""
    markdown = ""
    previous_kind = ""
    for kind, text in parts:
        if markdown:
            markdown += "\n" if kind == previous_kind == "item" else "\n\n"
        markdown += text
        previous_kind = kind
    return f"{markdown}\n"


# Layout


def project(
    point: tuple[float, float], direction: tuple[float, float]
) -> tuple[float, float]:
    """Rotate a point, so that text of this direction runs to the right."""
    x, y = point
    a, b = direction
    return (x * a + y * b, y * a - x * b)


def get_most_common_size(spans: list[Span]) -> float:
    """Get the size of most characters, rounded to half a point."""
    sizes: Counter[float] = Counter()
    for span in spans:
        sizes[round(span.size * 2) / 2] += len(span.text.strip())
    return sizes.most_common(1)[0][0] if sizes else 0.0


def create_lines(spans: list[Span]) -> list[Line]:
    """
    Group strings to lines.

    The order of the PDF is kept, as sorting the strings by their position
    would mix the columns of a page.
    """
    lines: list[Line] = []
    for span in spans:
        x, y = project(span.start, span.direction)
        end_x = project(span.end, span.direction)[0]
        line = lines[-1] if lines else None
        if line is not None and continues_line(line, span, x, y):
            line.spans.append(span)
            line.end_x = end_x
        elif span.text.strip():
            lines.append(Line([span], span.direction, x, y, end_x))
    return lines


def continues_line(line: Line, span: Span, x: float, y: float) -> bool:
    size = max(line.spans[0].size, span.size)
    return (
        all(
            abs(new - old) < 0.01
            for new, old in zip(span.direction, line.direction)
        )
        and abs(y - line.y) <= MAX_BASELINE_SHIFT * size
        and x >= line.end_x - MAX_BACKWARD_MOVE * size
    )


def get_document_style(lines: list[Line]) -> DocumentStyle:
    spans = [span for line in lines for span in line.spans]
    body_size = get_most_common_size(spans)
    character_count = sum(len(span.text) for span in spans)
    monospaced_count = sum(
        len(span.text) for span in spans if span.style.monospaced
    )
    return DocumentStyle(
        body_size=body_size,
        heading_sizes=sorted(
            {
                line.size
                for line in lines
                if line.size >= MIN_HEADING_SIZE * body_size > 0
            },
            reverse=True,
        ),
        # Then the font does not tell what is code
        is_monospaced=2 * monospaced_count > character_count,
    )


def get_paragraph_pitch(lines: list[Line]) -> float:
    """Get the largest distance between two lines of one paragraph."""
    pitches = [
        (line.y - next_line.y) / line.size
        for line, next_line in pairwise(lines)
        if line.size == next_line.size
        and line.direction == next_line.direction
        and 0 < line.y - next_line.y <= MAX_LINE_PITCH * line.size
    ]
    return PARAGRAPH_GAP * (median(pitches) if pitches else DEFAULT_LINE_PITCH)


def create_blocks(lines: list[Line], style: DocumentStyle) -> list[Block]:
    """Group the lines of a page to headings, paragraphs and so on."""
    paragraph_pitch = get_paragraph_pitch(lines)
    blocks: list[Block] = []
    for line in lines:
        level = style.get_heading_level(line)
        text = line.get_text()
        if level:
            kind = "heading"
        elif line.is_monospaced and not style.is_monospaced:
            kind = "code"
        elif BULLET.match(text) or NUMBER.match(text):
            kind = "item"
        elif line.is_row:
            kind = "row"
        else:
            kind = "paragraph"
        if blocks and continues_block(
            blocks[-1], line, kind, level, paragraph_pitch
        ):
            blocks[-1].lines.append(line)
        else:
            blocks.append(Block(kind, [line], level))
    return blocks


def continues_block(
    block: Block, line: Line, kind: str, level: int, paragraph_pitch: float
) -> bool:
    previous = block.lines[-1]
    size = max(previous.size, line.size)
    distance = previous.y - line.y
    if previous.direction != line.direction or distance <= 0:
        return False
    if kind == "code":
        # Blank lines are part of the code
        return block.kind == "code" and distance <= 2 * MAX_LINE_PITCH * size
    if kind == "item" or distance > paragraph_pitch * size:
        return False
    if block.kind == "item":
        return (
            kind == "paragraph"
            and line.x > block.lines[0].x - MIN_PARAGRAPH_INDENT * line.size
        )
    return (
        block.kind == kind
        and block.level == level
        and (
            kind == "heading"
            or line.x - previous.x < MIN_PARAGRAPH_INDENT * line.size
        )
    )


def find_image_position(placed: PlacedImage, blocks: list[Block]) -> int:
    """
    Find the index of the block that the image is to be inserted before.

    That is the first block that is under or beside the top edge of the image
    and in the same column. If there is none, the image goes after the last
    block of its column.
    """
    position = len(blocks)
    for index, block in enumerate(blocks):
        line = block.lines[0]
        corners = [project(point, line.direction) for point in placed.corners]
        left, right = min(x for x, _ in corners), max(x for x, _ in corners)
        if (
            min(line.x for line in block.lines) < right
            and max(line.end_x for line in block.lines) > left
        ):
            if line.y < max(y for _, y in corners):
                return index
            position = index + 1
    return position


# Markdown


def render_block(block: Block) -> str:
    if block.kind == "code":
        return render_code(block.lines)
    if block.kind == "row":
        # A backslash at the end of a line is a hard line break
        return "\\\n".join(
            escape_block_start(render_segments(line.get_segments()))
            for line in block.lines
        )
    segments = join_lines(block.lines)
    if block.kind == "heading":
        text = "".join(text for text, _ in segments)
        return f"{'#' * block.level} {escape(' '.join(text.split()))}"
    if block.kind == "item":
        marker, segments = split_marker(segments)
        return f"{marker} {render_segments(segments)}"
    return escape_block_start(render_segments(segments))


def join_lines(lines: list[Line]) -> list[tuple[str, Style]]:
    """Join lines to running text; words are no longer hyphenated."""
    segments: list[tuple[str, Style]] = []
    for line in lines:
        new_segments = line.get_segments()
        if segments:
            text, style = segments[-1]
            text = text.rstrip()
            if HYPHENATED_END.search(text) and new_segments[0][0][0].islower():
                segments[-1] = (text[:-1], style)
            else:
                segments[-1] = (f"{text} ", style)
        segments.extend(new_segments)
    return segments


def split_marker(
    segments: list[tuple[str, Style]],
) -> tuple[str, list[tuple[str, Style]]]:
    """Split the bullet or number from the text of a list item."""
    text = "".join(text for text, _ in segments)
    marker, content = text.split(maxsplit=1)
    skip = len(text) - len(content)
    rest = []
    for segment, style in segments:
        rest.append((segment[skip:], style))
        skip = max(0, skip - len(segment))
    return marker if marker[0].isdecimal() else "-", rest


def merge_segments(
    segments: list[tuple[str, Style]],
) -> list[tuple[str, Style]]:
    """Merge neighbors of the same style; spaces take the style before them."""
    merged: list[tuple[str, Style]] = []
    for text, style in segments:
        if merged and (style == merged[-1][1] or not text.strip()):
            merged[-1] = (merged[-1][0] + text, merged[-1][1])
        else:
            merged.append((text, style))
    return merged


def render_segments(segments: list[tuple[str, Style]]) -> str:
    """Render text with Markdown for bold, italic and monospaced parts."""
    markdown = ""
    for text, style in merge_segments(segments):
        content = " ".join(text.split())
        if not content:
            markdown += " "
            continue
        # Icon fonts are monospaced too, but have no letters
        if style.monospaced and re.fullmatch(r"[^`]*\w[^`]*", content):
            content = f"`{content}`"
        else:
            content = escape(content)
        marker = "*" * (2 * style.bold + style.italic)
        # Emphasis must not start or end with a space
        before = " " if text[0].isspace() else ""
        after = " " if text[-1].isspace() else ""
        markdown += f"{before}{marker}{content}{marker}{after}"
    return " ".join(markdown.split())


def render_code(lines: list[Line]) -> str:
    """Render a code block; positions become spaces and blank lines."""
    left = min(line.x for line in lines)
    character_count = sum(
        len(span.text) for line in lines for span in line.spans
    )
    width = (
        sum(
            project(span.end, line.direction)[0]
            - project(span.start, line.direction)[0]
            for line in lines
            for span in line.spans
        )
        / character_count
    )
    pitches = [previous.y - line.y for previous, line in pairwise(lines)]
    code: list[str] = []
    for index, line in enumerate(lines):
        if index and pitches[index - 1] > 1.5 * min(pitches):
            code.append("")
        text = ""
        for span in line.spans:
            x = project(span.start, line.direction)[0]
            column = round((x - left) / width) if width else 0
            text = text.ljust(column) + span.text
        code.append(text.rstrip())
    content = "\n".join(code)
    longest = max((len(run) for run in re.findall("`+", content)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}\n{content}\n{fence}"


def escape(text: str) -> str:
    """Escape the characters that have a meaning anywhere in Markdown."""
    return SPECIAL_CHARACTERS.sub(r"\\\1", text)


def escape_block_start(text: str) -> str:
    """Escape what would start a heading, list or quote in Markdown."""
    if BLOCK_START.match(text):
        return f"\\{text}"
    return (
        LONG_NUMBER.sub(r"\1\\\2", text, count=1)
        if (LONG_NUMBER.match(text))
        else text
    )
