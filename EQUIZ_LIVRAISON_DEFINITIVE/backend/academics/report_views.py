from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from accounts.permissions import RolePermission, IsAdminUser, IsTeacherUser
from .models import SiteReport, QuizAttempt
from .module_views import ModuleBase, page_data
from .statistics_views import teacher_scope


class ReportInput(serializers.Serializer):
    attempt_id=serializers.UUIDField(required=False)
    question_index=serializers.IntegerField(required=False,min_value=0,max_value=29)
    reason=serializers.ChoiceField(choices=['ANSWER','AMBIGUITY','NOTATION','MULTIPLE','SOURCE','EXPLANATION','TECHNICAL','OTHER'])
    comment=serializers.CharField(max_length=2000,allow_blank=True,default='')
    def validate(self,d):
        if 'attempt_id' in d:
            if 'question_index' not in d or d['reason']=='TECHNICAL': raise serializers.ValidationError('Invalid question context')
        elif 'question_index' in d or d['reason'] not in ('TECHNICAL','OTHER') or not d['comment'].strip():
            raise serializers.ValidationError('Description required for general reports')
        return d


def report_data(r,admin=False):
    a=r.attempt
    d={'id':str(r.pk),'reason':r.reason,'comment':r.comment,'status':r.status,'admin_comment':r.admin_comment,'created_at':r.created_at.isoformat(),'resolved_at':r.resolved_at.isoformat() if r.resolved_at else None,'module':(a.configuration.get('module_title') or a.module.titre) if a else None,'question_index':r.question_index}
    if admin:
        d['reporter']={'name':f'{r.reporter.prenom} {r.reporter.nom}'.strip(),'role':r.reporter.role}
        if a and r.question_index is not None and r.question_index<len(a.questions):
            q=a.questions[r.question_index]
            d['question']={k:q.get(k) for k in ('stem','choices','correct','explanations','source')}
            d['attempt_id']=str(a.pk)
    return d


class ReportsView(ModuleBase):
    permission_classes=[RolePermission]
    required_roles=['STUDENT','TEACHER']
    def get(self,request):
        rows=SiteReport.objects.filter(reporter=request.user).select_related('attempt').order_by('-created_at','-pk')
        return Response(page_data(request,rows,report_data))
    def post(self,request):
        s=ReportInput(data=request.data);s.is_valid(raise_exception=True);d=s.validated_data
        a=None; index=d.get('question_index')
        if 'attempt_id' in d:
            scope=QuizAttempt.objects.filter(student=request.user,state='SUBMITTED') if request.user.role=='STUDENT' else teacher_scope(request.user)
            a=scope.filter(pk=d['attempt_id']).first()
            if a is None or index>=len(a.questions): raise NotFound()
            r,created=SiteReport.objects.get_or_create(reporter=request.user,attempt=a,question_index=index,reason=d['reason'],defaults={'comment':d['comment']})
        else:
            r=SiteReport.objects.create(reporter=request.user,reason=d['reason'],comment=d['comment']);created=True
        return Response(report_data(r),status=201 if created else 200)


class ReviewInput(serializers.Serializer):
    status=serializers.ChoiceField(choices=['NEW','IN_PROGRESS','RESOLVED','DISMISSED'])
    admin_comment=serializers.CharField(max_length=2000,allow_blank=True,default='')


class AdminReportsView(ModuleBase):
    permission_classes=[IsAdminUser]
    def get(self,request):
        rows=SiteReport.objects.select_related('reporter','attempt').order_by('-created_at','-pk')
        counts={r['status']:r['n'] for r in rows.values('status').annotate(n=Count('pk')).order_by()}
        status=request.query_params.get('status')
        if status:
            if status == 'ACTIVE':
                rows=rows.filter(status__in=('NEW','IN_PROGRESS'))
            elif status == 'HISTORY':
                rows=rows.filter(status__in=('RESOLVED','DISMISSED')).order_by('-resolved_at','-created_at','-pk')
            elif status in ('NEW','IN_PROGRESS','RESOLVED','DISMISSED'):
                rows=rows.filter(status=status)
            else:
                raise serializers.ValidationError('Invalid status')
        return Response({**page_data(request,rows,lambda r:report_data(r,True)),'counts':counts})


class AdminReportDetailView(ModuleBase):
    permission_classes=[IsAdminUser]
    def patch(self,request,report_id):
        s=ReviewInput(data=request.data);s.is_valid(raise_exception=True)
        with transaction.atomic():
            # Lock only the report, avoiding a nullable outer join on the attempt.
            r=SiteReport.objects.select_for_update().filter(pk=report_id).first()
            if r is None: raise NotFound()
            if r.status in ('RESOLVED','DISMISSED'):
                return Response({'code':'REPORT_CLOSED'},status=409)
            r.status=s.validated_data['status'];r.admin_comment=s.validated_data['admin_comment'];r.reviewed_by=request.user
            r.resolved_at=timezone.now() if r.status in ('RESOLVED','DISMISSED') else None
            r.save(update_fields=['status','admin_comment','reviewed_by','resolved_at'])
            return Response(report_data(r,True))


def teacher_reports(user):
    return SiteReport.objects.filter(reporter__role='STUDENT',attempt__in=teacher_scope(user))


class TeacherReportsView(ModuleBase):
    permission_classes=[IsTeacherUser]
    http_method_names=['get','head','options']
    def get(self,request):
        rows=teacher_reports(request.user).select_related('attempt__module','reporter').order_by('-created_at','-pk')
        return Response(page_data(request,rows,lambda r:report_data(r,True)))
