# pdf2md

Convert a PDF to a folder with a Markdown file and the images of the PDF.

## Usage

```
$ pdfly pdf2md --help
 Usage: pdfly pdf2md [OPTIONS] {pdf}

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

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    pdf      <file>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --output-dir  -o      <dir>   Folder for the Markdown file and the images.   │
│                               By default, it is named after the PDF, in the  │
│                               current directory.                             │
│ --help                <bool>  Show this message and exit.                    │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## Examples

Convert `report.pdf` to `report/report.md`, with the images in `report/images/`.

```
pdfly pdf2md report.pdf
```

Write the files to the folder `notes` instead.

```
pdfly pdf2md report.pdf --output-dir notes
```

Convert only the first three pages.

```
pdfly cat report.pdf :3 -o start.pdf
pdfly pdf2md start.pdf
```

Existing files with the same names are overwritten. Other files in the folder are kept.

## How the text is converted

Most PDFs only contain characters and their positions, but not what is a heading or a list. `pdf2md` thus derives it:

| Markdown | Recognized by |
|---|---|
| Heading | The font is larger than the one of most of the text. The largest size is level 1. |
| Paragraph | The distance between the lines and the indentation of the first line |
| List | A bullet or a number such as `1.` at the start of a line. Nested lists become one list. |
| Bold, italic, code | The name and the properties of the font |
| Image | The position of its top edge. An image that is used repeatedly is written once. |

Images that browsers cannot show, e.g. JPEG 2000 and TIFF, are converted to PNG.

What is not supported:

- Tables: each row becomes a line of text.
- Vector graphics, such as many charts: only their text is extracted.
- Links and footnotes: only their text is extracted.
- Headers, footers and page numbers are not removed.
- Scanned pages without a text layer: the result only contains the images.
