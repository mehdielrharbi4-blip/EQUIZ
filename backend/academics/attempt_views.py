from django.utils import timezone
from rest_framework.response import Response
from accounts.permissions import IsStudentUser
from .models import QuizAttempt
from .module_views import ModuleBase, page_data, missing
from .attempt_service import perform, summary, correction


class AttemptActionView(ModuleBase):
    permission_classes=[IsStudentUser]
    http_method_names=['post','options']
    def post(self,request,attempt_id,action):
        fields={'lease','answers'} if action=='submit' else {'lease'}
        if action not in ('submit','cancel','heartbeat') or not isinstance(request.data,dict) or set(request.data)!=fields:
            return Response({'code':'INVALID_ACTION'},status=400)
        status,body=perform(request.user,request.auth.session_id,attempt_id,request.data['lease'],action,request.data.get('answers'))
        return Response(body,status=status)


class AttemptHistoryView(ModuleBase):
    permission_classes=[IsStudentUser]
    http_method_names=['get','head','options']
    def get(self,request):
        # Expired attempts are terminal even when the browser never sent cancellation.
        QuizAttempt.objects.filter(student=request.user,state='ACTIVE',expires_at__lte=timezone.now()).update(state='CANCELLED',ended_at=timezone.now())
        rows=QuizAttempt.objects.filter(student=request.user,state__in=['SUBMITTED','CANCELLED']).defer('questions','answers','lease_hash','session_id').order_by('-created_at','-pk')
        return Response(page_data(request,rows,summary))


class AttemptCorrectionView(ModuleBase):
    permission_classes=[IsStudentUser]
    http_method_names=['get','head','options']
    def get(self,request,attempt_id):
        a=QuizAttempt.objects.filter(pk=attempt_id,student=request.user,state='SUBMITTED').first()
        return Response(correction(a)) if a else missing()
