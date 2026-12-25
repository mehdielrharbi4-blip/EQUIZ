from django.urls import path
from .views import AdminPromotionsView
from .module_views import (
    TeacherPromotionsView, TeacherModulesView, TeacherModuleArchiveView, TeacherModuleTypesView,
    TeacherChaptersView, TeacherChapterArchiveView, StudentModulesView, StudentChaptersView,
    AdminModulesView, AdminModuleArchiveView, ModuleCatalogView, ModulePeopleView,
)

from .document_views import (TeacherDocumentsView, StudentDocumentsView,
    TeacherDocumentFileView, StudentDocumentFileView, TeacherDocumentArchiveView, TeacherRecentDocumentsView)

from .quiz_views import QuizOptionsView
from .practice_views import PracticeGenerateView, PracticeJobView, PracticeCancelView, PracticeAttemptView

from .profile_views import MyPromotionsView

app_name = "academics"
from .attempt_views import AttemptActionView, AttemptHistoryView, AttemptCorrectionView


from .statistics_views import StudentStatisticsView, TeacherStatisticsView, TeacherStudentStatisticsView, TeacherStatisticsSummaryView
from .report_views import ReportsView, AdminReportsView, AdminReportDetailView, TeacherReportsView
from .notification_views import NotificationsView

from .assignment_views import TeacherAssignments, TeacherAssignmentDetail, StudentAssignments, StudentAssignmentDetail
from .ai_views import ai_synthesis_view
from .rag.views import (
    ChapterGenerateView, ChapterIndexView, ChapterReindexView,
    GenerationJobView, RagHealthView,
)

urlpatterns = [
    path("ai/synthesis/", ai_synthesis_view, name="ai-synthesis"),
    path("notifications/",NotificationsView.as_view()),
    path("teacher/reports/",TeacherReportsView.as_view()),
    path("teacher/assignments/",TeacherAssignments.as_view()),
    path("teacher/assignments/<uuid:assignment_id>/",TeacherAssignmentDetail.as_view()),
    path("student/assignments/",StudentAssignments.as_view()),
    path("student/assignments/<uuid:assignment_id>/",StudentAssignmentDetail.as_view()),
    path("student/statistics/", StudentStatisticsView.as_view()),
    path("teacher/statistics/", TeacherStatisticsView.as_view()),
    path("teacher/statistics/summary/", TeacherStatisticsSummaryView.as_view()),
    path("teacher/statistics/students/<uuid:student_id>/", TeacherStudentStatisticsView.as_view()),
    path("reports/", ReportsView.as_view()),
    path("admin/reports/", AdminReportsView.as_view()),
    path("admin/reports/<uuid:report_id>/", AdminReportDetailView.as_view()),
    path("student/quiz/generate/", PracticeGenerateView.as_view(), name="student-practice-generate"),
    path("student/quiz/jobs/<uuid:job_id>/", PracticeJobView.as_view(), name="student-practice-job"),
    path("student/quiz/jobs/<uuid:job_id>/cancel/", PracticeCancelView.as_view(), name="student-practice-cancel"),
    path("student/quiz/jobs/<uuid:job_id>/attempt/", PracticeAttemptView.as_view(), name="student-practice-attempt"),
    path("student/quiz/history/", AttemptHistoryView.as_view()),
    path("student/quiz/history/<uuid:attempt_id>/", AttemptCorrectionView.as_view()),
    path("student/quiz/attempts/<uuid:attempt_id>/<str:action>/", AttemptActionView.as_view()),
    path("academics/me/promotions/", MyPromotionsView.as_view(), name="my-promotions"),
    path("student/quiz/options/<uuid:module_id>/", QuizOptionsView.as_view(), name="quiz-options"),
    path("academics/catalog/", ModuleCatalogView.as_view(), name="module-catalog"),
    path("admin/promotions/", AdminPromotionsView.as_view(), name="admin-promotions"),
    path("teacher/module-people/", ModulePeopleView.as_view(), name="teacher-module-people"),
    path("teacher/rag/health/", RagHealthView.as_view(), name="teacher-rag-health"),
    path("teacher/modules/<uuid:module_id>/chapters/<uuid:chapter_id>/index/", ChapterIndexView.as_view(), name="teacher-rag-index"),
    path("teacher/modules/<uuid:module_id>/chapters/<uuid:chapter_id>/index/reindex/", ChapterReindexView.as_view(), name="teacher-rag-reindex"),
    path("teacher/modules/<uuid:module_id>/chapters/<uuid:chapter_id>/generate/", ChapterGenerateView.as_view(), name="teacher-rag-generate"),
    path("teacher/generation-jobs/<uuid:job_id>/", GenerationJobView.as_view(), name="teacher-generation-job"),
    path("teacher/generation-jobs/<uuid:job_id>/cancel/", GenerationJobView.as_view(), name="teacher-generation-job-cancel"),
    path("teacher/promotions/", TeacherPromotionsView.as_view(), name="teacher-promotions"),
    path("teacher/documents/recent/", TeacherRecentDocumentsView.as_view(), name="teacher-recent-documents"),
    path("teacher/modules/", TeacherModulesView.as_view(), name="teacher-modules"),
    path("teacher/modules/<uuid:module_id>/types/", TeacherModuleTypesView.as_view(), name="teacher-module-types"),
    path("teacher/modules/<uuid:module_id>/", TeacherModuleArchiveView.as_view(), name="teacher-module-archive"),
    path("teacher/modules/<uuid:module_id>/chapters/", TeacherChaptersView.as_view(), name="teacher-module-chapters"),
    path("teacher/modules/<uuid:module_id>/chapters/<uuid:chapter_id>/", TeacherChapterArchiveView.as_view(), name="teacher-chapter-archive"),
    path("student/modules/", StudentModulesView.as_view(), name="student-modules"),
    path("student/modules/<uuid:module_id>/chapters/", StudentChaptersView.as_view(), name="student-module-chapters"),
    path("admin/modules/", AdminModulesView.as_view(), name="admin-modules"),
    path("admin/modules/<uuid:module_id>/", AdminModuleArchiveView.as_view(), name="admin-module-archive"),
    path("teacher/modules/<uuid:module_id>/chapters/<uuid:chapter_id>/documents/", TeacherDocumentsView.as_view(), name="teacher-documents"),
    path("teacher/modules/<uuid:module_id>/chapters/<uuid:chapter_id>/documents/<uuid:document_id>/file/", TeacherDocumentFileView.as_view(), name="teacher-document-file"),
    path("teacher/modules/<uuid:module_id>/chapters/<uuid:chapter_id>/documents/<uuid:document_id>/", TeacherDocumentArchiveView.as_view(), name="teacher-document-archive"),
    path("student/modules/<uuid:module_id>/chapters/<uuid:chapter_id>/documents/", StudentDocumentsView.as_view(), name="student-documents"),
    path("student/modules/<uuid:module_id>/chapters/<uuid:chapter_id>/documents/<uuid:document_id>/file/", StudentDocumentFileView.as_view(), name="student-document-file"),
]

