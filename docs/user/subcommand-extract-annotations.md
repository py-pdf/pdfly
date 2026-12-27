# extract-annotations

Extract the annotations of a PDF document as JSON. Every annotation is exported as a JSON object with the keys of its PDF annotation dictionary, plus a `page_index` key with the 0-based index of the page it is on.

Appearance streams (`/AP`) and the references back to the page and the parent annotation (`/P`, `/Parent`, `/Popup`) are not part of the output.

If an annotation refers to a page, for example a link inside of the document, the page is exported as `{"page_index": 1}`.

## Usage

```
$ pdfly extract-annotations --help

 Usage: pdfly extract-annotations [OPTIONS] {pdf}

 Extract the annotations of a PDF document as JSON.

╭─ Arguments ───────────────────────────────────────────────────╮
│ *    pdf      <file>  [required]                              │
╰───────────────────────────────────────────────────────────────╯
╭─ Options ─────────────────────────────────────────────────────╮
│ --help        <bool>  Show this message and exit.             │
╰───────────────────────────────────────────────────────────────╯
```

## Examples
List the contents of all the comments in `doc.pdf` with `jq`:
```
pdfly extract-annotations doc.pdf | jq -r '.[] | select(."/Contents") | "\(.page_index): \(."/Contents")"'
```
