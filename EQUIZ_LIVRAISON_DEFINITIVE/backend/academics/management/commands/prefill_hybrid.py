"""Explicit operator-only prefill. Run separately when no live generation is running."""
import os
import secrets
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from academics.models import Document
from academics.v42_gateway import build
from academics.hybrid_gateway import configured, load, save, producer
from academics.hybrid_core import record
from academics.v42_contract import ORIENTATION, canonical, convert_rows

class Command(BaseCommand):
    help='Enrich the V3 reserve for one existing PDF, one orientation, one language.'
    def add_arguments(self,p):
        p.add_argument('--document',required=True)
        p.add_argument('--orientation',required=True,choices=tuple(ORIENTATION))
        p.add_argument('--language',default='fr',choices=('fr','en','ar'))
        p.add_argument('--target',type=int,default=30,choices=range(10,51))
        p.add_argument('--max-batches',type=int,default=3,choices=range(1,6))
    def handle(self,*args,**o):
        if os.getenv('EQUIZ_LOGIC_API_ALLOW_COURSE')!='1' or not configured():
            raise CommandError('HYBRID_NOT_CONFIGURED')
        d=Document.objects.select_related('chapitre__module__promotion').filter(pk=o['document'],
            extraction='PRET',date_archivage__isnull=True,chapitre__date_archivage__isnull=True,
            chapitre__module__date_archivage__isnull=True,chapitre__module__promotion__date_archivage__isnull=True).first()
        if not d:raise CommandError('DOCUMENT_NOT_READY')
        m=d.chapitre.module;ori=o['orientation'];lang=o['language']
        if ori not in m.types_autorises:raise CommandError('ORIENTATION_NOT_ALLOWED')
        config=dict(documents=[str(d.pk)],orientations=[ori],language=lang)
        kb,selected=build([d],config,m)
        def valid():
            stems={}
            for r in load(kb,selected,lang):
                try:
                    if record(r['question'],kb,selected,lang)!=r:continue
                    stem=convert_rows([r['question']],kb,selected,lang)[0][0]['stem']
                    stems[canonical(stem)]=stem
                except (ValueError,KeyError,TypeError,StopIteration):continue
            return list(stems.values())
        for batch in range(o['max_batches']):
            before=valid()
            self.stdout.write(f'RESERVE {len(before)}/{o["target"]}')
            if len(before)>=o['target']:break
            quota={selected[0]:min(10,o['target']-len(before))}
            body=dict(kb=kb,selected=selected,language=lang,seed=secrets.randbelow(2**31),quota=quota,
                      history=[dict(question=s,contexte='',source_key='',orientation='') for s in before[:100]])
            connection.close()
            def accept(q):
                try:save(record(q,kb,selected,lang),kb)
                finally:connection.close()
            stop=producer(body,accept);after=valid()
            self.stdout.write(f'PREFILL {len(after)}/{o["target"]} STOP={stop}')
            if stop!='COMPLETE' or len(after)<=len(before):break
        self.stdout.write(f'PREFILL_FINISHED {len(valid())}/{o["target"]}')
