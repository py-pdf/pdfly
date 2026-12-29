"""
Define how the CLI should behave.

Subcommands are added here.
"""

from pathlib import Path
from typing import Annotated, Any

import typer
from pypdf.errors import FileNotDecryptedError
from typer.core import TyperGroup

import pdfly._utils
import pdfly.booklet
import pdfly.cat
import pdfly.check_sign
import pdfly.compress
import pdfly.decrypt
import pdfly.extract_annotated_pages
import pdfly.extract_annotations
import pdfly.extract_images
import pdfly.extract_links
import pdfly.metadata
import pdfly.pagemeta
import pdfly.pdf2md
import pdfly.rm
import pdfly.rotate
import pdfly.sign
import pdfly.uncompress
import pdfly.up2
import pdfly.update_offsets
import pdfly.x2pdf


def version_callback(value: bool) -> None:
    import pypdf

    if value:
        typer.echo(f"pdfly {pdfly.__version__}")
        typer.echo(f"  using pypdf=={pypdf.__version__}")
        raise typer.Exit


class PdflyGroup(TyperGroup):
    """Show a hint instead of a traceback for password-protected PDFs."""

    def invoke(self, ctx: Any) -> Any:  # noqa: ANN401
        try:
            return super().invoke(ctx)
        except Exception as error:
            cause: BaseException | None = error
            while cause is not None:
                if isinstance(cause, FileNotDecryptedError):
                    typer.echo(
                        "Error: the PDF is password protected. Remove the"
                        " password first with:"
                        " pdfly decrypt --password <password>"
                        " input.pdf output.pdf",
                        err=True,
                    )
                    raise typer.Exit(code=1) from error
                cause = cause.__cause__
            raise


entry_point = typer.Typer(
    cls=PdflyGroup,
    add_completion=False,
    help=(
        "pdfly is a pure-python cli application for manipulating PDF files."
    ),
    rich_markup_mode="rich",  # Allows to pretty-print commands documentation
)


@entry_point.callback()
def common(
    ctx: typer.Context,
    version: bool = typer.Option(None, "--version", callback=version_callback),
) -> None:
    pass


@entry_point.command(name="2-up", help=pdfly.up2.__doc__)
def up2(
    pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    out: Path,
) -> None:
    pdfly.up2.main(pdf, out)


@entry_point.command(name="booklet", help=pdfly.booklet.__doc__)
def booklet(
    filename: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    output: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=False,
            resolve_path=False,
        ),
    ],
    blank_page: Annotated[
        Path | None,
        typer.Option(
            "-b",
            "--blank-page-file",
            help="page added if input is odd number of pages",
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ] = None,
    centerfold: Annotated[
        Path | None,
        typer.Option(
            "-c",
            "--centerfold-file",
            help="double-page added if input is missing >= 2 pages",
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ] = None,
) -> None:
    pdfly.booklet.main(filename, output, blank_page, centerfold)


@entry_point.command(name="cat", help=pdfly.cat.__doc__)
def cat(
    filename: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    fn_pgrgs: list[str] | None = typer.Argument(  # noqa: B008
        None, allow_dash=True, help="filenames and/or page ranges"
    ),
    output: Path | None = typer.Option(  # noqa: B008
        None,
        "-o",
        "--output",
        help="Output file. If omitted, the PDF is written to standard output.",
    ),
    password: str = typer.Option(
        None, help="Document's user or owner password."
    ),
    verbose: bool = typer.Option(
        False, help="show page ranges as they are being read"
    ),
) -> None:
    pdfly.cat.main(
        filename, fn_pgrgs, output=output, verbose=verbose, password=password
    )


@entry_point.command(name="check-sign", help=pdfly.check_sign.__doc__)
def check_sign(
    filename: Annotated[
        Path,
        typer.Argument(dir_okay=False, exists=True, resolve_path=True),
    ],
    pem: Annotated[
        Path,
        typer.Option(
            ...,
            dir_okay=False,
            exists=True,
            resolve_path=True,
            help="PEM certificate file",
        ),
    ],
    verbose: bool = typer.Option(
        False, help="Show signature verification details."
    ),
) -> None:
    pdfly.check_sign.main(filename, pem, verbose)


@entry_point.command(name="compress", help=pdfly.compress.__doc__)
def compress(
    pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    output: Annotated[
        Path,
        typer.Argument(
            writable=True,
        ),
    ],
) -> None:
    pdfly.compress.main(pdf, output)


@entry_point.command(
    name="extract-annotated-pages", help=pdfly.extract_annotated_pages.__doc__
)
def extract_annotated_pages(
    input_pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
            help="Input PDF file.",
        ),
    ],
    output_pdf: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            writable=True,
            help="Output PDF file. Defaults to 'input_pdf_annotated'.",
        ),
    ] = None,
) -> None:
    pdfly.extract_annotated_pages.main(input_pdf, output_pdf)


@entry_point.command(
    name="extract-annotations", help=pdfly.extract_annotations.__doc__
)
def extract_annotations(
    pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
) -> None:
    pdfly.extract_annotations.main(pdf)


@entry_point.command(name="extract-images", help=pdfly.extract_images.__doc__)
def extract_images(
    pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    pgrgs: Annotated[
        str,
        typer.Argument(help="page range of the pages to extract images from"),
    ] = ":",
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir",
            help="Directory where extracted images are written.",
            dir_okay=True,
            file_okay=False,
            resolve_path=True,
        ),
    ] = None,
) -> None:
    pdfly.extract_images.main(pdf, pgrgs, output_dir)


@entry_point.command(name="extract-links", help=pdfly.extract_links.__doc__)
def extract_links(
    pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    output_format: pdfly._utils.OutputOptions = typer.Option(  # noqa
        pdfly._utils.OutputOptions.text.value,
        "--format",
        "-f",
        help="Output format",
        show_default=True,
    ),
) -> None:
    pdfly.extract_links.main(pdf, output_format)


@entry_point.command(name="extract-text")
def extract_text(
    pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    output_pattern: Annotated[
        str | None,
        typer.Option(
            "--output-pattern",
            "-o",
            help="Write the text to this file instead of printing it. "
            'If the name contains "{}", every page gets its own file and '
            '"{}" is replaced by the page index, e.g. 0000.',
        ),
    ] = None,
) -> None:
    """Extract text from a PDF file."""
    from pypdf import PdfReader

    reader = PdfReader(str(pdf))
    if not output_pattern:
        for page in reader.pages:
            typer.echo(page.extract_text())
    elif "{}" in output_pattern:
        for page_index, page in enumerate(reader.pages):
            # Same page numbers as in the file names of extract-images
            path = Path(output_pattern.replace("{}", f"{page_index:04d}"))
            path.write_text(page.extract_text() + "\n", encoding="utf-8")
    else:
        text = "".join(page.extract_text() + "\n" for page in reader.pages)
        Path(output_pattern).write_text(text, encoding="utf-8")


@entry_point.command(name="meta", help=pdfly.metadata.__doc__)
def metadata(
    pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    output: pdfly._utils.OutputOptions = typer.Option(  # noqa
        pdfly._utils.OutputOptions.text.value,
        "--output",
        "-o",
        help="output format",
        show_default=True,
    ),
) -> None:
    pdfly.metadata.main(pdf, output)


@entry_point.command(name="pagemeta", help=pdfly.pagemeta.__doc__)
def pagemeta(
    pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    page_index: int,
    output: pdfly._utils.OutputOptions = typer.Option(  # noqa
        pdfly._utils.OutputOptions.text.value,
        "--output",
        "-o",
        help="output format",
        show_default=True,
    ),
) -> None:
    pdfly.pagemeta.main(
        pdf,
        page_index,
        output,
    )


@entry_point.command(name="pdf2md", help=pdfly.pdf2md.__doc__)
def pdf2md(
    pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir",
            "-o",
            help="Folder for the Markdown file and the images. By default,"
            " it is named after the PDF, in the current directory.",
            file_okay=False,
        ),
    ] = None,
) -> None:
    exit_code = pdfly.pdf2md.main(pdf, output_dir or Path(pdf.stem))
    if exit_code:
        raise typer.Exit(code=exit_code)


@entry_point.command(name="rm", help=pdfly.rm.__doc__)
def rm(
    filename: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    output: Path = typer.Option(..., "-o", "--output"),  # noqa
    fn_pgrgs: list[str] = typer.Argument(  # noqa
        ..., help="filenames and/or page ranges"
    ),
    verbose: bool = typer.Option(
        False, help="show page ranges as they are being read"
    ),
) -> None:
    pdfly.rm.main(filename, fn_pgrgs, output, verbose)


@entry_point.command(name="rotate", help=pdfly.rotate.__doc__)
def rotate(
    filename: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    degrees: Annotated[int, typer.Argument(..., help="degrees to rotate")],
    pgrgs: Annotated[str, typer.Argument(..., help="page range")] = ":",
    output: Path = typer.Option(..., "-o", "--output"),  # noqa
) -> None:
    pdfly.rotate.main(filename, output, degrees, pgrgs)


@entry_point.command(name="sign", help=pdfly.sign.__doc__)
def sign(
    filename: Annotated[
        Path,
        typer.Argument(dir_okay=False, exists=True, resolve_path=True),
    ],
    p12: Annotated[
        Path,
        typer.Option(
            ...,
            dir_okay=False,
            exists=True,
            resolve_path=True,
            help="PKCS12 certificate container",
        ),
    ],
    output: Annotated[Path | None, typer.Option("--output", "-o")] = None,
    in_place: bool = typer.Option(False, "--in-place", "-i"),
    p12_password: Annotated[
        str | None,
        typer.Option(
            "--p12-password",
            "-p",
            help="The password to use to decrypt the PKCS12 file.",
        ),
    ] = None,
) -> None:
    pdfly.sign.main(filename, output, in_place, p12, p12_password)


@entry_point.command(name="decrypt", help=pdfly.decrypt.__doc__)
def decrypt(
    input_file: Annotated[
        Path | None,
        typer.Argument(
            dir_okay=False,
            help="Path to the encrypted PDF file, or '-' to read from STDIN.",
        ),
    ] = None,
    output_file: Annotated[
        Path | None,
        typer.Argument(
            dir_okay=False,
            help="Path where the decrypted PDF is written."
            " If omitted, the PDF is written to standard output.",
        ),
    ] = None,
    password: Annotated[
        str | None,
        typer.Option(
            "-p",
            "--password",
            help="The password required to decrypt the PDF.",
        ),
    ] = None,
) -> None:
    pdfly.decrypt.main(input_file, output_file, password)


@entry_point.command(name="uncompress", help=pdfly.uncompress.__doc__)
def uncompress(
    pdf: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    output: Annotated[
        Path,
        typer.Argument(
            writable=True,
        ),
    ],
) -> None:
    pdfly.uncompress.main(pdf, output)


@entry_point.command(name="update-offsets", help=pdfly.update_offsets.__doc__)
def update_offsets(
    file_in: Annotated[
        Path,
        typer.Argument(
            dir_okay=False,
            exists=True,
            resolve_path=True,
        ),
    ],
    file_out: Annotated[Path | None, typer.Option("-o", "--output")] = None,
    encoding: str = typer.Option(
        "ISO-8859-1",
        help="Encoding used to read and write the files, e.g. UTF-8.",
    ),
    verbose: bool = typer.Option(
        False, help="Show progress while processing."
    ),
) -> None:
    pdfly.update_offsets.main(file_in, file_out, encoding, verbose)


@entry_point.command(name="x2pdf", help=pdfly.x2pdf.__doc__)
def x2pdf(
    x: list[
        Annotated[
            Path,
            typer.Argument(
                dir_okay=False,
                exists=True,
                resolve_path=True,
            ),
        ]
    ],
    output: Annotated[
        Path,
        typer.Option(
            "-o",
            "--output",
            writable=True,
        ),
    ],
) -> None:
    exit_code = pdfly.x2pdf.main(x, output)
    if exit_code:
        raise typer.Exit(code=exit_code)
