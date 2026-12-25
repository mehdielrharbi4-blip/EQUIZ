"""Persist immutable attempt snapshots and score submissions."""
import hashlib
import secrets
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from .models import QuizAttempt, Document
from .module_views import visible_modules
from .quiz_rules import validate_choice_set, score_question

LEASE_SECONDS = 90

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def normalize_question(raw, docs, difficulty, orientations, fmt, *, option_count=4):
    if type(option_count) is not int or option_count not in (3,4):
        raise ValueError("Invalid option count")
    """Validate structure and cited source text, not semantic correctness (phase E)."""
    if not isinstance(raw, dict):
        raise ValueError('Invalid question')
    def text(v, limit):
        if not isinstance(v,str) or not v.strip() or len(v)>limit:
            raise ValueError('Invalid text')
        return v.strip()
    stem = text(raw.get('stem'), 6000 if option_count == 3 else 4000)
    if raw.get('difficulty') != difficulty or (orientations and raw.get('orientation') not in orientations):
        raise ValueError('Invalid pedagogical classification')
    choices = raw.get('choices')
    explanations = raw.get('explanations')
    if not isinstance(choices,list) or len(choices)!=option_count or not isinstance(explanations,list) or len(explanations)!=option_count:
        raise ValueError('Incorrect choice or explanation count')
    choices = [text(c,2000) for c in choices]
    if len({c.casefold() for c in choices})!=option_count:
        raise ValueError('Duplicate choices')
    correct = raw.get('correct')
    validate_choice_set(correct,fmt,key=True,option_count=option_count)
    if option_count == 3 and any(e != "-" for j,e in enumerate(explanations) if "ABC"[j] not in correct):
        raise ValueError("Only the correct answer may have an explanation")
    source = raw.get('source')
    if not isinstance(source,dict): raise ValueError('Missing source')
    doc = docs.get(str(source.get('document')))
    page = source.get('page')
    if doc is None or type(page) is not int or not 1<=page<=len(doc.pages):
        raise ValueError('Invalid source page')
    text(source.get('excerpt'),4500 if option_count == 3 else 2000)
    excerpt = source['excerpt']  # preserve exact PDF substring
    if excerpt not in doc.pages[page-1]: raise ValueError('Source excerpt not found')
    stored_source={'document':str(doc.pk),'name':doc.nom,'chapter':str(doc.chapitre_id),'chapter_title':doc.chapitre.titre,'page':page,'excerpt':excerpt}
    if 'reserve_id' in source:
        import re
        if not isinstance(source['reserve_id'],str) or not re.fullmatch('[a-f0-9]{64}',source['reserve_id']):
            raise ValueError('Invalid reserve ID')
        stored_source.update(reserve_id=source['reserve_id'],item_id=text(source.get('item_id'),250))
    row = {'stem':stem,'choices':choices,'correct':sorted(correct),'explanations':[text(e,4000) for e in explanations],
            'difficulty':difficulty,'source':stored_source}
    if raw.get('orientation'):
        from .catalog import QUESTION_TYPES
        if raw['orientation'] not in QUESTION_TYPES: raise ValueError('Invalid orientation')
        row['orientation'] = raw['orientation']
    return row


def public_attempt(a):
    return {'id':str(a.pk),'state':a.state,'response_format':a.configuration['response_format'],
            'questions':[{k:q[k] for k in ('stem','choices','difficulty')} for q in a.questions]}


def issue_practice_attempt(student, session_id, module, config, questions):
    """Freeze generated questions into an attempt. Answers stay on the server until submission."""
    if not session_id or not visible_modules(student).filter(pk=module.pk).exists():
        raise ValidationError("Session ou affectation invalide.")
    snapshot = {**config, "module": str(module.pk), "module_title": module.titre,
                "module_icon": module.icone, "response_format": "single", "count": len(questions)}
    lease = secrets.token_urlsafe(32)
    attempt = QuizAttempt.objects.create(
        student=student, module=module, session_id=session_id, lease_hash=digest(lease),
        configuration=snapshot, questions=questions,
        expires_at=timezone.now() + timedelta(seconds=LEASE_SECONDS),
    )
    return {**public_attempt(attempt), "lease": lease, "heartbeat_seconds": 20}


def summary(a):
    return {'id':str(a.pk),'module':a.configuration['module_title'],'icon':a.configuration['module_icon'],'state':a.state,'count':a.configuration['count'],'correct_count':a.correct_count,'created_at':a.created_at.isoformat(),'ended_at':a.ended_at.isoformat() if a.ended_at else None}


def correction(a):
    if a.state != 'SUBMITTED':
        raise ValueError('No correction')
    questions = [{**{k:v for k,v in q.items() if k not in ('orientation','orientation_labels')},
                  'submitted': answer,
                  'success': bool(score_question(q['correct'], answer, a.configuration['response_format'], option_count=len(q['choices'])))}
                 for q, answer in zip(a.questions, a.answers)]
    return {**summary(a), 'score': round(20 * a.correct_count / len(questions), 2), 'questions': questions}


def cancel(a, now):
    a.state='CANCELLED';a.ended_at=now;a.save(update_fields=['state','ended_at'])


@transaction.atomic
def perform(student, session_id, attempt_id, lease, action, answers=None):
    a=QuizAttempt.objects.filter(pk=attempt_id,student=student).first()
    if a is None or a.session_id!=session_id or not isinstance(lease,str) or len(lease)!=43 or not secrets.compare_digest(a.lease_hash,digest(lease)):
        return 404,{'code':'NOT_FOUND'}
    if a.state!='ACTIVE': return 409,{'code':'ATTEMPT_CLOSED','state':a.state}
    # SELECT FOR UPDATE is limited by the ACTIVE-only runtime update policy.
    a=QuizAttempt.objects.select_for_update().filter(pk=attempt_id,student=student,state='ACTIVE').first()
    if a is None:
        return 409,{'code':'ATTEMPT_CLOSED'}
    now=timezone.now()
    # An archived module or a changed promotion never permits new submissions.
    documents = a.configuration.get('documents', [])
    legacy_source_removed = bool(documents) and Document.objects.filter(
        pk__in=documents, date_archivage__isnull=True, chapitre__date_archivage__isnull=True,
        chapitre__module_id=a.module_id,
    ).count() != len(documents)
    if now >= a.expires_at or not visible_modules(student).filter(pk=a.module_id).exists() or legacy_source_removed:
        cancel(a,now);return 409,{'code':'ATTEMPT_CANCELLED'}
    if action=='cancel':
        cancel(a,now);return 200,{'state':a.state}
    if action=='heartbeat':
        a.expires_at=now+timedelta(seconds=LEASE_SECONDS);a.save(update_fields=['expires_at']);return 200,{'state':a.state}
    if action!='submit' or not isinstance(answers,list) or len(answers)!=len(a.questions):
        return 400,{'code':'INVALID_ANSWERS'}
    try:
        count=sum(score_question(q['correct'],v,a.configuration['response_format'],option_count=len(q['choices'])) for q,v in zip(a.questions,answers))
    except ValueError: return 400,{'code':'INVALID_ANSWERS'}
    a.answers=answers;a.correct_count=count;a.state='SUBMITTED';a.ended_at=now
    a.save(update_fields=['answers','correct_count','state','ended_at'])
    return 200,correction(a)
