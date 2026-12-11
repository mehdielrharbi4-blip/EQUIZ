import io
import unittest
from unittest.mock import patch
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject, NumberObject, ArrayObject, NullObject, FloatObject
from .pdf_extract import extract_document, inspect_pdf, PDFError
from .extraction_service import call_parser
from .course_analyzer import paragraph_spans, spans, resume_plan, analyze_pages
import hashlib


def pdf(kinds):
    writer = PdfWriter()
    for kind in kinds:
        p=writer.add_blank_page(width=200,height=200)
        if kind=='text':
            font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
            p[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):font})})
            content=b'BT /F1 12 Tf 20 100 Td (E-QUIZ lesson) Tj ET'
        elif kind=='graphic':
            content=b'0 0 0 rg 10 10 160 160 re f'
        elif kind=='image':
            image=DecodedStreamObject();image.set_data(b'\x00\xff\xff\x00')
            image.update({NameObject('/Type'):NameObject('/XObject'),NameObject('/Subtype'):NameObject('/Image'),NameObject('/Width'):NumberObject(2),NameObject('/Height'):NumberObject(2),NameObject('/ColorSpace'):NameObject('/DeviceGray'),NameObject('/BitsPerComponent'):NumberObject(8)})
            p[NameObject('/Resources')]=DictionaryObject({NameObject('/XObject'):DictionaryObject({NameObject('/I1'):writer._add_object(image)})})
            content=b'q 160 0 0 160 10 10 cm /I1 Do Q' 
        else:
            continue
        stream=DecodedStreamObject();stream.set_data(content);p[NameObject('/Contents')]=writer._add_object(stream)
    out=io.BytesIO();writer.write(out);return out.getvalue()

class PDFTests(unittest.TestCase):
    def test_115_pages_blank_not_partial(self):
        r=extract_document(pdf(['text']*69+['blank']+['text']*45))
        self.assertEqual(r['state'],'PRET');self.assertEqual(len(r['pages']),115)
        self.assertEqual(r['blank'],[70]);self.assertEqual(r['pages'][69],'')
    def test_115_pages_with_eight_indirect_empty_annotation_arrays(self):
        from pypdf import PdfReader
        positions = [4, 6, 12, 20, 50, 78, 90, 102]
        writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf([
            'blank' if i in positions else 'text' for i in range(1, 116)
        ]))))
        for number in positions:
            writer.pages[number-1][NameObject('/Annots')] = writer._add_object(ArrayObject())
        out=io.BytesIO();writer.write(out)
        r=extract_document(out.getvalue())
        self.assertEqual(r['state'], 'PRET')
        self.assertEqual(r['blank'], positions)
        self.assertEqual(r['missing'], [])
        self.assertEqual(len(r['pages']),115)
        self.assertEqual(sum(bool(t) for t in r['pages']),107)
    def test_real_annotation_is_not_blank(self):
        from pypdf import PdfReader
        writer=PdfWriter(clone_from=PdfReader(io.BytesIO(pdf(['text','blank']))))
        annotation=DictionaryObject({
            NameObject('/Type'):NameObject('/Annot'),
            NameObject('/Subtype'):NameObject('/Text'),
            NameObject('/Rect'):ArrayObject([FloatObject(v) for v in (20,20,40,40)]),
        })
        writer.pages[1][NameObject('/Annots')]=writer._add_object(ArrayObject([writer._add_object(annotation)]))
        out=io.BytesIO();writer.write(out)
        r=extract_document(out.getvalue())
        self.assertEqual(r['state'],'PARTIEL');self.assertEqual(r['missing'],[2])
    def test_null_annotation_object(self):
        from pypdf import PdfReader
        writer=PdfWriter(clone_from=PdfReader(io.BytesIO(pdf(['text','blank']))))
        writer.pages[1][NameObject('/Annots')]=writer._add_object(NullObject())
        out=io.BytesIO();writer.write(out)
        r=extract_document(out.getvalue())
        self.assertEqual(r['state'],'PRET');self.assertEqual(r['blank'],[2])
    def test_empty_dictionary_stream_with_nonpainting_operators(self):
        from pypdf import PdfReader
        positions=[4,6,12,20,50,78,90,102]
        writer=PdfWriter(clone_from=PdfReader(io.BytesIO(pdf([
            'blank' if i in positions else 'text' for i in range(1,116)
        ]))))
        for number in positions:
            stream=DecodedStreamObject();stream.set_data(b'q 1 0 0 1 0 0 cm Q')
            writer.pages[number-1][NameObject('/Contents')]=writer._add_object(stream)
        out=io.BytesIO();writer.write(out)
        reader=PdfReader(io.BytesIO(out.getvalue()))
        contents=reader.pages[3].get_contents()
        self.assertIsNotNone(contents)
        self.assertEqual([op for _,op in contents.operations],[b'q',b'cm',b'Q'])
        result=extract_document(out.getvalue())
        self.assertEqual(result['state'],'PRET');self.assertEqual(result['blank'],positions)
        self.assertEqual(result['missing'],[]);self.assertEqual(len(result['pages']),115)
        self.assertEqual(sum(bool(text) for text in result['pages']),107)
    def test_unpainted_path_is_blank(self):
        from pypdf import PdfReader
        writer=PdfWriter(clone_from=PdfReader(io.BytesIO(pdf(['text','blank']))))
        stream=DecodedStreamObject();stream.set_data(b'q 10 10 20 20 re W n Q')
        writer.pages[1][NameObject('/Contents')]=writer._add_object(stream)
        out=io.BytesIO();writer.write(out)
        result=extract_document(out.getvalue())
        self.assertEqual(result['state'],'PRET');self.assertEqual(result['blank'],[2])
    def test_unresolved_xobject_is_not_blank(self):
        from pypdf import PdfReader
        writer=PdfWriter(clone_from=PdfReader(io.BytesIO(pdf(['text','blank']))))
        stream=DecodedStreamObject();stream.set_data(b'q /Missing Do Q')
        writer.pages[1][NameObject('/Contents')]=writer._add_object(stream)
        out=io.BytesIO();writer.write(out)
        result=extract_document(out.getvalue())
        self.assertEqual(result['state'],'PARTIEL');self.assertEqual(result['missing'],[2])
    def test_70_pages_blank_not_partial(self):
        r=extract_document(pdf(['blank']+['text']*69))
        self.assertEqual(r['state'],'PRET');self.assertEqual(len(r['pages']),70)
    def test_graphic_is_not_blank(self):
        r=extract_document(pdf(['text','graphic']))
        self.assertEqual(r['state'],'PARTIEL');self.assertEqual(r['missing'],[2])
    def test_scan(self):
        r=extract_document(pdf(['graphic','graphic']))
        self.assertEqual(r['state'],'SCAN');self.assertEqual(r['missing'],[1,2])
    def test_image_only_pdf_is_scan(self):
        r=extract_document(pdf(['image']));self.assertEqual(r['state'],'SCAN');self.assertEqual(r['missing'],[1])
    def test_mixed_image_is_partial(self):
        r=extract_document(pdf(['text','image']));self.assertEqual(r['state'],'PARTIEL');self.assertEqual(r['missing'],[2])
    def test_185_page_extraction(self):
        r=call_parser(pdf(['text']*185));self.assertEqual(r['state'],'PRET');self.assertEqual(len(r['pages']),185)
    def test_character_limit(self):
        with patch('academics.pdf_extract.MAX_CHARS',5):
            with self.assertRaisesRegex(PDFError,'PDF_TEXT_LIMIT'):extract_document(pdf(['text']))
    def test_empty_pdf_is_not_ready(self):
        r=extract_document(pdf(['blank']));self.assertEqual(r['state'],'SCAN')
    def test_fallback_text(self):
        from pypdf import PageObject
        with patch.object(PageObject,'extract_text',return_value=''):
            r=extract_document(pdf(['text']))
        self.assertEqual(r['state'],'PRET');self.assertEqual(r['fallback'],[1]);self.assertIn('E-QUIZ',r['pages'][0])
    def test_parser_exception_fallback(self):
        from pypdf import PageObject
        with patch.object(PageObject,'extract_text',side_effect=ValueError('broken')):
            r=extract_document(pdf(['text']))
        self.assertEqual(r['state'],'PRET')
    def test_invalid_signature(self):
        with self.assertRaisesRegex(PDFError,'INVALID_PDF'):inspect_pdf(b'bad')
    def test_page_limit(self):
        with self.assertRaisesRegex(PDFError,'PDF_PAGE_LIMIT'):inspect_pdf(pdf(['blank']*251))
    def test_encrypted(self):
        writer=PdfWriter();writer.add_blank_page(200,200);writer.encrypt('secret');out=io.BytesIO();writer.write(out)
        with self.assertRaisesRegex(PDFError,'PDF_PROTECTED'):inspect_pdf(out.getvalue())
    def test_real_subprocess(self):
        data=pdf(['text','blank']);self.assertEqual(call_parser(data,inspect=True)['count'],2)
        self.assertEqual(call_parser(data)['state'],'PRET')
    def test_paragraph_boundaries_and_coverage(self):
        text='a'*1800+'\n\n'+'b'*2300+'\n\n'+'c'*1000
        plan=list(paragraph_spans([text]));self.assertTrue(plan[0][2].endswith('\n\n'))
        self.assertEqual(plan[-1][1]+len(plan[-1][2]),len(text))
        self.assertTrue(all(a[1]+len(a[2])>=b[1] for a,b in zip(plan,plan[1:])))
        self.assertTrue(all(t==text[s:s+len(t)] for _,s,t in plan))
    def test_legacy_checkpoint_retained(self):
        text='a'*1800+'\n\n'+'b'*2300+'\n\n'+'c'*1000
        old=list(spans([text]));p,a,t=old[0]
        b={'page':p,'start':a,'end':a+len(t),'digest':hashlib.sha256(t.encode()).hexdigest()}
        self.assertEqual(resume_plan([text],[b]),old)
