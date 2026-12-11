"""Read-only notification feed derived from existing durable events.
No email/push service or new database table; all scopes checked server-side.
"""
from django.db import connection
from rest_framework.response import Response
from accounts.permissions import RolePermission
from .module_views import ModuleBase, visible_modules
from .models import Document, FastAssignment, SiteReport
from .course_knowledge import VERSION, TEXT_AVAILABLE
from .report_views import teacher_reports


class NotificationsView(ModuleBase):
    permission_classes=[RolePermission]
    required_roles=['ADMIN','TEACHER','STUDENT']
    http_method_names=['get','head','options']

    def get(self,request):
        u=request.user
        events=[]
        def add(key, title, message, section, stamp):
            events.append((stamp,dict(id=key,title=title,message=message,section=section)))
        if u.role=='ADMIN':
            for r in SiteReport.objects.filter(status__in=('NEW','IN_PROGRESS')).order_by('-created_at')[:100]:
                add(f'report:{r.pk}:{r.status}', 'Signalement à traiter',r.get_reason_display(), 'reports',r.created_at)
        else:
            modules=visible_modules(u)
            docs=list(Document.objects.filter(chapitre__module__in=modules,
                date_archivage__isnull=True,chapitre__date_archivage__isnull=True)
                .select_related('chapitre__module').defer('pages').order_by('-date_creation','-pk')[:100])
            for d in docs:
                add(f'doc:{d.pk}','Document pédagogique déposé',f'{d.chapitre.module.titre} · {d.nom}','modules',d.date_creation)
            for a in FastAssignment.objects.filter(module__in=modules,published=True).select_related('module').order_by('-created_at','-pk')[:100]:
                # Publication is the condition for displaying the event. No invented publication timestamp.
                add(f'assignment:{a.pk}','Devoir publié',f'{a.module.titre} · {a.title}','assignments',a.created_at)
            if u.role=='TEACHER':
                for d in docs:
                    if d.extraction in ('PRET','SCAN'):
                        msg='Extraction terminée' if d.extraction=='PRET' else 'PDF sans texte exploitable'
                        add(f'extract:{d.pk}:{d.extraction}',msg,d.nom,'modules',d.date_creation)
                if docs and connection.vendor=='postgresql':
                    ids=[str(d.pk) for d in docs]; names={str(d.pk):d.nom for d in docs}
                    with connection.cursor() as c:
                        c.execute(f"""SELECT d.id,d.extraction,k.state,k.updated_at FROM public.document_pedagogique d
                            LEFT JOIN equiz_rag.course_knowledge k ON k.document_id=d.id AND k.fingerprint=d.empreinte AND k.analyzer_version=%s
                            WHERE d.id=ANY(%s::uuid[]) AND d.date_archivage IS NULL AND {TEXT_AVAILABLE}""",[VERSION,ids])
                        status=c.fetchall()
                    times={str(d.pk):d.date_creation for d in docs}
                    for did,extraction,state,updated in status:
                        did=str(did)
                        if extraction=='PARTIEL':add(f'extract:{did}:PARTIEL','Extraction partielle · à corriger',names[did],'modules',times[did])
                        if state=='READY':add(f'analysis:{did}:{updated.isoformat()}','Analyse IA terminée' if extraction=='PRET' else 'Analyse des pages lisibles terminée',names[did],'modules',updated)
                        elif state=='FAILED':add(f'analysis-failed:{did}:{updated.isoformat()}','Analyse à reprendre',names[did],'modules',updated)
                for r in teacher_reports(u).filter(status__in=('NEW','IN_PROGRESS')).select_related('attempt__module').order_by('-created_at','-pk')[:100]:
                    add(f'course-report:{r.pk}:{r.status}','Signalement pédagogique',r.attempt.module.titre,'reports',r.created_at)
            for r in SiteReport.objects.filter(reporter=u).order_by('-created_at','-pk')[:100]:
                add(f'own-report:{r.pk}:{r.status}', 'Signalement enregistré' if r.status=='NEW' else 'Suivi du signalement',r.get_status_display(),'reports',r.resolved_at or r.created_at)
        events.sort(key=lambda item:(item[0],item[1]['id']),reverse=True)
        return Response({'results':[v for _,v in events[:100]]})
