# extract-text

Extract text from a PDF file.
## Usage

```
$ pdfly extract-text --help
 Usage: pdfly extract-text [OPTIONS] {pdf}

 Extract text from a PDF file.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    pdf      <file>  [required]                                             │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --output-pattern  -o      <str>   Write the text to this file instead of     │
│                                   printing it. If the name contains "{}",    │
│                                   every page gets its own file and "{}" is   │
│                                   replaced by the page index, e.g. 0000.     │
│ --help                    <bool>  Show this message and exit.                │
╰──────────────────────────────────────────────────────────────────────────────╯

```

## Examples

Extract the text from the 10th page of `document.pdf`, redirecting the output into `page.txt`. pdfly encodes redirected output as UTF-8, unless the environment variable `PYTHONIOENCODING` is set. Windows PowerShell 5.1 re-encodes it, which can garble non-ASCII characters, so use `-o` there as shown below.

```
pdfly cat document.pdf 9 -o page.pdf

pdfly extract-text page.pdf > page.txt
```

Write the text of `document.pdf` to `document.txt`. An existing file is overwritten.

```
pdfly extract-text document.pdf -o document.txt
```

Write the text of every page to its own file: `page-0000.txt`, `page-0001.txt` and so on.

```
pdfly extract-text document.pdf -o "page-{}.txt"
```
