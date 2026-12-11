"""One-time recovery of the latest active partial PDF for each exact filename."""
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from uuid import UUID
from academics.course_knowledge import JOIN, acquire_worker, release_worker
from academics.extraction_service import recover_existing, SCOPE

class Command(BaseCommand):
    help = 'Diagnostiquer / réextraire les PDF partiels (sans appel Groq, sans toucher aux PRET/SCAN).'

    def add_arguments(self, parser):
        group=parser.add_mutually_exclusive_group(required=True)
        group.add_argument('--nom', action='append')
        group.add_argument('--document', type=UUID)
        parser.add_argument('--apply', action='store_true')

    def handle(self, nom, document, apply, **options):
        if connection.vendor != 'postgresql':
            raise CommandError('PostgreSQL requis.')
        acquired=False
        try:
            if apply:
                acquired=acquire_worker()
                if not acquired:
                    raise CommandError('Arrêter le worker avant la reprise.')
            for name in ([document] if document else dict.fromkeys(nom)):
                selector = 'd.id=%s' if document else 'd.nom=%s'
                with transaction.atomic(), connection.cursor() as cur:
                    cur.execute(f"""SELECT d.id,d.extraction,d.pages='[]'::jsonb,
                        EXISTS(SELECT 1 FROM equiz_rag.course_knowledge k WHERE k.document_id=d.id)
                        FROM {JOIN} WHERE {SCOPE} AND {selector}
                        ORDER BY d.date_creation DESC,d.id DESC LIMIT 1""",[name])
                    row=cur.fetchone()
                if row is None:
                    self.stdout.write(f'{name} | ABSENT'); continue
                doc_id,state,pending,has_knowledge=row
                if state!='PARTIEL' or has_knowledge:
                    self.stdout.write(f'{name} | {doc_id} | PROTECTED_{state}'); continue
                if pending:
                    self.stdout.write(f'{name} | {doc_id} | ALREADY_QUEUED'); continue
                self.stdout.write(f'{name} | {doc_id} | CAN_RECOVER')
                if apply:
                    result=recover_existing(doc_id)
                    self.stdout.write(f'{name} | RESULT: {result}')
        finally:
            try:
                if acquired:
                    release_worker()
            finally:
                connection.close()
