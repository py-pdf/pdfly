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
│    --format          <text>  Output page format, e.g. A4, A4-landscape,     │
│                              Letter, Legal, or WxH in mm (e.g. 210x297).    │
│    --format          <text>  Output page format, e.g. A4, A4-landscape,     │
│                              Letter, Legal, or WxH in mm (e.g. 210x297).    │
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

### Set output page format


