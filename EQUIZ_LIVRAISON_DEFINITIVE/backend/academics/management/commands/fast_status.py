"""Operator-only diagnostics. No corresponding student or teacher route."""
from django.core.management.base import BaseCommand
from django.db.models import Count,F
from django.utils import timezone
from academics.models import FastQuestion,FastScope,FastProviderCooldown
from academics.reserve_simple import POLICY, GROUPS

class Command(BaseCommand):
    help='État interne FAST, sans texte de cours ni secret.'
    def handle(self,**options):
        rows=FastQuestion.objects.filter(policy=POLICY,fingerprint=F('document__empreinte'),document__date_archivage__isnull=True,document__chapitre__date_archivage__isnull=True,document__chapitre__module__date_archivage__isnull=True)
        self.stdout.write(f'Questions utilisables en réserve (réponse unique) : {rows.filter(record__group__in=GROUPS).count()}')
        self.stdout.write(f'Questions historiques hors des combinaisons actives : {rows.exclude(record__group__in=GROUPS).count()}')
        self.stdout.write(f'Documents suivis : {FastScope.objects.count()}')
        cooldown=FastProviderCooldown.objects.filter(until__gt=timezone.now()).first()
        self.stdout.write('FreeLLMAPI : délai de quota actif' if cooldown else 'FreeLLMAPI : aucune attente de quota enregistrée')
