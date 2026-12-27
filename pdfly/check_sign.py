"""
Verifies the signature of a signed PDF.

Examples
    pdfly check-sign input.pdf --pem certs.pem

        Verifies the input.pdf with a PEM certificate bundle.

    pdfly check-sign input.pdf --p12 certs.p12

        Verifies the input.pdf with a PKCS12 certificate archive.


"""

import sys
from pathlib import Path

import typer
from cryptography.hazmat.primitives.serialization import Encoding, pkcs12
from endesive.pdf import PDFVerifier


def main(
    filename: Path,
    pem: Path | None,
    p12: Path | None,
    p12_password: str | None,
    verbose: bool | None,
) -> None:
    x509_certificates = _load_certificates(pem, p12, p12_password)
    try:
        verifier = PDFVerifier(filename.read_bytes(), x509_certificates)
        if not verifier.is_signed:
            raise typer.BadParameter("Signature missing")
        # Unlike endesive.pdf.verify(), which only checks the last signature
        results = verifier.verify_all_signatures()
    except ValueError as error:  # malformed /ByteRange or signature bytes
        raise typer.BadParameter(f"Invalid signature: {error}") from error

    details: list[str] = []
    for result in results:
        hash_ok, signature_ok, cert_ok = (
            result.hashok,
            result.signatureok,
            result.certok,
        )
        if not signature_ok:
            details.append("Signature not ok")
        elif verbose:
            details.append("Signature ok")
        if not hash_ok:
            details.append("Content hash not ok")
        elif verbose:
            details.append("Content hash ok")
        if not cert_ok:
            details.append("Certificate not ok")
        elif verbose:
            details.append("Certificate ok")

    details_str = "" if len(details) == 0 else " (" + ", ".join(details) + ")"
    for result in results:
        if not (result.signatureok and result.hashok and result.certok):
            print(f"Check failed{details_str}.", file=sys.stderr)
            raise typer.Exit(code=1)

    print(f"Check succeeded{details_str}.")


def _load_certificates(
    pem: Path | None, p12: Path | None, p12_password: str | None
) -> list[bytes]:
    if pem is not None and p12 is None:
        return [pem.read_bytes()]
    if p12 is None or pem is not None:
        raise typer.BadParameter(
            "Exactly one of the options --pem or --p12 is required."
        )
    password = p12_password.encode() if p12_password is not None else None
    try:
        _, cert, extra_certs = pkcs12.load_key_and_certificates(
            p12.read_bytes(), password
        )
    except ValueError as error:  # wrong password or malformed file
        raise typer.BadParameter(f"Invalid PKCS12 file: {error}") from error
    # cert is None when no certificate matches a private key of the archive
    certs = extra_certs if cert is None else [cert, *extra_certs]
    return [cert.public_bytes(Encoding.DER) for cert in certs]
