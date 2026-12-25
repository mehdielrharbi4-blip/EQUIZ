"""V8 module catalog: server-enforced role, promotion and owner boundaries."""
from django.db import IntegrityError, transaction
from django.db.models import Count, Exists, OuterRef, Q
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError

from accounts.authentication import SupabaseJWTAuthentication
from accounts.models import User
from accounts.permissions import IsAdminUser, IsTeacherUser, IsStudentUser, RolePermission
from .catalog import MODULE_ICONS, QUESTION_TYPES, catalog_data, module_orientations
from .models import AffectationEtudiant, AutorisationEnseignant, Promotion, Module, Chapitre
from .views import StrictInput, promotion_data


class MembershipInput(serializers.Serializer):
    enrollment_mode = serializers.ChoiceField(choices=("promotion", "selected"), required=False)
    students = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=2000)
    collaborators = serializers.ListField(child=serializers.UUIDField(), required=False, max_length=100)

    def validate(self, attrs):
        if not set(self.initial_data) <= set(self.fields):
            raise ValidationError("Champs de réglage inconnus.")
        for key in ("students", "collaborators"):
            if key in attrs and len(set(attrs[key])) != len(attrs[key]):
                raise ValidationError({key: "La sélection contient des doublons."})
        if ("enrollment_mode" in attrs) != ("students" in attrs):
            raise ValidationError("Précisez le mode et la sélection ensemble.")
        if attrs.get("enrollment_mode") == "promotion" and attrs["students"]:
            raise ValidationError("Ce mode inclut la promotion entière.")
        return attrs


class CreateModuleInput(MembershipInput):
    titre = serializers.CharField(max_length=180)
    code = serializers.RegexField(regex=r"\A[A-Za-z0-9_-]+\Z", max_length=64)
    icone = serializers.ChoiceField(choices=MODULE_ICONS)
    promotion = serializers.UUIDField()
    types_autorises = serializers.ListField(child=serializers.ChoiceField(choices=QUESTION_TYPES), required=False, allow_empty=False, max_length=8)

    def validate(self, attrs):
        attrs = super().validate(attrs)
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
        own = Q(enseignant_id=user.pk, promotion_id__in=active_teacher_promotions(user).values("id"))
        shared = Exists(Module.collaborators.through.objects.filter(module_id=OuterRef("pk"), user_id=user.pk))
        return rows.filter(own | Q(shared))
    if user.role == User.Role.STUDENT:
        selected = Exists(Module.selected_students.through.objects.filter(module_id=OuterRef("pk"), user_id=user.pk))
        return rows.filter(promotion_id__in=AffectationEtudiant.objects.filter(
            etudiant_id=user.pk, fin__isnull=True).values("promotion_id")).filter(
                Q(enrollment_mode="promotion") | Q(selected))
    return rows.none()


def module_rows(user):
    rows = visible_modules(user).select_related(
        "enseignant", "promotion__annee", "promotion__cursus"
    ).annotate(
        nombre_chapitres=Count("chapitres", filter=Q(chapitres__date_archivage__isnull=True), distinct=True)
    )
    if user.role == User.Role.TEACHER:
        eligible = Q(promotion__affectations__fin__isnull=True,
                     promotion__affectations__etudiant__role=User.Role.STUDENT,
                     promotion__affectations__etudiant__is_active=True,
                     promotion__affectations__etudiant__statut=User.Statut.ACTIF)
        selected = Exists(Module.selected_students.through.objects.filter(
            module_id=OuterRef("pk"), user_id=OuterRef("promotion__affectations__etudiant_id")))
        rows = rows.annotate(nombre_etudiants=Count(
            "promotion__affectations__etudiant_id", distinct=True,
            filter=eligible & (Q(enrollment_mode="promotion") | Q(selected))))
    return rows.order_by("code", "id")


def module_data(module, administrative=False):
    data = {
        "id": str(module.pk), "titre": module.titre, "code": module.code,
        "enseignant": {"id": str(module.enseignant_id), "nom": module.enseignant.nom,
                       "prenom": module.enseignant.prenom},
        "promotion": promotion_data(module.promotion),
    }
    if not administrative:
        data.update(icone=module.icone, enrollment_mode=module.enrollment_mode,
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
        return Response(page_data(request, module_rows(request.user), lambda row: teacher_module_data(row, request.user)))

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
                membership = {key: data.pop(key) for key in ("enrollment_mode", "students", "collaborators") if key in data}
                if "enrollment_mode" in membership:
                    data["enrollment_mode"] = membership["enrollment_mode"]
                module = Module.objects.create(enseignant=teacher, promotion=promo, **data)
                update_membership(module, membership)
                return Response(teacher_module_data(module_rows(teacher).get(pk=module.pk), teacher), status=201)
        except IntegrityError:
            return conflict()
        except Exception as exc:
            from rest_framework.exceptions import APIException
            if isinstance(exc, APIException):
                raise
            import sys, traceback
            print('=== MODULE CREATE ERROR ===', repr(exc), file=sys.stdout, flush=True)
            traceback.print_exc(file=sys.stdout)
            sys.stdout.flush()
            return Response({'code': 'MODULE_CREATE_ERROR', 'error_type': type(exc).__name__}, status=500)


class TeacherModuleArchiveView(ModuleBase):
    permission_classes = [IsTeacherUser]
    http_method_names = ["delete", "patch", "options"]

    def patch(self, request, module_id):
        if isinstance(request.data, dict) and set(request.data) & set(MembershipInput().fields):
            form = MembershipInput(data=request.data)
            form.is_valid(raise_exception=True)
            with transaction.atomic():
                teacher = locked_active_teacher(request.user)
                if teacher is None:
                    return missing()
                module = visible_modules(teacher).select_for_update(of=("self",)).filter(pk=module_id, enseignant=teacher).first()
                if module is None:
                    return missing()
                update_membership(module, form.validated_data)
                return Response(teacher_module_data(module_rows(teacher).get(pk=module.pk), teacher))
        if not isinstance(request.data, dict) or set(request.data) not in ({'orientations'},{'types_autorises'}):
            raise serializers.ValidationError('Unexpected fields.')
        field = serializers.ListField(child=serializers.ChoiceField(choices=QUESTION_TYPES), allow_empty=False, max_length=8)
        values = field.run_validation(request.data.get('orientations',request.data.get('types_autorises')))
        if len(set(values)) != len(values): raise serializers.ValidationError('Duplicate orientations.')
        with transaction.atomic():
            teacher = locked_active_teacher(request.user)
            if teacher is None: return Response({'code':'TEACHER_REQUIRED'}, status=403)
            module = visible_modules(teacher).select_for_update(of=('self',)).filter(pk=module_id, enseignant=teacher).first()
            if module is None: return missing()
            module.types_autorises=[o for o in QUESTION_TYPES if o in values]; module.save(update_fields=['types_autorises'])
            return Response(teacher_module_data(module_rows(teacher).get(pk=module.pk), teacher))

    def delete(self, request, module_id):
        with transaction.atomic():
            teacher = locked_active_teacher(request.user)
            if teacher is None:
                return Response({"code": "TEACHER_REQUIRED"}, status=403)
            module = visible_modules(teacher).select_for_update(of=("self",)).filter(pk=module_id, enseignant=teacher).first()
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



def eligible_people(role):
    return User.objects.filter(role=role, statut=User.Statut.ACTIF, is_active=True)


def eligible_students(promotion):
    ids = AffectationEtudiant.objects.filter(promotion=promotion, fin__isnull=True).values("etudiant_id")
    return eligible_people(User.Role.STUDENT).filter(pk__in=ids)


def module_students(module):
    rows = eligible_students(module.promotion_id)
    return rows.filter(selected_modules=module) if module.enrollment_mode == "selected" else rows


def teacher_module_data(module, user):
    return {**module_data(module), "is_owner": module.enseignant_id == user.pk}


def update_membership(module, data):
    if "enrollment_mode" in data:
        ids = data["students"]
        students = list(eligible_students(module.promotion_id).filter(pk__in=ids).values_list("pk", flat=True))
        if len(students) != len(ids):
            raise ValidationError({"students": "La sélection contient un étudiant inéligible."})
        if module.enrollment_mode != data["enrollment_mode"]:
            module.enrollment_mode = data["enrollment_mode"]
            module.save(update_fields=["enrollment_mode"])
        module.selected_students.set(students)
    if "collaborators" in data:
        ids = data["collaborators"]
        people = list(eligible_people(User.Role.TEACHER).exclude(pk=module.enseignant_id).filter(pk__in=ids).values_list("pk", flat=True))
        if len(people) != len(ids):
            raise ValidationError({"collaborators": "Sélectionnez des professeurs actifs distincts du responsable."})
        module.collaborators.set(people)


def person_data(person):
    return {"id": str(person.pk), "nom": person.nom, "prenom": person.prenom}


class ModulePeopleView(ModuleBase):
    permission_classes = [IsTeacherUser]

    def get(self, request):
        module_id = request.query_params.get("module")
        promotion_id = request.query_params.get("promotion")
        parse_id = serializers.UUIDField()
        if module_id:
            module = visible_modules(request.user).filter(pk=parse_id.run_validation(module_id)).first()
            if module is None:
                return missing()
            # Activity collaborators may target eligible module members.
            if request.query_params.get("kind") == "recipients":
                return self.people_page(request, module_students(module))
            if module.enseignant_id != request.user.pk:
                return missing()
            promotion = module.promotion_id
        elif promotion_id:
            promotion = parse_id.run_validation(promotion_id)
            if not active_teacher_promotions(request.user).filter(pk=promotion).exists():
                return missing()
            module = None
        else:
            raise ValidationError("Précisez le module ou la promotion.")
        if request.query_params.get("kind") == "settings" and module:
            return Response({"enrollment_mode": module.enrollment_mode,
                "students": [person_data(u) for u in module.selected_students.order_by("nom", "prenom")],
                "collaborators": [person_data(u) for u in module.collaborators.order_by("nom", "prenom")]})
        if request.query_params.get("kind") == "teachers":
            return self.people_page(request, eligible_people(User.Role.TEACHER).exclude(pk=request.user.pk))
        return self.people_page(request, eligible_students(promotion))

    @staticmethod
    def people_page(request, people):
        for word in request.query_params.get("q", "")[:120].split():
            people = people.filter(Q(nom__icontains=word) | Q(prenom__icontains=word))
        return Response(page_data(request, people.order_by("nom", "prenom", "pk"), person_data))
