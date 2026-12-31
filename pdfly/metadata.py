"""Show metadata of a PDF file"""

import stat
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, cast

from pydantic import BaseModel, field_serializer
from pypdf import PdfReader
from pypdf.constants import UserAccessPermissions

from ._utils import OutputOptions

if TYPE_CHECKING:
    from pypdf.generic import DictionaryObject

# The permissions of the standard security handler: name, flag of the /P
# entry and the minimum revision which defines the flag.
PERMISSIONS = (
    ("print", UserAccessPermissions.PRINT, 2),
    ("modify", UserAccessPermissions.MODIFY, 2),
    ("copy", UserAccessPermissions.EXTRACT, 2),
    ("annotate", UserAccessPermissions.ADD_OR_MODIFY, 2),
    ("fill-forms", UserAccessPermissions.FILL_FORM_FIELDS, 3),
    (
        "copy-for-accessibility",
        UserAccessPermissions.EXTRACT_TEXT_AND_GRAPHICS,
        3,
    ),
    ("assemble", UserAccessPermissions.ASSEMBLE_DOC, 3),
    ("print-high-quality", UserAccessPermissions.PRINT_TO_REPRESENTATION, 3),
)


def decode_permissions(p_value: int, revision: int) -> dict[str, bool]:
    """Return which permissions the /P entry of the /Encrypt dict grants."""
    return {
        name: bool(p_value & flag)
        for name, flag, min_revision in PERMISSIONS
        if revision >= min_revision
    }


def format_permissions(encryption: "EncryptionData | None") -> str:
    """Summarize the permissions on one line, naming the shorter list."""
    if encryption is None:
        return "all (not encrypted)"
    allowed = [name for name, ok in encryption.permissions.items() if ok]
    denied = [name for name, ok in encryption.permissions.items() if not ok]
    if not denied:
        return "all"
    if not allowed:
        return "none"
    if len(denied) <= len(allowed):
        return f"all except {', '.join(denied)}"
    return f"only {', '.join(allowed)}"


class EncryptionData(BaseModel):
    revision: int
    v_value: int
    permissions: dict[str, bool]


def get_encryption_data(reader: PdfReader) -> EncryptionData:
    """
    Read the encryption dictionary of an encrypted PDF.

    The encryption dictionary itself is not encrypted, so it can be read
    without the password.
    """
    # PdfReader already checked the types of these entries
    encrypt = cast("DictionaryObject", reader.trailer["/Encrypt"].get_object())
    revision = cast("int", encrypt["/R"])
    # /P is a signed 32-bit integer, which some producers write as negative
    p_value = cast("int", encrypt["/P"]) & 0xFFFFFFFF
    return EncryptionData(
        # /V is optional and defaults to 0
        v_value=cast("int", encrypt.get("/V", 0)),
        revision=revision,
        permissions=decode_permissions(p_value, revision),
    )


class MetaInfo(BaseModel):
    encryption: EncryptionData | None = None
    pdf_file_version: str
    pages: int | None = None
    page_mode: str | None = None
    page_layout: str | None = None
    attachments: str = "unknown"
    id1: bytes | None = None
    id2: bytes | None = None
    images: list[int] = []

    # PDF /Info dictionary
    author: str | None = None
    creation_date: datetime | None = None
    creator: str | None = None
    keywords: str | None = None
    producer: str | None = None
    subject: str | None = None
    title: str | None = None

    # OS Information
    file_permissions: str
    file_size: int  # in bytes
    creation_time: datetime
    modification_time: datetime
    access_time: datetime

    @field_serializer("id1", "id2", when_used="json")
    def _serialize_pdf_id(self, value: bytes | None) -> str:
        # The PDF /ID entries are binary data, not UTF-8 strings.
        return value.hex() if value is not None else ""


def main(pdf: Path, output: OutputOptions) -> None:
    reader = PdfReader(str(pdf))
    if reader.is_encrypted:
        pdf_stat = pdf.stat()
        meta = MetaInfo(
            encryption=get_encryption_data(reader),
            pdf_file_version=reader.pdf_header,
            # OS Info
            file_permissions=f"{stat.filemode(pdf_stat.st_mode)}",
            file_size=pdf_stat.st_size,
            creation_time=datetime.fromtimestamp(pdf_stat.st_ctime),
            modification_time=datetime.fromtimestamp(pdf_stat.st_mtime),
            access_time=datetime.fromtimestamp(pdf_stat.st_atime),
        )
    else:
        info = reader.metadata
        pdf_stat = pdf.stat()
        pdf_id = reader.trailer.get("/ID")
        meta = MetaInfo(
            pages=len(reader.pages),
            page_mode=reader.page_mode,
            pdf_file_version=reader.pdf_header,
            page_layout=reader.page_layout,
            attachments=str(list(reader.attachments.keys())),
            # pypdf decodes strings which look like text, but /ID is binary data
            id1=pdf_id[0].original_bytes if pdf_id is not None else None,
            id2=(
                pdf_id[1].original_bytes
                if pdf_id is not None and len(pdf_id) >= 2
                else None
            ),
            # OS Info
            file_permissions=f"{stat.filemode(pdf_stat.st_mode)}",
            file_size=pdf_stat.st_size,
            creation_time=datetime.fromtimestamp(pdf_stat.st_ctime),
            modification_time=datetime.fromtimestamp(pdf_stat.st_mtime),
            access_time=datetime.fromtimestamp(pdf_stat.st_atime),
            images=[
                len(image.data or b"")
                for page in reader.pages
                for image in page.images
            ],
        )
        if info is not None:
            meta.author = info.author
            meta.creation_date = info.creation_date
            meta.creator = info.creator
            # Pending https://github.com/py-pdf/pypdf/pull/2939 to be able to access .keywords:
            meta.keywords = info.get("/Keywords")
            meta.producer = info.producer
            meta.subject = info.subject
            meta.title = info.title

    if output == OutputOptions.json:
        print(meta.model_dump_json())
    else:
        from rich.console import Console
        from rich.table import Table

        table = Table(title="PDF Data")
        table.add_column(
            "Attribute", justify="right", style="cyan", no_wrap=True
        )
        table.add_column("Value", style="white")

        if meta.title:
            table.add_row("Title", meta.title)
        if meta.author:
            table.add_row("Author", meta.author)
        if meta.creation_date:
            table.add_row("CreationDate", str(meta.creation_date))
        if meta.creator:
            table.add_row("Creator", meta.creator)
        if meta.producer:
            table.add_row("Producer", meta.producer)
        if meta.subject:
            table.add_row("Subject", meta.subject)
        if meta.keywords:
            table.add_row("Keywords", meta.keywords)
        table.add_row("Pages", f"{meta.pages:,}" if meta.pages else "unknown")
        table.add_row("Encrypted", "yes" if meta.encryption else "no")
        table.add_row("Permissions", format_permissions(meta.encryption))
        table.add_row("PDF File Version", meta.pdf_file_version)
        table.add_row("Page Layout", meta.page_layout)
        table.add_row("Page Mode", meta.page_mode)
        table.add_row("PDF ID", f"ID1={meta.id1!r} ID2={meta.id2!r}")
        embedded_fonts: set[str] = set()
        unembedded_fonts: set[str] = set()
        if not reader.is_encrypted:
            for page in reader.pages:
                emb, unemb = page._get_fonts()
                embedded_fonts = embedded_fonts.union(set(emb))
                unembedded_fonts = unembedded_fonts.union(set(unemb))
            table.add_row(
                "Fonts (unembedded)", ", ".join(sorted(unembedded_fonts))
            )
            table.add_row(
                "Fonts (embedded)", ", ".join(sorted(embedded_fonts))
            )
        table.add_row("Attachments", meta.attachments)
        table.add_row(
            "Images", f"{len(meta.images)} images ({sum(meta.images):,} bytes)"
        )

        enc_table = Table(title="Encryption information")
        enc_table.add_column(
            "Attribute", justify="right", style="cyan", no_wrap=True
        )
        enc_table.add_column("Value", style="white")
        if meta.encryption:
            enc_table.add_row(
                "Security Handler Revision Number",
                str(meta.encryption.revision),
            )
            enc_table.add_row("V value", str(meta.encryption.v_value))

        os_table = Table(title="Operating System Data")
        os_table.add_column(
            "Attribute", justify="right", style="cyan", no_wrap=True
        )
        os_table.add_column("Value", style="white")
        os_table.add_row("File Name", f"{pdf}")
        os_table.add_row("File Permissions", f"{meta.file_permissions}")
        os_table.add_row("File Size", f"{meta.file_size:,} bytes")
        os_table.add_row(
            "Creation Time", f"{meta.creation_time:%Y-%m-%d %H:%M:%S}"
        )
        os_table.add_row(
            "Modification Time", f"{meta.modification_time:%Y-%m-%d %H:%M:%S}"
        )
        os_table.add_row(
            "Access Time", f"{meta.access_time:%Y-%m-%d %H:%M:%S}"
        )
        console = Console()
        console.print(os_table)
        console.print(table)
        if meta.encryption:
            console.print(enc_table)
        console.print(
            "Use the 'pagemeta' subcommand to get details about a single page"
        )
