"""Admin-only academic operations; no external services or account changes."""
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.authentication import SupabaseJWTAuthentication
from accounts.models import User
from accounts.permissions import IsAdminUser
from .levels import academic_start, level_of
from .models import AnneeUniversitaire, Cursus, Promotion, AffectationEtudiant, AutorisationEnseignant


class StrictInput(serializers.Serializer):
    def validate(self, attrs):
        if set(self.initial_data) != set(self.fields):
            raise serializers.ValidationError("Unexpected or missing fields.")
        return attrs


class CreatePromotion(StrictInput):
    action = serializers.ChoiceField(choices=("create",))
    annee_diplomation = serializers.IntegerField(min_value=1901, max_value=2201)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if not 1 <= attrs["annee_diplomation"] - academic_start() <= 5:
            raise serializers.ValidationError("Graduation year outside the current five levels.")
        return attrs


class AssignmentInput(StrictInput):
    action = serializers.ChoiceField(choices=("assign",))
    promotion = serializers.UUIDField()
    email = serializers.EmailField(max_length=254)
    role = serializers.ChoiceField(choices=(User.Role.STUDENT, User.Role.TEACHER))


class RemoveInput(StrictInput):
    action = serializers.ChoiceField(choices=("remove",))
    promotion = serializers.UUIDField()
    user_id = serializers.UUIDField()
    role = serializers.ChoiceField(choices=(User.Role.STUDENT, User.Role.TEACHER))


class DeletePromotion(StrictInput):
    action = serializers.ChoiceField(choices=("delete",))
    promotion = serializers.UUIDField()


class FilterInput(serializers.Serializer):
    promotion = serializers.UUIDField(required=False)
    candidates = serializers.ChoiceField(choices=(User.Role.STUDENT,User.Role.TEACHER),required=False)
    page = serializers.IntegerField(min_value=1, max_value=10000, default=1)


def promotion_data(p):
    cursus, niveau = level_of(p.annee_diplomation)
    return {"id": str(p.pk), "annee": p.annee.debut, "cursus": cursus,
            "niveau": niveau, "annee_diplomation": p.annee_diplomation,
            "archivee": p.date_archivage is not None}


def member_data(user):
    return {"id": str(user.pk), "nom": user.nom, "prenom": user.prenom,
            "email": user.email, "role": user.role, "statut": user.statut}


@method_decorator(never_cache, name="dispatch")
class AdminPromotionsView(APIView):
    authentication_classes = [SupabaseJWTAuthentication]
    permission_classes = [IsAdminUser]
    parser_classes = [JSONParser]
    http_method_names = ["get", "post", "head", "options"]

    def get(self, request):
        filters = FilterInput(data=request.query_params)
        filters.is_valid(raise_exception=True)
        data = filters.validated_data
        start = (data["page"] - 1) * 50
        if "candidates" in data:
            rows=list(User.objects.filter(role=data["candidates"],statut=User.Statut.ACTIF,is_active=True,auth_user_id__isnull=False).order_by("email","id")[start:start+51])
            return Response({"results":[member_data(u) for u in rows[:50]],"page":data["page"],"has_next":len(rows)>50})
        if "promotion" not in data:
            rows = list(Promotion.objects.filter(date_archivage__isnull=True).select_related("annee", "cursus").order_by("annee_diplomation", "id")[start:start + 51])
            return Response({"results": [promotion_data(p) for p in rows[:50]], "page": data["page"], "has_next": len(rows) > 50})
        p = Promotion.objects.filter(pk=data["promotion"]).first()
        if p is None:
            return Response({"code": "NOT_FOUND"}, status=404)
        student_ids = AffectationEtudiant.objects.filter(promotion=p, fin__isnull=True).values("etudiant_id")
        teacher_ids = AutorisationEnseignant.objects.filter(promotion=p, fin__isnull=True).values("enseignant_id")
        from django.db.models import Q
        rows = list(User.objects.filter(Q(pk__in=student_ids) | Q(pk__in=teacher_ids)).order_by("role", "nom", "prenom", "id")[start:start + 51])
        return Response({"results": [member_data(u) for u in rows[:50]], "page": data["page"], "has_next": len(rows) > 50})

    def post(self, request):
        if not isinstance(request.data, dict):
            return Response({"code": "INVALID_INPUT"}, status=400)
        cls = {"create": CreatePromotion, "assign": AssignmentInput, "remove": RemoveInput, "delete": DeletePromotion}.get(request.data.get("action")) if isinstance(request.data.get("action"), str) else None
        if cls is None:
            return Response({"code": "INVALID_INPUT"}, status=400)
        serializer = cls(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            with transaction.atomic():
                if data["action"] == "create":
                    graduation = data["annee_diplomation"]
                    same = Promotion.objects.select_for_update().filter(annee_diplomation=graduation)
                    if same.filter(date_archivage__isnull=True).exists():
                        return Response({"code": "PROMOTION_EXISTS"}, status=409)
                    p = same.order_by("-date_archivage").first()
                    if p is not None:
                        p.date_archivage = None
                        p.save(update_fields=["date_archivage"])
                    else:
                        year, _ = AnneeUniversitaire.objects.get_or_create(debut=academic_start())
                        cursus, _ = Cursus.objects.get_or_create(nom="EMINES")
                        p = Promotion.objects.create(annee=year, cursus=cursus, niveau=str(graduation), annee_diplomation=graduation)
                    return Response(promotion_data(p), status=201)
                if data["action"] == "delete":
                    # Preserve all historical relations. Never cascade into academic records.
                    p = Promotion.objects.select_for_update().filter(pk=data["promotion"],date_archivage__isnull=True).first()
                    if p is None:
                        return Response({"code": "NOT_FOUND"}, status=404)
                    if p.affectations.filter(fin__isnull=True).exists() or p.autorisations.filter(fin__isnull=True).exists() or p.modules.filter(date_archivage__isnull=True).exists():
                        return Response({"code": "PROMOTION_IN_USE"}, status=409)
                    if p.affectations.exists() or p.autorisations.exists() or p.modules.exists():
                        p.date_archivage=timezone.now()
                        p.save(update_fields=["date_archivage"])
                        return Response({"ok":True,"archived":True})
                    deleted, _ = p.delete()
                    if deleted != 1:
                        return Response({"code": "CONFLICT"}, status=409)
                    return Response({"ok": True})
                p = Promotion.objects.select_for_update().filter(pk=data["promotion"], date_archivage__isnull=True).first()
                if p is None:
                    return Response({"code": "NOT_FOUND"}, status=404)
                # Lock the account to serialize transfers and authorization changes.
                # A disabled account cannot be newly assigned; removal is allowed.
                candidates = User.objects.select_for_update().filter(role=data["role"])
                if data["action"] == "assign":
                    candidates = candidates.filter(email__iexact=data["email"], statut=User.Statut.ACTIF, is_active=True, auth_user_id__isnull=False)
                else:
                    ids = (AffectationEtudiant.objects.filter(promotion=p, fin__isnull=True).values("etudiant_id")
                           if data["role"] == User.Role.STUDENT else AutorisationEnseignant.objects.filter(promotion=p, fin__isnull=True).values("enseignant_id"))
                    candidates = candidates.filter(pk=data["user_id"], pk__in=ids)
                matches = list(candidates.order_by("id")[:2])
                if len(matches) != 1:
                    return Response({"code": "ACCOUNT_NOT_UNIQUE_OR_NOT_FOUND"}, status=409)
                user = matches[0]
                now = timezone.now()
                if data["role"] == User.Role.STUDENT:
                    current = AffectationEtudiant.objects.filter(etudiant=user, fin__isnull=True)
                    if data["action"] == "remove":
                        current.filter(promotion=p).update(fin=now)
                    elif not current.filter(promotion=p).exists():
                        current.update(fin=now)
                        AffectationEtudiant.objects.create(etudiant=user, promotion=p, debut=now)
                else:
                    current = AutorisationEnseignant.objects.filter(enseignant=user, promotion=p, fin__isnull=True)
                    if data["action"] == "remove":
                        current.update(fin=now)
                    elif not current.exists():
                        AutorisationEnseignant.objects.create(enseignant=user, promotion=p, debut=now)
                return Response({"ok": True})
        except IntegrityError:
            return Response({"code": "PROMOTION_IN_USE" if data["action"] == "delete" else "CONFLICT"}, status=409)
