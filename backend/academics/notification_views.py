"""Read-only notification feed derived from existing durable events.
No email/push service or new database table; all scopes checked server-side.
"""
from rest_framework.response import Response
from accounts.permissions import RolePermission
from .module_views import ModuleBase, visible_modules
from .models import Document, SiteReport
from .assignment_views import assignments_for
from .report_views import teacher_reports


class NotificationsView(ModuleBase):
    permission_classes = [RolePermission]
    required_roles = ["ADMIN", "TEACHER", "STUDENT"]
    http_method_names = ["get", "head", "options"]

    def get(self, request):
        u = request.user
        events = []

        def add(key, title, message, section, stamp, meta=None):
            item = dict(id=key, title=title, message=message, section=section)
            if meta:
                item.update(meta)
            events.append((stamp, item))

        if u.role == "ADMIN":
            for r in SiteReport.objects.filter(status__in=("NEW", "IN_PROGRESS")).exclude(reason="PEDAGOGICAL").order_by("-created_at")[:100]:
                add(f"report:{r.pk}:{r.status}", "Signalement à traiter", r.get_reason_display(), "reports", r.created_at)
        else:
            modules = visible_modules(u)
            docs_qs = (
                Document.objects.filter(
                    chapitre__module__in=modules,
                    date_archivage__isnull=True,
                    chapitre__date_archivage__isnull=True,
                )
                .select_related("chapitre__module")
                .defer("pages")
                .order_by("-date_creation", "-pk")[:100]
            )
            for d in docs_qs:
                meta = {
                    "module_id": str(d.chapitre.module_id),
                    "chapter_id": str(d.chapitre_id),
                    "document_id": str(d.pk),
                    "extraction": d.extraction,
                }
                if u.role == "STUDENT":
                    if d.extraction == Document.EXTRACTION_READY:
                        add(f"doc:{d.pk}", "Nouveau cours disponible", f"{d.chapitre.module.titre} · {d.nom}", "modules", d.date_creation, meta)
                elif u.role == "TEACHER":
                    if d.extraction == Document.EXTRACTION_READY:
                        add(f"doc:{d.pk}:ready", "Cours analysé", f"{d.chapitre.module.titre} · {d.nom}", "modules", d.date_creation, meta)
                    elif d.extraction == Document.EXTRACTION_FAILED:
                        add(f"doc:{d.pk}:failed", "Échec analyse PDF", f"{d.chapitre.module.titre} · {d.nom}", "modules", d.date_creation, meta)

            for a in assignments_for(u).filter(published=True).defer("config", "questions").order_by("-created_at", "-pk")[:100]:
                add(
                    f"assignment:{a.pk}",
                    "Devoir publié",
                    f"{a.module.titre} · {a.title}",
                    "assignments",
                    a.created_at,
                    {"module_id": str(a.module_id), "assignment_id": str(a.pk)},
                )

            if u.role == "TEACHER":
                for r in teacher_reports(u).filter(status__in=("NEW", "IN_PROGRESS")).select_related("attempt__module", "module").order_by("-created_at", "-pk")[:100]:
                    add(
                        f"course-report:{r.pk}:{r.status}",
                        "Signalement pédagogique",
                        (r.module.titre if r.module_id else r.attempt.module.titre),
                        "reports",
                        r.created_at,
                    )

            for r in SiteReport.objects.filter(reporter=u).order_by("-created_at", "-pk")[:100]:
                add(
                    f"own-report:{r.pk}:{r.status}",
                    "Signalement enregistré" if r.status == "NEW" else "Suivi du signalement",
                    r.get_status_display(),
                    "reports",
                    r.resolved_at or r.created_at,
                )

        events.sort(key=lambda item: (item[0], item[1]["id"]), reverse=True)
        return Response({"results": [v for _, v in events[:100]]})