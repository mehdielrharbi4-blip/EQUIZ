"""Teacher-only summary for the authenticated document endpoints.

No questions, answers, references, provider names or technical errors returned.
"""
from django.core.exceptions import PermissionDenied
from django.db.models import Count, F
from django.utils import timezone
from .models import Document, FastQuestion, FastScope, FastProviderCooldown
from .reserve_simple import POLICY, BASELINE, module_groups, canonical, group_retries
from .fast_bank import targets_for
QUIZ_SIZE = 10


def teacher_reserve_status(user, document_ids):
    if not user.is_authenticated or user.role != 'TEACHER' or user.statut != 'ACTIF':
        raise PermissionDenied
    ids = list(Document.objects.filter(pk__in=document_ids,
        chapitre__module__enseignant=user,
        date_archivage__isnull=True, chapitre__date_archivage__isnull=True,
        chapitre__module__date_archivage__isnull=True,
        chapitre__module__promotion__date_archivage__isnull=True).values_list('pk', flat=True))
    from collections import defaultdict, Counter
    distinct=defaultdict(lambda:defaultdict(set))
    for did,key,stem in FastQuestion.objects.filter(document_id__in=ids,fingerprint=F('document__empreinte'),policy=POLICY).values_list('document_id','record__group','record__row__stem'):
        if isinstance(stem,str):distinct[did][key].add(canonical(stem))
    counts=defaultdict(Counter,{did:Counter({k:len(v) for k,v in groups.items()}) for did,groups in distinct.items()})
    scopes = FastScope.objects.in_bulk(ids)
    now = timezone.now()
    quota = FastProviderCooldown.objects.filter(provider='freellmapi',until__gt=now).first()
    result = {}
    modules={d.pk:d.chapitre.module for d in Document.objects.filter(pk__in=ids).select_related("chapitre__module")}
    for did in ids:
        scope = scopes.get(did)
        targets=targets_for(scope,modules[did]) if scope else {k:BASELINE for k in module_groups(modules[did])}
        count=sum(counts[did][k] for k in targets)
        pending=any(counts[did][k]<targets[k] for k in targets)
        waiting=group_retries(scope.targets) if scope else {}
        ready=all(counts[did][k]>=targets[k] for k in targets)
        running = bool(scope and scope.lease_until and scope.lease_until > now)
        retry = None
        if pending and quota:
            state, retry = 'QUOTA_WAIT', quota.until
        elif pending and running:
            state = 'PREPARING'
        elif pending and scope and scope.next_run>now and all(counts[did][k]>=targets[k] or waiting.get(k,{}).get("until",0)>now.timestamp() for k in targets):
            state, retry = 'RETRY_SCHEDULED', scope.next_run
        elif ready:
            state = 'READY'
        else:
            state = 'PREPARING'
        result[str(did)] = dict(validated_count=count, state=state,
            ready=ready, replenishment_pending=pending,
            retry_at=retry.isoformat() if retry else None, target_count=sum(targets.values()),
            filled_count=sum(min(counts[did][k],targets[k]) for k in targets),
            completed_groups=sum(counts[did][k]>=targets[k] for k in targets), total_groups=len(targets),
            groups=[dict(key=k,count=counts[did][k],target=v) for k,v in targets.items()])
    return result
