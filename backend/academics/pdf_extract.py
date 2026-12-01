"""A bounded subprocess isolates the parser from the web request process."""
import io
import json
import sys

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGES = 250
MAX_CHARS = 1_000_000


def parse(data):
    from pypdf import PdfReader
    if not data.startswith(b"%PDF-") or not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Invalid PDF")
    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted or not 0 < len(reader.pages) <= MAX_PAGES:
        raise ValueError("Encrypted or oversized PDF")
    pages = []
    total = 0
    for page in reader.pages:
        text = (page.extract_text() or "").replace("\x00", "").encode("utf-8", "replace").decode("utf-8").strip()
        total += len(text)
        if total > MAX_CHARS:
            raise ValueError("Text limit exceeded")
        pages.append(text)
    return pages


if __name__ == "__main__":
    try:
        print(json.dumps(parse(sys.stdin.buffer.read(MAX_BYTES + 1)), ensure_ascii=True))
    except Exception:
        sys.exit(2)
