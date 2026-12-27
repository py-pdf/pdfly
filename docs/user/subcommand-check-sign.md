# check-sign

Validate that a PDF document has a digital signature matching a given certificate.

## Usage

```
$ pdfly check-sign --help
 Usage: pdfly check-sign [OPTIONS] {filename}

 Verifies the signature of a signed PDF.

 Examples
 pdfly check-sign input.pdf --pem certs.pem

     Verifies the input.pdf with a PEM certificate bundle.

 pdfly check-sign input.pdf --p12 certs.p12

     Verifies the input.pdf with a PKCS12 certificate archive.

╭─ Arguments ──────────────────────────────────────────────────────────────────╮
│ *    filename      <file>  [required]                                        │
╰──────────────────────────────────────────────────────────────────────────────╯
╭─ Options ────────────────────────────────────────────────────────────────────╮
│ --pem                               <file>  PEM certificate file             │
│ --p12                               <file>  PKCS12 certificate container     │
│ --p12-password  -p                  <str>   The password to use to decrypt   │
│                                             the PKCS12 file.                 │
│ --verbose           --no-verbose    <bool>  Show signature verification      │
│                                             details.                         │
│                                             [default: no-verbose]            │
│ --help                              <bool>  Show this message and exit.      │
╰──────────────────────────────────────────────────────────────────────────────╯
```

## Examples

### Verify PDF signature against a PEM certificate

Verifies the input.pdf with a PEM certificate bundle.

```
pdfly check-sign input.pdf --pem certs.pem
```

### Verify PDF signature against a PKCS12 certificate

Verifies the input.pdf with a PKCS12 certificate archive.

```
pdfly check-sign input.pdf --p12 certs.p12
```
