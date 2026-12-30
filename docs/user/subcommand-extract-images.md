# extract-images

Extract images from PDF without resampling or altering (see [issue #200](https://github.com/py-pdf/pdfly/issues/200))

## Usage

```
$ pdfly extract-images --help
 Usage: pdfly extract-images [OPTIONS] {pdf} [pgrgs]

 Extract images from PDF without resampling or altering.

 Adapted from work by Sylvain Pelissier
 http://stackoverflow.com/questions/2693820/extract-images-from-pdf-without-res
 ampling-in-python

 Example:
     pdfly extract-images input.pdf
         Extract the images from all pages

     pdfly extract-images input.pdf --output-dir images
         Extract the images into the images directory

     pdfly extract-images input.pdf 2
         Extract the images from the third page only

     pdfly extract-images input.pdf 0:3
         Extract the images from the first three pages

     pdfly extract-images input.pdf -- -1
         Extract the images from the last page

     pdfly extract-images --human-readable input.pdf 1,6-11
         Extract the images from the first page and the 6th through 11th pages

 PAGE RANGES are like Python slices: page indices start with zero by default.
 When using page ranges that start with a negative value, a two-hyphen
 symbol -- must be used to separate them from the command line options.

 With --human-readable, page numbers start at 1, and ranges use commas and
 dashes instead of colons. Both ends of a range are included. The names of the
 extracted files still start with the zero-based page index.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    pdf        <file>  [required]                                           │
│      pgrgs      <str>   page range of the pages to extract images from       │
│                         [default: :]                                         │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --output-dir            <dir>   Directory where extracted images are         │
│                                 written.                                     │
│ --human-readable        <bool>  Page numbers start at 1 and ranges use       │
│                                 commas and dashes, e.g. 1,6-11. This changes │
│                                 how page numbers are read, not the output.   │
│ --help                  <bool>  Show this message and exit.                  │
╰──────────────────────────────────────────────────────────────────────────────╯

```

## Examples

Extract the first page of `document.pdf` and extract the images present in it.

```
pdfly cat document.pdf 9 -o page.pdf

pdfly extract-text page.pdf
 Extracted 1 images:
 - 0-Im0.png

```

Extract the images from the first page and the 6th through 11th pages. With
`--human-readable`, page numbers start at 1 and both ends of a range are
included. The names of the extracted files still start with the zero-based page
index, e.g. `0005-Im0.png` for an image on the 6th page.

```
pdfly extract-images --human-readable document.pdf 1,6-11
```
