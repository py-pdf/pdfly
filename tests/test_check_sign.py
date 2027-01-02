from contextlib import chdir
from pathlib import Path

import pytest
from fpdf import FPDF

import pdfly.check_sign

from .conftest import RESOURCES_ROOT, plain, run_cli


def test_check_sign_manipulated_content(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Check-sign detects content that was changed after signing."""
    # Arrange
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", style="B", size=16)
    pdf.add_text_markup_annotation(
        "Underline", "Hello World!", [0, 0, 0, 0, 0, 0, 0, 0]
    )
    pdf.sign_pkcs12(str(RESOURCES_ROOT / "signing-certificate.p12"), b"fpdf2")

    input_pdf_bytes = pdf.output()

    # manipulate signed pdf - leaving length intact
    input_pdf_bytes = input_pdf_bytes.replace(b"Hello World!", b"aaaaa aaaaa!")

    input_pdf_manipulated = tmp_path / "signed_manipulated.pdf"
    input_pdf_manipulated.write_bytes(input_pdf_bytes)

    # Act
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "check-sign",
                input_pdf_manipulated.name,
                "--pem",
                str(RESOURCES_ROOT / "signing-certificate.crt"),
            ]
        )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 1
    assert "Check failed" in captured.err
    assert "Content hash not ok" in captured.err


@pytest.mark.parametrize(
    ("pdf", "pem", "expected_exit_code", "messages"),
    [
        pytest.param(
            "input8.pdf",
            "signing-certificate.crt",
            2,
            ["Signature missing"],
            id="missing-signature",
        ),
        pytest.param(
            # Its signature matches signing-certificate.crt
            "sign_pkcs12.pdf",
            "demo2_ca.root.crt.pem",
            1,
            ["Check failed", "Certificate not ok"],
            id="different-certificate",
        ),
    ],
)
def test_check_sign_rejects_pdf(
    capsys: pytest.CaptureFixture[str],
    pdf: str,
    pem: str,
    expected_exit_code: int,
    messages: list[str],
) -> None:
    """Check-sign rejects missing signatures and different certificates."""
    exit_code = run_cli(
        [
            "check-sign",
            str(RESOURCES_ROOT / pdf),
            "--pem",
            str(RESOURCES_ROOT / pem),
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == expected_exit_code
    for message in messages:
        assert message in captured.err


@pytest.mark.parametrize(
    ("options", "expected_output"),
    [
        pytest.param([], "Check succeeded.", id="default"),
        pytest.param(
            ["--verbose"],
            "Check succeeded (Signature ok, Content hash ok, Certificate ok).",
            id="verbose",
        ),
    ],
)
def test_check_sign_pem(
    capsys: pytest.CaptureFixture[str],
    options: list[str],
    expected_output: str,
) -> None:
    """
    Check-sign accepts a valid signature with a matching PEM certificate.

    With --verbose, it also prints the result of each check.
    """
    exit_code = run_cli(
        [
            "check-sign",
            str(RESOURCES_ROOT / "sign_pkcs12.pdf"),
            "--pem",
            str(RESOURCES_ROOT / "signing-certificate.crt"),
            *options,
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 0
    assert not captured.err
    assert expected_output in captured.out


def test_check_sign_pdfly_signed_pdf(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Check-sign accepts a PDF that was signed with pdfly sign."""
    # Arrange
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "sign",
                str(RESOURCES_ROOT / "input8.pdf"),
                "-o",
                str(tmp_path / "input8_signed.pdf"),
                "--p12",
                str(RESOURCES_ROOT / "signing-certificate.p12"),
                "--p12-password",
                "fpdf2",
            ]
        )
    captured = capsys.readouterr()

    # Act
    with chdir(tmp_path):
        exit_code = run_cli(
            [
                "check-sign",
                str(tmp_path / "input8_signed.pdf"),
                "--pem",
                str(RESOURCES_ROOT / "signing-certificate.crt"),
            ]
        )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert not captured.err


def test_check_sign_malformed_byte_range(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """Check-sign reports a malformed /ByteRange as an invalid signature."""
    pdf = tmp_path / "malformed.pdf"
    pdf.write_bytes(b"%PDF-1.7\n1 0 obj << /ByteRange [ 0 a 2 3 ] >> endobj\n")

    exit_code = run_cli(
        [
            "check-sign",
            str(pdf),
            "--pem",
            str(RESOURCES_ROOT / "signing-certificate.crt"),
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 2
    assert "Invalid signature: Invalid ByteRange data" in plain(captured.err)


def test_check_sign_invalid_signature(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Check-sign fails if only the signature itself is invalid."""

    # A signature that does not match its signed attributes, while the
    # content hash still matches, cannot be produced by editing the file
    # without also breaking its ASN.1 structure: stub the verifier instead.
    class Result:
        hashok = True
        signatureok = False
        certok = True

    class FakeVerifier:
        is_signed = True

        def __init__(self, *args: object) -> None:
            pass

        def verify_all_signatures(self) -> list[Result]:
            return [Result()]

    monkeypatch.setattr(pdfly.check_sign, "PDFVerifier", FakeVerifier)

    exit_code = run_cli(
        [
            "check-sign",
            str(RESOURCES_ROOT / "sign_pkcs12.pdf"),
            "--pem",
            str(RESOURCES_ROOT / "signing-certificate.crt"),
            "--verbose",
        ]
    )
    captured = capsys.readouterr()

    assert exit_code == 1
    assert (
        "Check failed (Signature not ok, Content hash ok, Certificate ok)."
        in captured.err
    )
