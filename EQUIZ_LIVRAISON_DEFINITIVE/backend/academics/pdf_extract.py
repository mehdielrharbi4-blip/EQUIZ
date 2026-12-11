"""PDF validation and conservative two-parser extraction, isolated from Django."""
import io
import json
import sys

MAX_BYTES = 20 * 1024 * 1024
MAX_PAGES = 250
MAX_CHARS = 1_000_000

class PDFError(ValueError):
    pass


def inspect_pdf(data):
    from pypdf import PdfReader
    if not data.startswith(b'%PDF-') or not 0 < len(data) <= MAX_BYTES:
        raise PDFError('INVALID_PDF')
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise PDFError('PDF_PROTECTED')
        n = len(reader.pages)
    except PDFError:
        raise
    except Exception:
        raise PDFError('PDF_UNREADABLE') from None
    if not 0 < n <= MAX_PAGES:
        raise PDFError('PDF_PAGE_LIMIT')
    return reader, n


def clean(value):
    return (value or '').replace('\x00', '').encode('utf-8', 'replace').decode('utf-8').strip()


def usable(text):
    # Explicit replacement characters indicate a broken mapping, not a valid source.
    return bool(text.strip()) and '\ufffd' not in text


def no_annotations(page):
    """Resolve an indirect /Annots before deciding whether a page is blank.

    Unknown/malformed objects are not accepted as evidence of a blank page.
    PDFium's independent annotation count is checked by the caller.
    """
    from pypdf.generic import ArrayObject, NullObject
    annotations = page.get('/Annots')
    if annotations is None:
        return True
    resolved = annotations.get_object()
    return isinstance(resolved, NullObject) or (
        isinstance(resolved, ArrayObject) and len(resolved) == 0
    )


# Operators that cannot themselves paint a mark or emit text. Unknown operators,
# text-showing operators, XObjects, shading and all painting operators fail closed.
NON_PAINTING = frozenset(b"q Q cm w J j M d ri i gs m l c v y h re W W* n BT ET Tc Tw Tz TL Tf Tr Ts Td TD Tm T* CS cs SC SCN sc scn G g RG rg K k".split())


def blank_evidence(page, secondary_page, pdfium):
    objects = list(secondary_page.get_objects(max_depth=1))
    contents = page.get_contents()
    # ContentStream is a dictionary and may be false even with nonempty data.
    operations = contents.operations if contents is not None else []
    operators = [operator for _, operator in operations]
    annot_count = pdfium.raw.FPDFPage_GetAnnotCount(secondary_page.raw)
    annotations_empty = no_annotations(page)
    safe = (not objects and annot_count == 0 and annotations_empty
            and all(op in NON_PAINTING for op in operators))
    # Report only operator names/counts, not operands or course text.
    details = {'objects': len(objects), 'operations': len(operators),
               'operators': sorted({op.decode('ascii', 'replace') for op in operators}),
               'annot_count': annot_count, 'annotations_empty': annotations_empty}
    return safe, details


def extract_document(data, *, diagnostic=False):
    import pypdfium2 as pdfium
    reader, n = inspect_pdf(data)
    pages, blank, missing, fallback = [], [], [], []
    total = 0
    secondary = None
    try:
        for index, page in enumerate(reader.pages):
            try:
                text = clean(page.extract_text())
            except Exception as exc:
                if diagnostic:
                    print(f'PAGE {index+1} PYPDF_ERROR {type(exc).__name__}', file=sys.stderr, flush=True)
                text = ''
            if not usable(text):
                text = ''
                try:
                    if secondary is None:
                        secondary = pdfium.PdfDocument(data)
                        if len(secondary) != n:
                            raise PDFError('PDF_PAGE_MISMATCH')
                    p = secondary[index]
                    try:
                        tp = p.get_textpage()
                        try:
                            recovered = clean(tp.get_text_bounded(errors='replace'))
                        finally:
                            tp.close()
                        if usable(recovered):
                            text = recovered
                            fallback.append(index + 1)
                        else:
                            safe, details = blank_evidence(page, p, pdfium)
                            if diagnostic:
                                print(f'PAGE {index+1} BLANK_EVIDENCE {details} SAFE={safe}', file=sys.stderr, flush=True)
                            if safe:
                                blank.append(index + 1)
                            else:
                                missing.append(index + 1)
                    finally:
                        p.close()
                except PDFError:
                    raise
                except Exception as exc:
                    if diagnostic:
                        print(f'PAGE {index+1} FALLBACK_ERROR {type(exc).__name__}: {str(exc)[:200]}', file=sys.stderr, flush=True)
                    if index+1 not in missing and index+1 not in blank:
                        missing.append(index + 1)
            total += len(text)
            if total > MAX_CHARS:
                raise PDFError('PDF_TEXT_LIMIT')
            pages.append(text)
            if __name__ == '__main__':
                print(f'EQUIZ_PAGE {index + 1}/{n}', file=sys.stderr, flush=True)
        state = 'PRET' if any(pages) and not missing else 'PARTIEL' if any(pages) else 'SCAN'
        return {'pages': pages, 'state': state, 'blank': blank, 'missing': missing, 'fallback': fallback}
    finally:
        if secondary is not None:
            secondary.close()


def parse(data):
    return extract_document(data)['pages']


if __name__ == '__main__':
    try:
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
        if '--inspect' in sys.argv:
            _, count = inspect_pdf(data)
            result = {'count': count}
        else:
            result = extract_document(data)
        print(json.dumps(result, ensure_ascii=True))
    except PDFError as exc:
        print(json.dumps({'error': str(exc)}))
    except Exception:
        print(json.dumps({'error': 'PDF_UNREADABLE'}))
