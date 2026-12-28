from contextlib import chdir
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
from cryptography.hazmat.primitives.serialization import (
    BestAvailableEncryption,
    pkcs12,
)
from endesive.pdf import PDFVerifier
from pypdf.generic import (
    ArrayObject,
    DictionaryObject,
    NameObject,
    NullObject,
    PdfObject,
)

from pdfly.sign import is_signature

from .conftest import RESOURCES_ROOT, plain, run_cli


@pytest.mark.parametrize(
    ("options", "message"),
    [
        pytest.param(["-o", "out.pdf"], "Missing option", id="no-certificate"),
        pytest.param(
            ["--p12", str(RESOURCES_ROOT / "signing-certificate.p12")],
            "One of the options --output or --in-place is required",
            id="neither-output-nor-in-place",
        ),
    ],
)
def test_sign_missing_options(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    options: list[str],
    message: str,
) -> None:
    """Sign requires a certificate and either --output or --in-place."""
    with chdir(tmp_path):
        exit_code = run_cli(
            ["sign", str(RESOURCES_ROOT / "input8.pdf"), *options]
        )

    assert exit_code == 2
    assert message in plain(capsys.readouterr().err)
    assert list(tmp_path.iterdir()) == []


def test_sign_already_signed_pdf(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Sign refuses to sign a PDF that is already signed."""
    # Act
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "sign",
                str(RESOURCES_ROOT / "sign_pkcs12.pdf"),
                "-o",
                "out.pdf",
                "--p12",
                str(RESOURCES_ROOT / "signing-certificate.p12"),
                "--p12-password",
                "fpdf2",
            ]
        )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 2
    assert "already signed" in captured.err


@pytest.mark.parametrize(
    ("options", "signed_pdf"),
    [
        pytest.param(["-o", "out.pdf"], "out.pdf", id="output"),
        pytest.param(["--in-place"], "in.pdf", id="in-place"),
    ],
)
def test_sign_pkcs12(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    options: list[str],
    signed_pdf: str,
) -> None:
    """Sign adds a valid signature to a new file or to the input file."""
    # Arrange
    input_pdf = tmp_path / "in.pdf"
    input_pdf.write_bytes((RESOURCES_ROOT / "input8.pdf").read_bytes())

    # Act
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "sign",
                "in.pdf",
                *options,
                "--p12",
                str(RESOURCES_ROOT / "signing-certificate.p12"),
                "--p12-password",
                "fpdf2",
            ]
        )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert not captured.err

    certificate = RESOURCES_ROOT / "signing-certificate.crt"
    results = PDFVerifier(
        (tmp_path / signed_pdf).read_bytes(), [certificate.read_bytes()]
    ).verify_all_signatures()
    assert len(results) == 1
    for result in results:
        assert result.signatureok
        assert result.hashok
        assert result.certok


@pytest.mark.parametrize(
    ("with_key", "with_certificate"),
    [
        pytest.param(True, False, id="no-certificate"),
        pytest.param(False, True, id="no-private-key"),
    ],
)
def test_sign_incomplete_p12(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    with_key: bool,
    with_certificate: bool,
) -> None:
    """A PKCS12 file without a key or certificate gives a clear error."""
    key, certificate, _ = pkcs12.load_key_and_certificates(
        (RESOURCES_ROOT / "signing-certificate.p12").read_bytes(), b"fpdf2"
    )
    assert isinstance(key, RSAPrivateKey)
    p12 = tmp_path / "incomplete.p12"
    p12.write_bytes(
        pkcs12.serialize_key_and_certificates(
            name=None,
            key=key if with_key else None,
            cert=certificate if with_certificate else None,
            cas=None,
            encryption_algorithm=BestAvailableEncryption(b"secret"),
        )
    )

    exit_code = run_cli(
        [
            "sign",
            str(RESOURCES_ROOT / "input8.pdf"),
            "-o",
            str(tmp_path / "out.pdf"),
            "--p12",
            str(p12),
            "--p12-password",
            "secret",
        ]
    )

    assert exit_code == 2
    assert "must contain a private key" in plain(capsys.readouterr().err)


@pytest.mark.parametrize(
    ("annotation", "expected"),
    [
        pytest.param(
            DictionaryObject(
                {
                    NameObject("/Subtype"): NameObject("/Widget"),
                    NameObject("/FT"): NameObject("/Sig"),
                }
            ),
            True,
            id="signature-field",
        ),
        pytest.param(
            DictionaryObject(
                {
                    NameObject("/Subtype"): NameObject("/Widget"),
                    NameObject("/FT"): NameObject("/Tx"),
                }
            ),
            False,
            id="text-field",
        ),
        pytest.param(
            DictionaryObject({NameObject("/Subtype"): NameObject("/Link")}),
            False,
            id="link",
        ),
        pytest.param(ArrayObject(), False, id="array"),
        pytest.param(NullObject(), False, id="reference-to-missing-object"),
    ],
)
def test_is_signature(annotation: PdfObject, expected: bool) -> None:
    """Only form fields of the signature type are recognized as signatures."""
    assert is_signature(annotation) is expected
