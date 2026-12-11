"""Read-only diagnosis of stored PDFs. No Groq, no inference, no data changes."""
import hashlib
import json
from subprocess import SubprocessError
from uuid import UUID
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from academics.course_knowledge import JOIN
from academics.extraction_service import SCOPE, call_parser, ExtractionError
from academics import document_storage as storage

class Command(BaseCommand):
    help = 'Diagnostiquer le PDF du module, localement, sans modifier Supabase.'
    def add_arguments(self, parser):
        group=parser.add_mutually_exclusive_group(required=True)
        group.add_argument('--module')
        group.add_argument('--document', type=UUID)
    def handle(self, module, document, **options):
        if connection.vendor != 'postgresql': raise CommandError('PostgreSQL requis.')
        with transaction.atomic(), connection.cursor() as cur:
            cur.execute('SET TRANSACTION READ ONLY')
            cur.execute('SHOW transaction_read_only')
            if cur.fetchone()[0]!='on':raise CommandError('Lecture seule requise.')
            selector='d.id=%s' if document else 'lower(m.titre)=lower(%s)'
            cur.execute(f"""SELECT d.id,m.titre,d.nom,d.extraction,d.pages,d.empreinte,d.taille,
                k.state,k.error_code FROM {JOIN} LEFT JOIN equiz_rag.course_knowledge k ON k.document_id=d.id
                WHERE {SCOPE} AND {selector} ORDER BY d.date_creation DESC LIMIT 51""",[document or module])
            rows=cur.fetchall()
        if not rows:raise CommandError('Aucun document actif correspondant.')
        if len(rows)>50:raise CommandError('Trop de documents; utiliser --document UUID.')
        for did,mod,name,state,pages,fp,size,analysis,code in rows:
            if isinstance(pages,str): pages=json.loads(pages)
            result={'document_id':str(did),'module':mod,'nom':name,'extraction_stockee':state,
                'file_extraction_pending':state=='PARTIEL' and pages==[],
                'stored_pages':len(pages),'stored_nonempty_pages':sum(bool(p.strip()) for p in pages),
                'analysis_state':analysis,'analysis_error':code}
            if state!='PRET':
                try:
                    data=storage.download(did)
                    if len(data)!=size or hashlib.sha256(data).hexdigest()!=fp:
                        result['diagnostic']='PDF_INTEGRITY_ERROR'
                    else:
                        parsed=call_parser(data)
                        result.update(diagnostic='PARSER_OK',extraction_retest=parsed['state'],page_count=len(parsed['pages']),missing_pages=parsed['missing'],blank_pages=parsed['blank'],fallback_pages=parsed['fallback'])
                except storage.StorageError:result['diagnostic']='STORAGE_UNAVAILABLE'
                except (ValueError,OSError,SubprocessError) as exc:
                    result['diagnostic']=str(exc) if isinstance(exc,ExtractionError) else 'PDF_UNREADABLE'
            self.stdout.write(json.dumps(result,ensure_ascii=False))
