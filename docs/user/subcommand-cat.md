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
 Files without a page range use --default-range if specified, or all pages
 otherwise.

 PAGE RANGES are like Python slices.

         Remember, page indices start with zero.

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

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    filename         <file>       [required]                                │
│      fn_pgrgs...      <list[str]>  filenames and/or page ranges              │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --output         -o                  <path>  Output file. If omitted, the    │
│                                              PDF is written to standard      │
│                                              output.                         │
│ --password                           <str>   Document's user or owner        │
│                                              password.                       │
│ --verbose            --no-verbose    <bool>  show page ranges as they are    │
│                                              being read                      │
│                                              [default: no-verbose]           │
│ --default-range                      <str>   Page range for each input       │
│                                              without an explicit range.      │
│ --help                               <bool>  Show this message and exit.     │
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

Note that it is `5`, because the page indices always start at 0.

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

Use `--default-range` to select the same pages from each input. For example,
in a shell that expands wildcards, select the first page of every matching PDF
with:

```
pdfly cat --default-range 0:1 -o output.pdf chapter*.pdf
```

In PowerShell, pass the matching filenames as an array:

```powershell
$inputs = Get-ChildItem -File chapter*.pdf | Select-Object -ExpandProperty FullName
pdfly cat --default-range 0:1 -o output.pdf $inputs
```

An explicit range after a filename overrides the default for that file. This
command takes the first page of `1.pdf` and `3.pdf`, and all pages of `2.pdf`:

```
pdfly cat --default-range 0:1 -o output.pdf 1.pdf 2.pdf : 3.pdf
```

Without `--default-range`, a file without a following range contributes all
its pages. When a wildcard expands to several filenames, a single trailing
range applies only to the last expanded filename.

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
