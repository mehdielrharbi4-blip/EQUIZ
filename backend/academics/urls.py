from django.urls import path
from .views import AdminPromotionsView
from .module_views import (
    TeacherPromotionsView, TeacherModulesView, TeacherModuleTypesView, TeacherModuleArchiveView,
    TeacherChaptersView, TeacherChapterArchiveView, StudentModulesView, StudentChaptersView,
    AdminModulesView, AdminModuleArchiveView, ModuleCatalogView,
)

from .document_views import (TeacherDocumentsView, StudentDocumentsView,
    TeacherDocumentFileView, StudentDocumentFileView, TeacherDocumentArchiveView)

app_name = "academics"
urlpatterns = [
    path("academics/catalog/", ModuleCatalogView.as_view(), name="module-catalog"),
    path("admin/promotions/", AdminPromotionsView.as_view(), name="admin-promotions"),
    path("teacher/promotions/", TeacherPromotionsView.as_view(), name="teacher-promotions"),
    path("teacher/modules/", TeacherModulesView.as_view(), name="teacher-modules"),
    path("teacher/modules/<uuid:module_id>/", TeacherModuleArchiveView.as_view(), name="teacher-module-archive"),
    path("teacher/modules/<uuid:module_id>/types/", TeacherModuleTypesView.as_view(), name="teacher-module-types"),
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
