"""Small assignment workflow: draft from reserve, teacher edit/publish, one submission."""
import hashlib
import random
from copy import deepcopy
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from accounts.permissions import IsTeacherUser, IsStudentUser
from .models import FastAssignment, FastAssignmentSubmission, Document
from .module_views import ModuleBase, visible_modules, missing
from .quiz_views import QuizConfiguration, available_documents
from .v42_gateway import build
from .rag_provider import GenerationError
from .fast_bank import records_for, demand
from .reserve_simple import groups, allocations, select_grouped, signatures
from .attempt_service import normalize_question
from .quiz_rules import score_question

class DraftInput(serializers.Serializer):
    title=serializers.CharField(max_length=180)
    due_at=serializers.DateTimeField()
    config=serializers.DictField()


def info(a):
    return {'id':str(a.pk),'title':a.title,'module':a.module.titre,'chapters':list(dict.fromkeys(q.get('source',{}).get('chapter_title') for q in a.questions if q.get('source',{}).get('chapter_title'))),'closed':timezone.now()>=a.due_at,'due_at':a.due_at.isoformat(),'published':a.published,'count':len(a.questions),'format':a.config['response_format'],'difficulty':a.config['difficulty'],'orientations':a.config.get('orientations',[])}


def owned(user):return FastAssignment.objects.filter(module__in=visible_modules(user)).select_related('module')

class TeacherAssignments(ModuleBase):
    permission_classes=[IsTeacherUser]
    def get(self,request):return Response([info(a) for a in owned(request.user).order_by('-created_at')[:200]])
    def post(self,request):
        s=DraftInput(data=request.data);s.is_valid(raise_exception=True);v=s.validated_data;cfg=QuizConfiguration(data=v['config']);cfg.is_valid(raise_exception=True);c=dict(cfg.validated_data)
        if v['due_at']<=timezone.now():return Response({'code':'DEADLINE_PAST'},status=400)
        module=visible_modules(request.user).filter(pk=c['module']).first()
        if module is None:return missing()
        docs=list(available_documents(module).filter(pk__in=c['documents'],chapitre_id__in=c['chapters'],extraction__in=('PRET','PARTIEL')).select_related('chapitre'))
        if {d.pk for d in docs}!=set(c['documents']) or {d.chapitre_id for d in docs}!=set(c['chapters']):return missing()
        try:kb,allowed=build(docs,c,module)
        except GenerationError as e:return Response({'code':e.code},status=e.status)
        keys=groups(c,allowed);records={k:records_for(kb,k) for k in keys}
        past={signatures(q) for q in FastAssignment.objects.filter(module=module).values_list('questions',flat=True)}
        rows=[]
        for _ in range(12):
            candidate=select_grouped(records,keys,[],c['count'],random.getrandbits(32))
            if candidate and signatures(candidate) not in past:rows=candidate;break
        if not rows:
            for k,n in allocations(keys,c['count']).items():demand(kb,k,n,urgent=True)
            return Response({'code':'RESERVE_PREPARING'},status=409)
        c.update(module=str(c['module']),documents=[str(x) for x in c['documents']],chapters=[str(x) for x in c['chapters']])
        a=FastAssignment.objects.create(module=module,title=v['title'],due_at=v['due_at'],config=c,questions=rows)
        return Response(info(a),status=201)

class TeacherAssignmentDetail(ModuleBase):
    permission_classes=[IsTeacherUser]
    def get(self,request,assignment_id):
        a=owned(request.user).filter(pk=assignment_id).first()
        if not a:return missing()
        return Response({**info(a),'questions':a.questions,'results':list(FastAssignmentSubmission.objects.filter(assignment=a).values('student__prenom','student__nom','score','submitted_at'))})
    @transaction.atomic
    def post(self,request,assignment_id):
        a=owned(request.user).select_for_update(of=('self',)).filter(pk=assignment_id).first()
        if not a:return missing()
        if request.data.get('action')=='delete':
            if set(request.data)!={'action'}:return Response({'code':'INVALID_DELETE'},status=400)
            FastAssignmentSubmission.objects.filter(assignment=a).delete()
            a.delete()
            return Response({'ok':True})
        if a.published:return missing()
        if a.due_at<=timezone.now():return Response({'code':'DEADLINE_PAST'},status=400)
        if a.config.get('response_format') != 'single':
            return Response({'code':'LEGACY_ASSIGNMENT_READ_ONLY'},status=409)
        action=request.data.get('action')
        if action=='publish':
            if FastAssignment.objects.filter(module=a.module,published=True).exclude(pk=a.pk).exists():
                if any(signatures(q)==signatures(a.questions) for q in FastAssignment.objects.filter(module=a.module,published=True).exclude(pk=a.pk).values_list('questions',flat=True)):return Response({'code':'GENERATION_DUPLICATE'},status=409)
            if available_documents(a.module).filter(pk__in=a.config['documents']).count()!=len(a.config['documents']):return Response({'code':'SOURCES_CHANGED'},status=409)
            a.published=True;a.save(update_fields=['published']);return Response(info(a))
        if action!='edit' or not isinstance(request.data.get('questions'),list) or len(request.data['questions'])!=len(a.questions):return Response({'code':'INVALID_EDIT'},status=400)
        docs={str(d.pk):d for d in available_documents(a.module).filter(pk__in=a.config['documents']).select_related('chapitre')}
        try:
            rows=[]
            for old,new in zip(a.questions,request.data['questions']):
                if not isinstance(new,dict) or set(new)!={'stem','choices','correct','explanations'}:raise ValueError()
                rows.append(normalize_question({**old,**new},docs,a.config['difficulty'],[old['orientation']] if old.get('orientation') else None,a.config['response_format'],option_count=4))
            if len(signatures(rows))!=len(rows):raise ValueError()
        except (ValueError,TypeError,KeyError):return Response({'code':'INVALID_EDIT'},status=400)
        a.questions=rows;a.save(update_fields=['questions']);return Response(info(a))


def ordered(a,student):
    rng=random.Random(int(hashlib.sha256(f'{a.pk}:{student.pk}'.encode()).hexdigest(),16));rows=deepcopy(a.questions);rng.shuffle(rows)
    for q in rows:
        order=list(range(4));rng.shuffle(order);q['correct']=['ABCD'[j] for j,i in enumerate(order) if 'ABCD'[i] in q['correct']]
        for field in ('choices','explanations'):q[field]=[q[field][i] for i in order]
    return rows

class StudentAssignments(ModuleBase):
    permission_classes=[IsStudentUser]
    def get(self,request):
        rows=owned(request.user).filter(published=True).order_by('due_at')[:200];done=set(FastAssignmentSubmission.objects.filter(student=request.user,assignment__in=rows).values_list('assignment_id',flat=True))
        return Response([{**info(a),'submitted':a.pk in done} for a in rows])

class StudentAssignmentDetail(ModuleBase):
    permission_classes=[IsStudentUser]
    def get(self,request,assignment_id):
        a=owned(request.user).filter(pk=assignment_id,published=True).first()
        if not a:return missing()
        submitted=FastAssignmentSubmission.objects.filter(assignment=a,student=request.user).first();closed=timezone.now()>=a.due_at
        rows=ordered(a,request.user)
        out={**info(a),'submitted':bool(submitted),'closed':closed}
        if submitted and closed:out.update(score=submitted.score,questions=[{**q,'submitted':ans} for q,ans in zip(rows,submitted.answers)])
        elif not submitted and not closed:out['questions']=[{k:q[k] for k in ('stem','choices')} for q in rows]
        return Response(out)
    @transaction.atomic
    def post(self,request,assignment_id):
        a=owned(request.user).select_for_update(of=('self',)).filter(pk=assignment_id,published=True).first()
        if not a:return missing()
        if timezone.now()>=a.due_at or FastAssignmentSubmission.objects.filter(assignment=a,student=request.user).exists():return Response({'code':'ASSIGNMENT_CLOSED'},status=409)
        answers=request.data.get('answers');rows=ordered(a,request.user)
        if not isinstance(answers,list) or len(answers)!=len(rows):return Response({'code':'INVALID_ANSWERS'},status=400)
        try:score=sum(score_question(q['correct'],ans,a.config['response_format']) for q,ans in zip(rows,answers))
        except ValueError:return Response({'code':'INVALID_ANSWERS'},status=400)
        FastAssignmentSubmission.objects.create(assignment=a,student=request.user,answers=answers,score=score)
        return Response({'submitted':True},status=201)
