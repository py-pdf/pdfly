"""Extract the annotations of a PDF document as JSON."""

import json
from pathlib import Path
from typing import Any

from pypdf import PdfReader
from pypdf.generic import (
    ArrayObject,
    BooleanObject,
    ByteStringObject,
    DictionaryObject,
    FloatObject,
    IndirectObject,
    NullObject,
    NumberObject,
    PdfObject,
)

# These keys point back into the document structure (and create cycles)
# or hold appearance streams, so they are not part of the exported data:
_SKIPPED_KEYS = frozenset({"/AP", "/P", "/Parent", "/Popup"})


def _scalar_to_python(obj: object) -> Any:  # noqa: ANN401
    """Convert a pypdf object without children to a plain Python value."""
    if isinstance(obj, BooleanObject):
        return obj.value
    if isinstance(obj, NumberObject):
        return int(obj)
    if isinstance(obj, FloatObject):
        return float(obj)
    if isinstance(obj, ByteStringObject):
        return bytes(obj).hex()
    if isinstance(obj, NullObject) or obj is None:
        return None
    # Names and text strings:
    return str(obj) if isinstance(obj, PdfObject) else obj


def _to_python(
    obj: object,
    page_indices: dict[int, int],
    seen: frozenset[int] = frozenset(),
) -> Any:  # noqa: ANN401
    """
    Convert a pypdf object to plain Python types that json can dump.

    page_indices maps the object numbers of the pages to their page index.
    """
    if isinstance(obj, IndirectObject):
        if obj.idnum in page_indices:
            # The target of a link. The page itself is not exported, as its
            # links lead to more pages.
            return {"page_index": page_indices[obj.idnum]}
        if obj.idnum in seen:
            return f"{obj.idnum} {obj.generation} R"
        return _to_python(obj.get_object(), page_indices, seen | {obj.idnum})
    if isinstance(obj, DictionaryObject):
        return {
            str(key): _to_python(value, page_indices, seen)
            for key, value in obj.items()
            if key not in _SKIPPED_KEYS
        }
    if isinstance(obj, ArrayObject):
        return [_to_python(item, page_indices, seen) for item in obj]
    return _scalar_to_python(obj)


def main(pdf: Path) -> None:
    reader = PdfReader(str(pdf))
    page_indices = {
        page.indirect_reference.idnum: page_index
        for page_index, page in enumerate(reader.pages)
        if page.indirect_reference is not None
    }
    annotations = [
        {"page_index": page_index, **annotation}
        for page_index, page in enumerate(reader.pages)
        for annotation in _to_python(page.get("/Annots", []), page_indices)
        if isinstance(annotation, dict)
    ]
    print(json.dumps(annotations, indent=2))
