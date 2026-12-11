"""Run local V3.1 Django and the bank worker in one coordinated process."""
import os,threading
from django.core.management.base import BaseCommand,CommandError
from django.core.management import call_command
from academics.hybrid_gateway import enabled,configured
from academics.hybrid_bank import run

class Command(BaseCommand):
    help='Start E-QUIZ local server with its automatic bank worker (single process).'
    def add_arguments(self,p):p.add_argument('addrport',nargs='?',default='127.0.0.1:8000')
    def handle(self,*args,**o):
        if not enabled() or not configured() or os.getenv('EQUIZ_LOGIC_API_ALLOW_COURSE')!='1':raise CommandError('HYBRID_NOT_CONFIGURED')
        stop=threading.Event();worker=threading.Thread(target=run,args=(stop,),name='equiz-bank',daemon=True)
        worker.start();self.stdout.write('HYBRID V3.1 BANK WORKER STARTED')
        try:call_command('runserver',o['addrport'],use_reloader=False)
        finally:stop.set();worker.join(timeout=8)
