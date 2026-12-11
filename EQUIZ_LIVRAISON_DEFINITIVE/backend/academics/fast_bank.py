"""Append-only question bank, single worker, native automatic model routing."""
import secrets
import time
import logging
from collections import Counter, defaultdict
from datetime import timedelta
from django.db import transaction, connection
from django.db.models import Q
from django.utils import timezone
from .models import Document, FastQuestion, FastScope, FastProviderCooldown
from .reserve_simple import POLICY, GROUPS, BASELINE, groups, module_groups, allocations, select_grouped, unseen, signatures, canonical, URGENT_KEY, URGENT_TTL, RETRY_KEY, active_urgent, group_retries, choose_pending
from .v42_contract import snapshot
from .rag_provider import GenerationError
logger=logging.getLogger(__name__)


def records_for(kb, key):
    if key not in GROUPS: return []
    out=[]
    for d in kb['documents']:
        out.extend(FastQuestion.objects.filter(document_id=d['doc_id'],fingerprint=d['fingerprint'],policy=POLICY,record__group=key).values_list('record__row',flat=True))
    return out


def targets_for(scope, module=None):
    keys=module_groups(module or scope.document.chapitre.module)
    return {k:max(BASELINE,int(scope.targets.get(k,0))) for k in keys}


def distinct_counts(qs):
    grouped=defaultdict(set)
    for key,stem in qs.values_list('record__group','record__row__stem'):
        if isinstance(stem,str):grouped[key].add(canonical(stem))
    return Counter({k:len(v) for k,v in grouped.items()})


def enqueue(document_id, key=None, *, increment=10, manual=False, urgent=False):
    now=timezone.now()
    with transaction.atomic():
        FastScope.objects.get_or_create(document_id=document_id)
        scope=FastScope.objects.select_for_update().get(document_id=document_id)
        d=Document.objects.select_related("chapitre__module").get(pk=document_id)
        qs=FastQuestion.objects.filter(document=d,fingerprint=d.empreinte,policy=POLICY)
        targets=targets_for(scope,d.chapitre.module)
        counts=distinct_counts(qs)
        requests=active_urgent(scope.targets,now.timestamp())
        for k in (tuple(targets) if key is None else (key,)):
            if k not in targets: continue
            count=counts[k]
            targets[k]=max(targets[k],count+increment) if not manual else max(targets[k],count)+increment
            if urgent:
                requests[k]={'minimum':max(count+increment,requests.get(k,{}).get('minimum',0)),
                             'until':now.timestamp()+URGENT_TTL}
        scope.targets={**scope.targets,**{k:targets[k] for k in (tuple(targets) if key is None else (key,)) if k in targets}}
        if requests:scope.targets[URGENT_KEY]=requests
        else:scope.targets.pop(URGENT_KEY,None)
        fields=['targets']
        # An interactive request can wake a document, but not evade provider quota.
        if (urgent or manual or not scope.failures) and not (scope.lease_until and scope.lease_until>now):
            scope.next_run=now;fields.append('next_run')
        scope.save(update_fields=fields)


def demand(kb,key,need=10,*,urgent=False):
    # A foreground miss requests only the missing combination; background
    # replenishment still coalesces by max, without consuming the reserve.
    for d in sorted(kb['documents'],key=lambda x:x['doc_id']):
        enqueue(d['doc_id'],key,increment=max(1,need) if urgent else max(10,need),urgent=urgent)


def generate(kb, selected, config, previous, *, wait_seconds=300):
    if config.get('language','fr')!='fr':raise GenerationError('GENERATOR_INVALID_OUTPUT',422)
    from .generation_cancel import current_cancel, GenerationCancelled
    keys=groups(config,selected);count=config['count'];previous=list(previous)
    past=defaultdict(list)
    for row in previous:
        if isinstance(row,dict) and row.get('attempt'):past[row['attempt']].append({'stem':row['question']})
    used={signatures(r) for r in past.values()}
    deadline=time.monotonic()+wait_seconds;requested=False
    while True:
        cancel=current_cancel.get()
        if cancel is not None and cancel.is_set():raise GenerationCancelled()
        records={k:records_for(kb,k) for k in keys}
        rows=[]
        for _ in range(12):
            candidate=select_grouped(records,keys,previous,count,secrets.randbits(32))
            if candidate and signatures(candidate) not in used:rows=candidate;break
        if rows:
            # A usable quiz never increases the baseline unnecessarily.
            return rows
        if not requested:
            minimum=(count+len(keys)-1)//len(keys)
            deficits={k:max(0,minimum-unseen(records[k],[])) for k in keys}
            if not any(deficits.values()):
                # Enough questions numerically, but no distinct new full quiz.
                key=min(keys,key=lambda k:unseen(records[k],previous))
                deficits[key]=minimum
            for k,n in deficits.items():
                if n:demand(kb,k,n,urgent=True)
            requested=True
        if time.monotonic()>=deadline:raise GenerationError('GENERATOR_RESERVE_BUILDING',503,retry_after=15)
        if cancel is not None:
            if cancel.wait(min(2,max(0,deadline-time.monotonic()))):raise GenerationCancelled()
        else:time.sleep(min(2,max(0,deadline-time.monotonic())))


def save_questions(kb, questions, key):
    # The generator already enforces basic structure and exact source membership.
    # Never delete old rows; reject exact normalized duplicate stems in each source/group.
    from .attempt_service import normalize_question
    docs={str(d.pk):d for d in Document.objects.select_related('chapitre').filter(pk__in=[x['doc_id'] for x in kb['documents']])}
    fingerprints={d['doc_id']:d['fingerprint'] for d in kb['documents']}
    if key not in GROUPS: return 0
    difficulty,fmt,orientation=key.split(':');added=0
    for raw in questions:
        try:
            did=raw['source']['document']; fingerprint=fingerprints[did]
            row=normalize_question(raw,docs,difficulty,[orientation],fmt,option_count=4)
        except (ValueError,KeyError,TypeError):continue
        with transaction.atomic():
            active=Document.objects.select_for_update().filter(pk=did,empreinte=fingerprint,date_archivage__isnull=True,chapitre__date_archivage__isnull=True,chapitre__module__date_archivage__isnull=True).exists()
            if active:
                existing=FastQuestion.objects.filter(document_id=did,fingerprint=fingerprint,policy=POLICY,record__group=key).values_list('record__row__stem',flat=True)
                if any(isinstance(stem,str) and canonical(stem)==canonical(row['stem']) for stem in existing):continue
                FastQuestion.objects.create(id=secrets.token_hex(32),document_id=did,fingerprint=fingerprint,policy=POLICY,record={'group':key,'row':row})
                added+=1
    return added


def turn(produce=None, *, urgent_only=False):
    from .course_knowledge import read_knowledge, VERSION, JOIN, ACTIVE
    from .fast_producer import produce as default_produce
    now=timezone.now()
    if FastProviderCooldown.objects.filter(provider='freellmapi',until__gt=now).exists():return None
    with connection.cursor() as c:
        c.execute(f"SELECT d.id FROM {JOIN} JOIN equiz_rag.course_knowledge k ON k.document_id=d.id WHERE {ACTIVE} AND k.state='READY' AND k.fingerprint=d.empreinte AND k.analyzer_version=%s",[VERSION]);ids=[r[0] for r in c.fetchall()]
    if not urgent_only:
        for did in ids:FastScope.objects.get_or_create(document_id=did,defaults={'next_run':now})
    with transaction.atomic():
        eligible=FastScope.objects.select_for_update(skip_locked=True).filter(document_id__in=ids,next_run__lte=now).filter(Q(lease_until__isnull=True)|Q(lease_until__lt=now)).order_by('next_run')
        urgent_scopes=eligible.filter(targets__has_key=URGENT_KEY)
        scope=None
        for candidate in urgent_scopes:
            requests=active_urgent(candidate.targets,now.timestamp())
            blocked={k for k,v in group_retries(candidate.targets).items() if v['until']>now.timestamp()}
            if any(k not in blocked for k in requests):
                scope=candidate;break
        if scope is None and not urgent_only:scope=eligible.first()
        if scope is None:return None
        scope.lease_until=now+timedelta(minutes=5);scope.save(update_fields=['lease_until'])
    delay=300;state='WAIT';key=None;status='unknown';snapshot_ok=False
    try:
        d=Document.objects.select_related('chapitre__module').get(pk=scope.document_id)
        kb,_=snapshot([d],read_knowledge([d.pk]),d.chapitre.module_id,None,None,VERSION)
        counts=distinct_counts(FastQuestion.objects.filter(document=d,fingerprint=d.empreinte,policy=POLICY))
        targets=targets_for(scope,d.chapitre.module)
        snapshot_ok=True
        requests=active_urgent(scope.targets,now.timestamp())
        requests={k:v for k,v in requests.items() if k in targets and counts[k]<v['minimum']}
        retries=group_retries(scope.targets)
        blocked={k for k,v in retries.items() if v['until']>now.timestamp()}
        eligible_targets={k:v for k,v in targets.items() if not urgent_only or k in requests}
        key=choose_pending(eligible_targets,counts,requests,secrets.randbits(31),blocked)
        if key is None:state='READY';delay=300 if not urgent_only else 1
        else:
            difficulty,fmt,orientation=key.split(':')
            is_urgent=key in requests
            # One API batch; complete a foreground deficit before background groups.
            batch=min(10,max(5,requests[key]['minimum']-counts[key])) if is_urgent else min(10,targets[key]-counts[key])
            old_stems=list(FastQuestion.objects.filter(document=d,fingerprint=d.empreinte,policy=POLICY,record__group=key).order_by('-created_at').values_list('record__row__stem',flat=True)[:60])
            result=(produce or default_produce)(dict(kb=kb,difficulty=difficulty,format=fmt,orientation=orientation,count=batch,seed=secrets.randbits(31),module_title=d.chapitre.module.titre,excluded_stems=old_stems))
            added=save_questions(kb,result.get('questions',[]),key)
            attempts=retries.get(key,{}).get('failures',0)
            state='READY' if added else 'WAIT';delay=1 if added else min(60,5*2**min(attempts,4)) if is_urgent else min(3600,30*2**min(attempts,6))
            status=result.get('status','unknown')
            if not isinstance(status,str) or not status.replace('_','').isalnum() or len(status)>40:status='unknown'
            diag=result.get('diagnostics') or {}
            valid=diag.get('structurally_valid',0) if isinstance(diag,dict) else 0
            logger.warning('R4 refill: group=%s urgent=%s added=%d status=%s structurally_valid=%s',key,is_urgent,added,status,valid if type(valid) is int else 0)
            retry=result.get('retry_after',0)
            if type(retry) in (int,float) and 0<retry<float('inf'):
                # Honor explicit upstream backoff; only a genuine quota pauses every group.
                delay=max(delay,min(retry,86400))
            if status=='quota' and type(retry) in (int,float) and 0<retry<float('inf'):
                delay=max(delay,retry)
                try:until=timezone.now()+timedelta(seconds=delay)
                except OverflowError:
                    from datetime import datetime, timezone as utc_timezone
                    until=datetime.max.replace(tzinfo=utc_timezone.utc)
                FastProviderCooldown.objects.update_or_create(provider='freellmapi',defaults={'until':until})
    except (GenerationError,ValueError,KeyError,TypeError) as exc:
        logger.warning('R4 refill exception: %s',type(exc).__name__)
        delay=min(60,5*2**min(scope.failures,4)) if active_urgent(scope.targets,now.timestamp()) else min(3600,30*2**min(scope.failures,6))
    finally:
        with transaction.atomic():
            fresh=FastScope.objects.select_for_update().filter(pk=scope.pk).first()
            if fresh is not None:
                cooldown=FastProviderCooldown.objects.filter(provider='freellmapi',until__gt=timezone.now()).first()
                fresh.next_run=cooldown.until if cooldown else timezone.now()+timedelta(seconds=delay)
                changed=fresh.targets!=scope.targets
                t=timezone.now(); stamp=t.timestamp()
                remaining=active_urgent(fresh.targets,stamp)
                retries=group_retries(fresh.targets)
                if key is not None:
                    if state=='READY':retries.pop(key,None)
                    elif status!='quota':retries[key]={'until':stamp+delay,'failures':retries.get(key,{}).get('failures',0)+1}
                if 'd' in locals():
                    current=distinct_counts(FastQuestion.objects.filter(document_id=fresh.document_id,fingerprint=d.empreinte,policy=POLICY))
                    current_targets=targets_for(fresh,d.chapitre.module)
                    remaining={k:v for k,v in remaining.items() if k in current_targets and current[k]<v['minimum']}
                    pending=[k for k in current_targets if current[k]<current_targets[k]]
                    retries={k:v for k,v in retries.items() if k in pending}
                    if not cooldown and pending and snapshot_ok:
                        # A bad batch delays only its combination, not all the others.
                        next_at=min(max(stamp,retries.get(k,{}).get('until',stamp)) for k in pending)
                        fresh.next_run=t+timedelta(seconds=max(1,next_at-stamp))
                    if not cooldown and changed and any(retries.get(k,{}).get('until',0)<=stamp for k in remaining):fresh.next_run=t
                if remaining:fresh.targets[URGENT_KEY]=remaining
                else:fresh.targets.pop(URGENT_KEY,None)
                if retries:fresh.targets[RETRY_KEY]=retries
                else:fresh.targets.pop(RETRY_KEY,None)
                fresh.lease_until=None;fresh.failures=0 if state=='READY' else fresh.failures+1
                fresh.save(update_fields=['lease_until','next_run','failures','targets'])
    return (str(scope.pk),state,'réserve')
