from collections import defaultdict
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.exceptions import NotFound
from accounts.permissions import IsStudentUser, IsTeacherUser
from .models import QuizAttempt, AffectationEtudiant, FastAssignmentSubmission
from .module_views import ModuleBase, visible_modules
from .statistics_service import summarize, ORIENTATION_TITLES
from .quiz_rules import score_question

def assignment_orientations(user, f, student_id=None):
    from .assignment_views import ordered
    rows=FastAssignmentSubmission.objects.filter(assignment__module_id__in=visible_modules(user).values("id"),assignment__published=True,assignment__due_at__lte=timezone.now()).select_related("assignment","student")
    if user.role=="STUDENT":rows=rows.filter(student=user)
    elif student_id is not None:rows=rows.filter(student_id=student_id)
    if f.get("module"):rows=rows.filter(assignment__module_id=f["module"])
    if f.get("start"):rows=rows.filter(submitted_at__date__gte=f["start"])
    if f.get("end"):rows=rows.filter(submitted_at__date__lte=f["end"])
    counts={}
    for submission in rows.iterator(chunk_size=100):
        a=submission.assignment;questions=ordered(a,submission.student)
        if len(questions)!=len(submission.answers):continue
        for q,answer in zip(questions,submission.answers):
            if f.get("chapter") and q.get("source",{}).get("chapter")!=str(f["chapter"]):continue
            oid=q.get("orientation")
            if not isinstance(oid,str) or oid not in ORIENTATION_TITLES:oid="unclassified"
            try:success=score_question(q["correct"],answer,a.config["response_format"],option_count=len(q["choices"]))
            except (ValueError,KeyError,TypeError):continue
            entry=counts.setdefault(oid,{"id":oid,"title":ORIENTATION_TITLES.get(oid,"Anciennes questions non classées"),"correct":0,"total":0})
            entry["correct"]+=success;entry["total"]+=1
    for entry in counts.values():entry["rate"]=round(100*entry["correct"]/entry["total"],2)
    return sorted(counts.values(),key=lambda v:v["id"])
from .attempt_service import correction


class Filters(serializers.Serializer):
    module = serializers.UUIDField(required=False)
    chapter = serializers.UUIDField(required=False)
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)
    def validate(self,data):
        if data.get('start') and data.get('end') and data['start']>data['end']:
            raise serializers.ValidationError('Invalid date interval')
        return data


def filters(request):
    form=Filters(data=request.query_params); form.is_valid(raise_exception=True)
    return form.validated_data


def apply_filters(rows,f):
    if f.get('module'): rows=rows.filter(module_id=f['module'])
    if f.get('start'): rows=rows.filter(ended_at__date__gte=f['start'])
    if f.get('end'): rows=rows.filter(ended_at__date__lte=f['end'])
    return rows.order_by('ended_at','id')


def teacher_scope(user):
    # The teacher may see submitted attempts for their currently authorized modules.
    return QuizAttempt.objects.filter(state='SUBMITTED',module_id__in=visible_modules(user).values('id'))


class StudentStatisticsView(ModuleBase):
    permission_classes=[IsStudentUser]
    def get(self,request):
        f=filters(request)
        own=QuizAttempt.objects.filter(student=request.user,state='SUBMITTED')
        options=list(own.values('module_id','module__titre').distinct().order_by('module__titre'))
        data,_=summarize(apply_filters(own,f),str(f['chapter']) if f.get('chapter') else None)
        data['assignment_orientations']=assignment_orientations(request.user,f)
        available={str(m['module_id']):m['module__titre'] for m in options}
        for mid,title in FastAssignmentSubmission.objects.filter(student=request.user,assignment__module_id__in=visible_modules(request.user).values('id'),assignment__published=True,assignment__due_at__lte=timezone.now()).values_list('assignment__module_id','assignment__module__titre').distinct():
            available[str(mid)]=title
        data['available_modules']=[{'id':mid,'title':title} for mid,title in sorted(available.items(),key=lambda x:x[1])]
        return Response(data)


class TeacherStatisticsView(ModuleBase):
    permission_classes=[IsTeacherUser]
    def get(self,request):
        f=filters(request)
        allowed=visible_modules(request.user)
        options=[{'id':str(m.pk),'title':m.titre} for m in allowed.order_by('titre','id')]
        if not f.get('module'):
            return Response({'available_modules':options})
        module=allowed.filter(pk=f['module']).first()
        if module is None: raise NotFound()
        rows=list(apply_filters(teacher_scope(request.user),f).select_related('student'))
        by_student=defaultdict(list)
        for a in rows: by_student[a.student_id].append(a)
        roster={a.etudiant_id:a.etudiant for a in AffectationEtudiant.objects.filter(promotion=module.promotion,fin__isnull=True,etudiant__role='STUDENT',etudiant__is_active=True,etudiant__statut='ACTIF').select_related('etudiant')}
        # Include historical participants of the authorized module, not unrelated students.
        for a in rows: roster[a.student_id]=a.student
        chapter=str(f['chapter']) if f.get('chapter') else None
        data,_=summarize(rows,chapter)
        data["assignment_orientations"]=assignment_orientations(request.user,f)
        ranked=[]
        for sid,u in roster.items():
            s,mean=summarize(by_student[sid],chapter)
            ranked.append((mean,{'id':str(sid),'name':f'{u.prenom} {u.nom}'.strip(),'quizzes':s['quizzes'],'average':s['average'],'last':s['last']}))
        ranked.sort(key=lambda r:(r[0] is None,-r[0] if r[0] is not None else 0,r[1]['name'],r[1]['id']))
        previous=None; rank=0; means=[]
        for i,(mean,item) in enumerate(ranked,1):
            if mean is not None:
                if mean!=previous: rank=i
                previous=mean; means.append(mean); item['rank']=rank
            else: item['rank']=None
        data.update(available_modules=options,students=[r[1] for r in ranked],active_students=len(means),roster_count=len(roster),average=round(float(sum(means)/len(means)),2) if means else None)
        activity=defaultdict(int)
        for h in data['history']: activity[h['date'][:10]] += 1
        distribution=[0]*5
        for mean in means: distribution[min(4,int(mean//4))]+=1
        data['activity']=[{'date':d,'count':n} for d,n in sorted(activity.items())]
        data['distribution']=[{'label':label,'count':count} for label,count in zip(['0–<4','4–<8','8–<12','12–<16','16–20'],distribution)]
        # Collective response contains no per-attempt student histories.
        data.pop('history'); data.pop('modules'); data.pop('best'); data.pop('last')
        return Response(data)


class TeacherStudentStatisticsView(ModuleBase):
    permission_classes=[IsTeacherUser]
    def get(self,request,student_id):
        f=filters(request)
        if not f.get('module') or not visible_modules(request.user).filter(pk=f['module']).exists(): raise NotFound()
        own=teacher_scope(request.user).filter(student_id=student_id,module_id=f['module'])
        module=visible_modules(request.user).get(pk=f['module'])
        if not own.exists() and not AffectationEtudiant.objects.filter(promotion_id=module.promotion_id,etudiant_id=student_id,fin__isnull=True,etudiant__role='STUDENT',etudiant__is_active=True,etudiant__statut='ACTIF').exists(): raise NotFound()
        rows=apply_filters(own,f)
        data,_=summarize(rows,str(f['chapter']) if f.get('chapter') else None)
        data['assignment_orientations']=assignment_orientations(request.user,f,student_id)
        return Response(data)


class TeacherAttemptCorrectionView(ModuleBase):
    permission_classes=[IsTeacherUser]
    def get(self,request,attempt_id):
        a=teacher_scope(request.user).filter(pk=attempt_id).first()
        if a is None: raise NotFound()
        return Response(correction(a))
