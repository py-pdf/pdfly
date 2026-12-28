# x2pdf

Convert a file to PDF.

Currently supported for "x":

* PNG
* JPG


## Usage

```
$ pdfly x2pdf --help

 Usage: pdfly x2pdf [OPTIONS] {x}...

 Convert one or more files to PDF. Each file is a page.

╭─ Arguments ─────────────────────────────────────────────────────────────────╮
│ *    x...      <list[Path]>  [required]                                     │
╰─────────────────────────────────────────────────────────────────────────────╯
╭─ Options ───────────────────────────────────────────────────────────────────╮
│ *  --output  -o      <path>  [required]                                     │
│    --layout          <str>   Arrange pages in a COLSxROWS grid per output   │
│                              page, e.g. 2x2, 3x3, 1x2, 2x1.                 │
│    --help            <bool>  Show this message and exit.                    │
╰─────────────────────────────────────────────────────────────────────────────╯
```

## Examples

### Single file

```
$ pdfly x2pdf image.jpg -o out.pdf
$ ls -lh
-rw-rw-r-- 1 user user 47K Sep 17 21:49 image.jpg
-rw-rw-r-- 1 user user 49K Sep 17 22:48 out.pdf
```

### Multiple files manually

```
$ pdfly x2pdf image1.jpg image2.jpg -o out.pdf
$ ls -lh
-rw-rw-r-- 1 user user 47K Sep 17 21:49 image1.jpg
-rw-rw-r-- 1 user user 15K Sep 17 21:49 image2.jpg
-rw-rw-r-- 1 user user 64K Sep 17 22:48 out.pdf
```

### Multiple files via *

```
$ pdfly x2pdf *.jpg -o out.pdf
$ ls -lh
-rw-rw-r-- 1 user user 47K Sep 17 21:49 image1.jpg
-rw-rw-r-- 1 user user 15K Sep 17 21:49 image2.jpg
-rw-rw-r-- 1 user user 64K Sep 17 22:48 out.pdf
```

### Combine multiple pages per sheet

Use `--layout COLSxROWS` (for example `2x2`, `3x3`, `1x2`, or `2x1`) to arrange pages in a grid, filled left-to-right and top-to-bottom. Each output page is sized to `cols * max_width` by `rows * max_height` for the pages in that sheet, with smaller pages centered at their original size.

```
$ pdfly x2pdf *.jpg --layout 2x2 -o out.pdf
```
