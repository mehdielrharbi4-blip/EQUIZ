"""V8 module catalog: server-enforced role, promotion and owner boundaries."""
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import SupabaseJWTAuthentication
from accounts.models import User
from accounts.permissions import IsAdminUser, IsTeacherUser, IsStudentUser, RolePermission
from .catalog import MODULE_ICONS, QUESTION_TYPES, catalog_data, module_orientations
from .models import AffectationEtudiant, AutorisationEnseignant, Promotion, Module, Chapitre
from .views import StrictInput, promotion_data


class CreateModuleInput(StrictInput):
    titre = serializers.CharField(max_length=180)
    code = serializers.RegexField(regex=r"\A[A-Za-z0-9_-]+\Z", max_length=64)
    icone = serializers.ChoiceField(choices=MODULE_ICONS)
    promotion = serializers.UUIDField()
    types_autorises = serializers.ListField(child=serializers.ChoiceField(choices=QUESTION_TYPES), required=False, allow_empty=False, max_length=8)

    def validate(self, attrs):
        if not {'titre','code','icone','promotion'}<=set(self.initial_data)<=set(self.fields):
            raise serializers.ValidationError('Unexpected or missing fields.')
        if 'types_autorises' in attrs:
            values=attrs['types_autorises']
            if len(set(values))!=len(values): raise serializers.ValidationError('Duplicate orientations.')
            attrs['types_autorises']=[o for o in QUESTION_TYPES if o in values]
        return attrs

    def validate_code(self, value):
        return value.upper()


class PageInput(serializers.Serializer):
    page = serializers.IntegerField(min_value=1, max_value=10000, default=1)


def page_data(request, rows, transform):
    query = PageInput(data=request.query_params)
    query.is_valid(raise_exception=True)
    page = query.validated_data["page"]
    start = (page - 1) * 50
    batch = list(rows[start:start + 51])
    return {"results": [transform(item) for item in batch[:50]],
            "page": page, "has_next": len(batch) > 50}


def active_teacher_promotions(user):
    return Promotion.objects.filter(
        date_archivage__isnull=True,
        autorisations__enseignant_id=user.pk,
        autorisations__fin__isnull=True,
    )


def visible_modules(user):
    rows = Module.objects.filter(date_archivage__isnull=True)
    if user.role == User.Role.ADMIN:
        return rows
    rows = rows.filter(promotion__date_archivage__isnull=True)
    if user.role == User.Role.TEACHER:
        return rows.filter(enseignant_id=user.pk,
                           promotion_id__in=active_teacher_promotions(user).values("id"))
    if user.role == User.Role.STUDENT:
        return rows.filter(promotion_id__in=AffectationEtudiant.objects.filter(
            etudiant_id=user.pk, fin__isnull=True).values("promotion_id"))
    return rows.none()


def module_rows(user):
    rows = visible_modules(user).select_related(
        "enseignant", "promotion__annee", "promotion__cursus"
    ).annotate(
        nombre_chapitres=Count("chapitres", filter=Q(chapitres__date_archivage__isnull=True), distinct=True)
    )
    if user.role == User.Role.TEACHER:
        rows = rows.annotate(nombre_etudiants=Count(
            "promotion__affectations__etudiant_id", distinct=True,
            filter=Q(promotion__affectations__fin__isnull=True,
                     promotion__affectations__etudiant__role=User.Role.STUDENT,
                     promotion__affectations__etudiant__is_active=True,
                     promotion__affectations__etudiant__statut=User.Statut.ACTIF),
        ))
    return rows.order_by("code", "id")


def module_data(module, administrative=False):
    data = {
        "id": str(module.pk), "titre": module.titre, "code": module.code,
        "enseignant": {"id": str(module.enseignant_id), "nom": module.enseignant.nom,
                       "prenom": module.enseignant.prenom},
        "promotion": promotion_data(module.promotion),
    }
    if not administrative:
        data.update(icone=module.icone,
                    nombre_chapitres=module.nombre_chapitres,
                    orientations=module_orientations(module), types_autorises=module_orientations(module))
    if hasattr(module, "nombre_etudiants") and not administrative:
        data["nombre_etudiants"] = module.nombre_etudiants
    return data


def locked_active_teacher(user):
    # Same account lock as A1 authorization changes; check again after waiting.
    return User.objects.select_for_update().filter(
        pk=user.pk, role=User.Role.TEACHER, statut=User.Statut.ACTIF,
        is_active=True, auth_user_id=user.auth_user_id,
    ).first()


def missing():
    return Response({"code": "NOT_FOUND"}, status=404)


def conflict():
    return Response({"code": "CONFLICT"}, status=409)


@method_decorator(never_cache, name="dispatch")
class ModuleBase(APIView):
    authentication_classes = [SupabaseJWTAuthentication]
    parser_classes = [JSONParser]


class ModuleCatalogView(ModuleBase):
    permission_classes = [RolePermission]
    required_roles = (User.Role.TEACHER, User.Role.STUDENT)
    http_method_names = ["get", "head", "options"]

    def get(self, request):
        data = catalog_data()
        data["choices_per_question"] = 4
        return Response(data)


class TeacherPromotionsView(ModuleBase):
    permission_classes = [IsTeacherUser]
    http_method_names = ["get", "head", "options"]

    def get(self, request):
        rows = active_teacher_promotions(request.user).select_related(
            "annee", "cursus").order_by("-annee__debut", "cursus__nom", "niveau", "id")
        return Response(page_data(request, rows, promotion_data))


class TeacherModulesView(ModuleBase):
    permission_classes = [IsTeacherUser]
    http_method_names = ["get", "post", "head", "options"]

    def get(self, request):
        return Response(page_data(request, module_rows(request.user), module_data))

    def post(self, request):
        serializer = CreateModuleInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        try:
            with transaction.atomic():
                # Same lock order as administrator assignment/deletion.
                promo = Promotion.objects.select_for_update().filter(pk=data.pop("promotion"), date_archivage__isnull=True).first()
                if promo is None:
                    return missing()
                teacher = locked_active_teacher(request.user)
                if teacher is None:
                    return Response({"code": "TEACHER_REQUIRED"}, status=403)
                if not active_teacher_promotions(teacher).filter(pk=promo.pk).exists():
                    return missing()
                module = Module.objects.create(enseignant=teacher, promotion=promo, **data)
                return Response(module_data(module_rows(teacher).get(pk=module.pk)), status=201)
        except IntegrityError:
            return conflict()


class TeacherModuleArchiveView(ModuleBase):
    permission_classes = [IsTeacherUser]
    http_method_names = ["delete", "patch", "options"]

    def patch(self, request, module_id):
        if not isinstance(request.data, dict) or set(request.data) not in ({'orientations'},{'types_autorises'}):
            raise serializers.ValidationError('Unexpected fields.')
        field = serializers.ListField(child=serializers.ChoiceField(choices=QUESTION_TYPES), allow_empty=False, max_length=8)
        values = field.run_validation(request.data.get('orientations',request.data.get('types_autorises')))
        if len(set(values)) != len(values): raise serializers.ValidationError('Duplicate orientations.')
        with transaction.atomic():
            teacher = locked_active_teacher(request.user)
            if teacher is None: return Response({'code':'TEACHER_REQUIRED'}, status=403)
            module = visible_modules(teacher).select_for_update(of=('self',)).filter(pk=module_id).first()
            if module is None: return missing()
            module.types_autorises=[o for o in QUESTION_TYPES if o in values]; module.save(update_fields=['types_autorises'])
            return Response(module_data(module_rows(teacher).get(pk=module.pk)))

    def delete(self, request, module_id):
        with transaction.atomic():
            teacher = locked_active_teacher(request.user)
            if teacher is None:
                return Response({"code": "TEACHER_REQUIRED"}, status=403)
            module = visible_modules(teacher).select_for_update(of=("self",)).filter(pk=module_id).first()
            if module is None:
                return missing()
            module.date_archivage = timezone.now()
            module.save(update_fields=["date_archivage"])
            return Response(status=204)


class TeacherModuleTypesView(TeacherModuleArchiveView):
    http_method_names = ["patch", "options"]


class StudentModulesView(ModuleBase):
    permission_classes = [IsStudentUser]
    http_method_names = ["get", "head", "options"]

    def get(self, request):
        return Response(page_data(request, module_rows(request.user), module_data))


class ModuleChaptersView(ModuleBase):
    http_method_names = ["get", "head", "options"]

    def get(self, request, module_id):
        module = visible_modules(request.user).filter(pk=module_id).first()
        if module is None:
            return missing()
        rows = module.chapitres.filter(date_archivage__isnull=True).order_by("date_creation", "id")
        return Response(page_data(request, rows, lambda c: {"id": str(c.pk), "titre": c.titre}))


class ChapterInput(StrictInput):
    titre = serializers.CharField(max_length=180)


class TeacherChaptersView(ModuleChaptersView):
    permission_classes = [IsTeacherUser]
    http_method_names = ["get", "post", "head", "options"]

    def post(self, request, module_id):
        serializer = ChapterInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            teacher = locked_active_teacher(request.user)
            if teacher is None:
                return Response({"code": "TEACHER_REQUIRED"}, status=403)
            module = visible_modules(teacher).select_for_update(of=("self",)).filter(pk=module_id).first()
            if module is None:
                return missing()
            chapter = Chapitre.objects.create(module=module, **serializer.validated_data)
            return Response({"id": str(chapter.pk), "titre": chapter.titre}, status=201)


class TeacherChapterArchiveView(ModuleBase):
    permission_classes = [IsTeacherUser]
    http_method_names = ["delete", "options"]

    def delete(self, request, module_id, chapter_id):
        with transaction.atomic():
            teacher = locked_active_teacher(request.user)
            if teacher is None:
                return Response({"code": "TEACHER_REQUIRED"}, status=403)
            module = visible_modules(teacher).select_for_update(of=("self",)).filter(pk=module_id).first()
            if module is None:
                return missing()
            chapter = Chapitre.objects.select_for_update().filter(
                pk=chapter_id, module=module, date_archivage__isnull=True,
            ).first()
            if chapter is None:
                return missing()
            chapter.date_archivage = timezone.now()
            chapter.save(update_fields=["date_archivage"])
            return Response(status=204)


class StudentChaptersView(ModuleChaptersView):
    permission_classes = [IsStudentUser]


class AdminModulesView(ModuleBase):
    permission_classes = [IsAdminUser]
    http_method_names = ["get", "head", "options"]

    def get(self, request):
        # Administrative metadata only: no content, question settings or chapter data.
        rows = visible_modules(request.user).select_related(
            "enseignant", "promotion__annee", "promotion__cursus"
        ).order_by("code", "id")
        return Response(page_data(request, rows, lambda m: module_data(m, administrative=True)))


class AdminModuleArchiveView(ModuleBase):
    permission_classes = [IsAdminUser]
    http_method_names = ["delete", "options"]

    def delete(self, request, module_id):
        with transaction.atomic():
            module = visible_modules(request.user).select_for_update().filter(pk=module_id).first()
            if module is None:
                return missing()
            module.date_archivage = timezone.now()
            module.save(update_fields=["date_archivage"])
            return Response(status=204)
