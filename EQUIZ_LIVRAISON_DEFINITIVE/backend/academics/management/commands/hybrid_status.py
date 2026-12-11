"""Operator-only diagnostics, not a student or teacher endpoint."""
from django.core.management.base import BaseCommand,CommandError
from django.db import connection
from academics.hybrid_scheduler import LIMIT
from academics.hybrid_core import POLICY
from academics.course_knowledge import ACTIVE,JOIN,VERSION

class Command(BaseCommand):
    help='Read counts of the private hybrid reserve without exposing question content.'
    def handle(self,*args,**kwargs):
        if connection.vendor!='postgresql':raise CommandError('POSTGRES_REQUIRED')
        with connection.cursor() as cur:
            cur.execute("SELECT current_user,has_table_privilege(current_user,'equiz_rag.hybrid_question','SELECT'),has_table_privilege(current_user,'equiz_rag.hybrid_question','INSERT')")
            role,read,write=cur.fetchone()
            if not read or not write:raise CommandError('HYBRID_RUNTIME_PERMISSIONS_MISSING')
            cur.execute(f'''SELECT count(*) FROM {JOIN} JOIN equiz_rag.course_knowledge k ON k.document_id=d.id AND k.fingerprint=d.empreinte WHERE {ACTIVE} AND k.state='READY' AND k.analyzer_version=%s''',[VERSION])
            ready=cur.fetchone()[0]
            cur.execute(f'''SELECT m.titre,c.titre,d.nom,h.orientation,h.language,count(*) FROM {JOIN}
                JOIN equiz_rag.hybrid_question h ON h.document_id=d.id AND h.fingerprint=d.empreinte AND h.module_id=m.id
                WHERE {ACTIVE} AND h.policy=%s GROUP BY m.titre,c.titre,d.nom,d.id,h.orientation,h.language ORDER BY m.titre,c.titre,d.nom,h.language,h.orientation''',[POLICY])
            rows=cur.fetchall()
        self.stdout.write(f'HYBRID STATUS | role={role} READY_DOCUMENTS={ready} scopes={len(rows)}')
        for m,c,d,o,l,n in rows:self.stdout.write(f'{m} | {c} | {d} | {o} | {l} | {n}/{LIMIT}')
        self.stdout.write(f'HYBRID TOTAL={sum(row[-1] for row in rows)}')
