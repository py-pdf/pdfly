# rm

Remove pages from PDF files.

![Diagram: pdfly rm -o output.pdf input.pdf 1:3 removes the 2nd and 3rd page of a PDF with the pages 1 to 5. The output has the pages 1, 4 and 5.](../diagrams/rm.png)

## Usage

```
$ pdfly rm --help
 Usage: pdfly rm [OPTIONS] {filename} {fn_pgrgs}...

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

╭─ Arguments ─────────────────────────────────────────────────────────────────────────────────────────────╮
│ *    filename         <file>       [required]                                                           │
│ *    fn_pgrgs...      <list[str]>  filenames and/or page ranges [required]                              │
╰─────────────────────────────────────────────────────────────────────────────────────────────────────────╯
╭─ Options ───────────────────────────────────────────────────────────────────────────────────────────────╮
│ *  --output          -o                  <path>  [required]                                             │
│    --verbose             --no-verbose    <bool>  show page ranges as they are being read                │
│                                                  [default: no-verbose]                                  │
│    --human-readable                      <bool>  Page numbers start at 1 and ranges use commas and      │
│                                                  dashes, e.g. 1,6-11. This changes how page numbers are │
│                                                  read, not the output.                                  │
│    --help                                <bool>  Show this message and exit.                            │
╰─────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

## Examples

Remove the 5th page of `document.pdf`, producing `output.pdf`.

```
pdfly rm -o output.pdf document.pdf 4
```

Remove the first and last pages of `document.pdf` and save the remaining pages to `output.pdf`.
Use `--` before the page numbers so the command treats `-1` as the last page.

```
pdfly rm -o output.pdf document.pdf -- 0 -1
```

Remove the first page and the 6th through 11th pages. With `--human-readable`,
page numbers start at 1 and both ends of a range are included.

```
pdfly rm --human-readable -o output.pdf document.pdf 1,6-11
```
