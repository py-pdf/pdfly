# cat

The cat command can split / extract pages from a PDF. It can also
join/merge/combine multiple PDF documents into a single one.

![Diagram: pdfly cat -o output.pdf a.pdf b.pdf 1: puts the pages A1 and A2 of a.pdf and the pages B2 and B3 of b.pdf one after the other. The page range 1: skips the first page of b.pdf.](../diagrams/cat.png)

## Usage

```
$ pdfly cat --help
 Usage: pdfly cat [OPTIONS] {filename} [fn_pgrgs]...

 Concatenate pages from PDF files into a single PDF file.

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
     pdfly cat -o output.pdf head.pdf -- content.pdf :6 7: tail.pdf -1

         Concatenate all of head.pdf, all but page seven of content.pdf,
         and the last page of tail.pdf, producing output.pdf.

     pdfly cat chapter*.pdf >book.pdf

         You can specify the output file by redirection.

     pdfly cat chapter?.pdf chapter10.pdf >book.pdf

         In case you don't want chapter 10 before chapter 2.

     pdfly cat --human-readable -o output.pdf document.pdf 1,6-11

         Extract the first page and the 6th through 11th pages.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    filename         <file>       [required]                                │
│      fn_pgrgs...      <list[str]>  filenames and/or page ranges              │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --output          -o                  <path>  Output file. If omitted, the   │
│                                               PDF is written to standard     │
│                                               output.                        │
│ --password                            <str>   Document's user or owner       │
│                                               password.                      │
│ --verbose             --no-verbose    <bool>  show page ranges as they are   │
│                                               being read                     │
│                                               [default: no-verbose]          │
│ --human-readable                      <bool>  Page numbers start at 1 and    │
│                                               ranges use commas and dashes,  │
│                                               e.g. 1,6-11. This changes how  │
│                                               page numbers are read, not the │
│                                               output.                        │
│ --help                                <bool>  Show this message and exit.    │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## Examples

### Split a PDF

Get the second, third, and fourth page of a PDF:

```
pdfly cat input.pdf 1:4 -o out.pdf
```

### Extract a Page

Get the sixt page of a PDF:

```
pdfly cat input.pdf 5 -o out.pdf
```

Note that it is `5`, because the page indices start at 0 by default.

### Use page numbers that start at 1

Get the first page and the 6th through 11th pages of a PDF. With
`--human-readable`, page numbers start at 1 like in most PDF viewers, and both
ends of a range are included:

```
pdfly cat --human-readable -o out.pdf input.pdf 1,6-11
```

### Specify a negative index

Get the last page of a PDF:

```
pdfly cat -o out.pdf input.pdf -- -1
```

`--` must be used to escape negative indices.

### Concatenate two PDFs

Just combine two PDF files so that the pages come right after each other:

```
pdfly cat input1.pdf input2.pdf -o out.pdf
```

### Apply a page range to multiple files

A page range applies only to the filename immediately before it. Repeat the
range after every file to select the same pages from each input:

```
pdfly cat -o output.pdf 1.pdf 0:1 2.pdf 0:1 3.pdf 0:1
```

When `*.pdf` expands to several files, a single trailing `0:1`
applies only to the last expanded filename. Put `0:1` after each filename when
the first page of every matching PDF is wanted. A file without a following
range contributes all of its pages.

### Write the result to standard output

Without `-o`, the PDF is written to standard output, so it can be redirected
to a file or piped to another command:

```
pdfly cat input.pdf 0:2 > first-pages.pdf
```

### Decrypt a PDF document

```
pdfly cat --password=SECRET doc.pdf -o doc-decrypted.pdf
```
