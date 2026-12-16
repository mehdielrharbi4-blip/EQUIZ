"""Validate the PDF container. No text extraction or document analysis."""
from io import BytesIO
from pathlib import Path
import subprocess
import sys

from pypdf import PdfReader

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGES = 250
ERRORS = {"INVALID_PDF", "PDF_PROTECTED", "PDF_PAGE_LIMIT", "PDF_UNREADABLE"}


class PDFError(ValueError):
    pass


def page_count(data):
    if len(data) > MAX_BYTES or not data.startswith(b"%PDF-"):
        raise PDFError("INVALID_PDF")
    try:
        reader = PdfReader(BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise PDFError("PDF_PROTECTED")
        count = len(reader.pages)
    except PDFError:
        raise
    except Exception:
        raise PDFError("PDF_UNREADABLE") from None
    if not 1 <= count <= MAX_PAGES:
        raise PDFError("PDF_PAGE_LIMIT")
    return count


def validate_pdf(data):
    """Bound the upload preflight in a separate process."""
    try:
        result = subprocess.run([sys.executable, str(Path(__file__).resolve())], input=data,
                                capture_output=True, check=True, timeout=35)
        output = result.stdout.decode("ascii").strip()
        if output in ERRORS:
            raise PDFError(output)
        count = int(output)
        if not 1 <= count <= MAX_PAGES:
            raise ValueError
        return count
    except PDFError:
        raise
    except (OSError, ValueError, subprocess.SubprocessError):
        raise PDFError("PDF_UNREADABLE") from None


if __name__ == "__main__":
    try:
        print(page_count(sys.stdin.buffer.read(MAX_BYTES + 1)))
    except PDFError as error:
        print(error)
