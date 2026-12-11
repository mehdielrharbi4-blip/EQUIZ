"""Operator worker: processes committed deposits without blocking HTTP requests."""
from uuid import UUID
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, OperationalError, InterfaceError
from academics.course_analyzer import analyze_pages, AnalysisError
from academics.course_worker import run_worker, permanent_connection_error
from academics.rag_provider import model_name, GenerationError


class Command(BaseCommand):
    help = 'Analyse Groq et remplissage automatique des réserves FreeLLMAPI en mode watch.'

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group()
        group.add_argument('--pdf', type=Path, help='Essai sans écriture en base')
        group.add_argument('--document', type=UUID)
        group.add_argument('--watch', action='store_true')
        parser.add_argument('--retry', action='store_true', help='Réessayer un document FAILED ou ANALYZING, worker arrêté')

    def handle(self, pdf, document, watch, retry, **options):
        if retry and document is None:
            raise CommandError('--retry nécessite --document et arrêt des autres workers.')
        if not model_name():
            raise CommandError('EQUIZ_GROQ_API_KEY absente.')
        if pdf:
            from academics.extraction_service import call_parser
            from subprocess import SubprocessError
            try:
                with pdf.open('rb') as stream:
                    data = stream.read(20 * 1024 * 1024 + 1)
                if len(data) > 20 * 1024 * 1024:
                    raise ValueError('PDF > 20 Mio')
                parsed = call_parser(data)
                if parsed['state'] not in ('PRET','PARTIEL') or not any(page.strip() for page in parsed['pages']):
                    raise ValueError(f"EXTRACTION_{parsed['state']}: pages non lisibles {parsed['missing']}")
                result = analyze_pages(parsed['pages'])
            except (OSError, ValueError, SubprocessError, GenerationError) as exc:
                raise CommandError(str(exc)) from exc
            self.stdout.write(f"OK: {len(result['items'])} connaissances, {len(result['coverage'])} passages traités.")
            for item in result['items'][:10]:
                self.stdout.write(f"p. {item['page']} | {item['kind']} | {item['title']}")
            return
        from academics.course_knowledge import acquire_worker, release_worker, process_one
        from academics.extraction_service import process_pending
        def process(document_id, retry_failed):
            if watch:
                from academics.fast_bank import turn
                urgent = turn(urgent_only=True)
                if urgent is not None:return urgent
                # Drain at most one extraction before returning to the existing analyzer.
                result = process_pending(document_id)
                if result is not None and result[0] != 'WAIT':
                    # Report extraction immediately; let the next cycle analyze eligible PDFs.
                    # If a ready document exists, avoid starving analysis behind many uploads.
                    self.stdout.write(f'{result[0]} | {result[1]} | {result[2]}')
                    analyzed = process_one(document_id, retry_failed)
                    return analyzed if analyzed is not None else result
            analyzed = process_one(document_id, retry_failed)
            if analyzed is None and watch:
                from academics.fast_bank import turn
                return turn()
            return analyzed
        # Session advisory lock requires a direct or session-mode connection, not transaction pooling.
        if connection.vendor != 'postgresql':
            raise CommandError('PostgreSQL requis.')
        try:
            outcome = run_worker(
                acquire=acquire_worker, release=release_worker,
                close=connection.close, process=process,
                db_errors=(OperationalError, InterfaceError),
                report=self.stdout.write, watch=watch,
                document=document, retry=retry,
            )
            if not watch:
                if outcome is None:
                    self.stdout.write('Aucun document à analyser.')
                elif outcome[1] != 'READY':
                    raise CommandError(outcome[1])
        except KeyboardInterrupt:
            self.stdout.write('Worker arrêté. Les passages enregistrés seront repris au redémarrage.')
        except (OperationalError, InterfaceError) as exc:
            if permanent_connection_error(exc):
                raise CommandError('Authentification ou SSL invalide.') from exc
            raise
        except RuntimeError as exc:
            if str(exc) == 'COURSE_WORKER_BUSY':
                raise CommandError('Un worker est déjà actif.') from exc
            raise
