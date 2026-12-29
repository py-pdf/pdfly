"""
Collect the text and the images of a page together with their positions.

This uses the text interpreter that pypdf got after version 7.4.2. It is a
private part of pypdf, so only `pdfly pdf2md` imports this module, and only when
it runs: all other commands keep working with older versions of pypdf.
"""

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar, cast

from pypdf import PageObject
from pypdf._page import ImageFile
from pypdf._text_extraction import get_font_cache, mult
from pypdf._text_extraction._interpreter import (
    TextExtractionContext,
    TextRun,
    TextState,
    interpret_content,
)
from pypdf.generic import ArrayObject, DictionaryObject, StreamObject
from pypdf.generic._font import Font

# Font descriptor flags, ISO 32000-2:2020, Table 121
FIXED_PITCH = 1 << 0
ITALIC = 1 << 6
FORCE_BOLD = 1 << 18

# Many fonts, e.g. those of LaTeX, only tell their style by their name
BOLD_NAME = re.compile(r"bold|black|heavy|demi|^cmbx|^sfbx", re.IGNORECASE)
ITALIC_NAME = re.compile(
    r"italic|oblique|^cm(bx)?ti|^cmsl|^sfti", re.IGNORECASE
)
MONOSPACED_NAME = re.compile(
    r"courier|mono|consola|menlo|^cm(sl)?tt|^sftt", re.IGNORECASE
)
MIN_BOLD_WEIGHT = 600


@dataclass(frozen=True)
class Style:
    bold: bool = False
    italic: bool = False
    monospaced: bool = False


@dataclass(frozen=True)
class Span:
    """A shown string; positions are in the coordinates of the page."""

    text: str
    start: tuple[float, float]
    end: tuple[float, float]
    direction: tuple[float, float]  # unit vector along the baseline
    size: float
    space_width: float
    style: Style


@dataclass(frozen=True)
class PlacedImage:
    """A painted image with the corners of the area that it covers."""

    image: ImageFile
    corners: list[tuple[float, float]]


@dataclass
class PageContent:
    """The strings and images of a page, each in the order of painting."""

    spans: list[Span]
    images: list[PlacedImage]


def get_page_content(page: PageObject) -> PageContent:
    """Get the text and the images of a page and its form XObjects."""
    collector = _Collector(page)
    assembler = PositionAssembler(collector)
    collector.active = assembler
    context = TextExtractionContext(
        page.pdf,
        visitor_operand_before=collector.visit_operation,
        has_visitor=True,  # also read pages that only have images
    )
    with get_font_cache(page.pdf) as context.font_cache:
        interpret_content(page, assembler, context, "/Contents")
    return collector.content


def get_style(font: Font) -> Style:
    """Get the style of a font from its descriptor and its name."""
    descriptor = font.font_descriptor
    name = font.name.lstrip("/").rpartition("+")[2]
    weight = str(descriptor.weight)
    return Style(
        bold=bool(descriptor.flags & FORCE_BOLD)
        or (weight.isdecimal() and int(weight) >= MIN_BOLD_WEIGHT)
        or bool(BOLD_NAME.search(name)),
        italic=bool(descriptor.flags & ITALIC)
        or bool(ITALIC_NAME.search(name)),
        monospaced=bool(descriptor.flags & FIXED_PITCH)
        or bool(MONOSPACED_NAME.search(name)),
    )


class _Collector:
    """
    What the assemblers of a page and its form XObjects share.

    The interpreter does not tell the assembler the name of an XObject and
    does not report inline images at all, but the visitor sees both.
    """

    def __init__(self, page: PageObject) -> None:
        self.page = page
        self.content = PageContent([], [])
        self.active: PositionAssembler | None = None
        self.xobject_name = ""
        self._inline_image_count = 0

    def visit_operation(
        self,
        operator: bytes,
        operands: Sequence[object],
        _cm: object,
        _tm: object,
    ) -> None:
        if operator == b"Do":
            self.xobject_name = str(operands[0]) if operands else ""
        elif (
            operator == b"INLINE IMAGE"
            and self.active is not None
            # pypdf only provides the inline images of the page itself
            and not self.active.path
        ):
            self.active.add_image([f"~{self._inline_image_count}~"])
            self._inline_image_count += 1


class PositionAssembler:
    """A pypdf TextAssembler that keeps the position of all strings."""

    # A form XObject inherits the graphics state, ISO 32000-2:2020, 8.10.1
    forms_inherit_text_state: ClassVar[bool] = True

    def __init__(
        self,
        collector: _Collector,
        *,
        state: TextState | None = None,
        form_matrix: list[float] | None = None,
        path: list[str] | None = None,
    ) -> None:
        self.state = TextState() if state is None else state
        self.path = path or []  # the names of the forms around this content
        self._collector = collector
        self._form_matrix = form_matrix or [1.0, 0.0, 0.0, 1.0, 0.0, 0.0]
        # How far strings and TJ numbers moved the text position since the
        # last text positioning operator, in text space units
        self._displacement = 0.0

    def _get_page_matrix(self) -> list[float]:
        """Get the transformation from user space to the page."""
        return mult(self.state.cm_matrix, self._form_matrix)

    def begin_text(self) -> None:
        self._displacement = 0.0

    def end_text(self) -> None:
        pass

    def concatenate_matrix(self) -> None:
        pass

    def set_font(
        self,
        *,
        previous_font_resource: DictionaryObject | None,
        previous_font_size: float,
    ) -> None:
        pass

    def move_text_position(self) -> None:
        self._displacement = 0.0

    def show_text(self, *, run: TextRun | None) -> None:
        if run is None:
            return
        state = self.state
        matrix = mult(
            [1.0, 0.0, 0.0, 1.0, self._displacement, state.rise],
            mult(state.tm_matrix, self._get_page_matrix()),
        )
        advance = run.advance / 1000
        self._displacement += advance
        text = run.get_text()
        if not text or not run.font.interpretable:
            return
        a, b, c, d, x, y = matrix
        scale = math.hypot(a, b)
        self._collector.content.spans.append(
            Span(
                text=text,
                start=(x, y),
                end=(x + advance * a, y + advance * b),
                direction=(a / scale, b / scale) if scale else (1.0, 0.0),
                size=abs(run.font_size) * math.hypot(c, d),
                space_width=abs(
                    run.font.space_width
                    / 1000
                    * run.font_size
                    * state.horizontal_scaling
                    * scale
                ),
                style=get_style(run.font),
            )
        )

    def adjust_text_position(self, *, offset: float) -> None:
        state = self.state
        self._displacement -= (
            offset / 1000 * state.font_size * state.horizontal_scaling
        )

    def begin_xobject(self) -> None:
        self.add_image([*self.path, self._collector.xobject_name])

    def add_image(self, path: list[str]) -> None:
        """Add the painted image; other XObjects are ignored."""
        try:
            # page.images[path] would list all images of the page each time
            image = self._collector.page._get_image(path)
        except KeyError:
            return
        # An image is painted into the unit square, ISO 32000-2:2020, 8.9.5.1
        a, b, c, d, x, y = self._get_page_matrix()
        corners = [
            (x, y),
            (x + a, y + b),
            (x + c, y + d),
            (x + a + c, y + b + d),
        ]
        self._collector.content.images.append(PlacedImage(image, corners))

    def create_form_assembler(
        self, *, xform: StreamObject
    ) -> "PositionAssembler":
        matrix = self._get_page_matrix()
        if "/Matrix" in xform:
            values = cast("ArrayObject", xform["/Matrix"])
            matrix = mult([float(value) for value in values], matrix)
        assembler = PositionAssembler(
            self._collector,
            state=self.state.create_form_state(),
            form_matrix=matrix,
            path=[*self.path, self._collector.xobject_name],
        )
        self._collector.active = assembler
        return assembler

    def add_form_text(self, *, assembler: object) -> None:
        """Do nothing: the form has added its text to the same collector."""

    def end_xobject(self) -> None:
        self._collector.active = self
