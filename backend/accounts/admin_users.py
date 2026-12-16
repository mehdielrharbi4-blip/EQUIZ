"""Administrative account directory and direct account provisioning."""
from django.db import DatabaseError, IntegrityError, transaction
from django.db.models import Q
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.views.decorators.cache import never_cache
from rest_framework import serializers
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .authentication import SupabaseJWTAuthentication
from .models import User
from .permissions import IsAdminUser
from .account_service import creation_enabled, create_identity, CreationUncertain, reset_identity_password, delete_identity

PAGE_SIZE = 25


class DirectoryEntry(serializers.ModelSerializer):
    identity_linked = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "nom", "prenom", "email", "role", "statut", "date_creation", "identity_linked")

    def get_identity_linked(self, instance):
        return instance.auth_user_id is not None

class CreateInput(serializers.Serializer):
    nom = serializers.CharField(max_length=150)
    prenom = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    role = serializers.ChoiceField(choices=(User.Role.TEACHER, User.Role.STUDENT))

    password = serializers.CharField(min_length=12, max_length=72, trim_whitespace=False, write_only=True)

    def validate(self, attrs):
        if set(self.initial_data) != set(self.fields):
            raise serializers.ValidationError("Unexpected or missing fields.")
        try:
            size = len(attrs["password"].encode("utf-8"))
        except UnicodeError:
            size = 73
        if not isinstance(self.initial_data.get("password"), str) or size > 72 or not attrs["password"].strip():
            raise serializers.ValidationError({"password": "Use 12 to 72 UTF-8 bytes, not whitespace only."})
        attrs["email"] = attrs["email"].strip().lower()
        return attrs


class DirectoryFilter(serializers.Serializer):
    q = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    role = serializers.ChoiceField(choices=User.Role.values, required=False)
    statut = serializers.ChoiceField(choices=User.Statut.values, required=False)
    page = serializers.IntegerField(min_value=1, max_value=10000, required=False, default=1)


@method_decorator(never_cache, name="dispatch")
@method_decorator(transaction.non_atomic_requests, name="dispatch")
class AdminUsersView(APIView):
    authentication_classes = [SupabaseJWTAuthentication]
    permission_classes = [IsAdminUser]
    parser_classes = [JSONParser]
    http_method_names = ["get", "post", "head", "options"]

    def get(self, request):
        filters = DirectoryFilter(data=request.query_params)
        filters.is_valid(raise_exception=True)
        data = filters.validated_data
        # Removed Auth identities stay in historical relations, not the directory.
        users = User.objects.exclude(
            role__in=(User.Role.TEACHER, User.Role.STUDENT),
            statut=User.Statut.DESACTIVE, auth_user_id__isnull=True,
        )
        if data["q"]:
            q = data["q"]
            users = users.filter(Q(nom__icontains=q) | Q(prenom__icontains=q) | Q(email__icontains=q))
        for field in ("role", "statut"):
            if field in data:
                users = users.filter(**{field: data[field]})
        start = (data["page"] - 1) * PAGE_SIZE
        entries = list(users.order_by("-date_creation", "id")[start:start + PAGE_SIZE + 1])
        return Response({"results": DirectoryEntry(entries[:PAGE_SIZE], many=True).data,
                         "page": data["page"], "has_next": len(entries) > PAGE_SIZE,
                         "creation_enabled": creation_enabled()})

    def post(self, request):
        if not creation_enabled():
            return Response({"code": "CREATION_DISABLED"}, status=503)
        serializer = CreateInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        password = data.pop("password")
        # Reserve locally before contacting the provider. A conflicting concurrent
        # request fails the database unique constraint for INVITE/ACTIF emails.
        try:
            with transaction.atomic(durable=True):
                if User.objects.filter(email__iexact=data["email"]).exclude(statut=User.Statut.DESACTIVE, auth_user_id__isnull=True, role__in=(User.Role.TEACHER, User.Role.STUDENT)).exists():
                    return Response({"code": "EMAIL_ALREADY_USED"}, status=409)
                user = User.objects.create_user(**data, statut=User.Statut.INVITE)
        except IntegrityError:
            return Response({"code": "ACCOUNT_CONFLICT"}, status=409)
        except DatabaseError:
            return Response({"code": "CREATION_DISABLED"}, status=503)
        # A network failure may follow a successful remote operation. Retain
        # the inactive reservation, never retry automatically or adopt by email.
        try:
            uid = create_identity(email=user.email, password=password, reservation_id=user.pk)
            with transaction.atomic(durable=True):
                updated = User.objects.filter(pk=user.pk, statut=User.Statut.INVITE,
                                              auth_user_id__isnull=True).update(auth_user_id=uid, statut=User.Statut.ACTIF, is_active=True)
                if updated != 1:
                    raise CreationUncertain()
        except (CreationUncertain, DatabaseError):
            return Response({"code": "CREATION_REVIEW_REQUIRED", "id": str(user.pk)}, status=503)
        user.auth_user_id = uid
        user.statut = User.Statut.ACTIF
        user.is_active = True
        return Response(DirectoryEntry(user).data, status=201)


class AccountActionInput(serializers.Serializer):
    action = serializers.ChoiceField(choices=("rename", "disable", "enable", "password", "delete"))
    nom = serializers.CharField(max_length=150, required=False)
    prenom = serializers.CharField(max_length=150, required=False)
    password = serializers.CharField(min_length=12, max_length=72, trim_whitespace=False, write_only=True, required=False)

    def validate(self, attrs):
        action = attrs["action"]
        fields = {"action", "nom", "prenom"} if action == "rename" else {"action", "password"} if action == "password" else {"action"}
        if set(self.initial_data) != fields or set(attrs) != fields:
            raise serializers.ValidationError("Unexpected or missing fields.")
        if action == "password":
            try:
                valid = isinstance(self.initial_data["password"], str) and bool(attrs["password"].strip()) and len(attrs["password"].encode("utf-8")) <= 72
            except UnicodeError:
                valid = False
            if not valid:
                raise serializers.ValidationError({"password": "Use 12 characters minimum and 72 UTF-8 bytes maximum."})
        return attrs


@method_decorator(never_cache, name="dispatch")
@method_decorator(transaction.non_atomic_requests, name="dispatch")
class AdminUserActionView(APIView):
    authentication_classes = [SupabaseJWTAuthentication]
    permission_classes = [IsAdminUser]
    parser_classes = [JSONParser]
    http_method_names = ["post", "options"]

    def post(self, request, user_id):
        serializer = AccountActionInput(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if data["action"] == "delete":
            return self.delete_account(user_id)
        try:
            with transaction.atomic():
                user = User.objects.select_for_update().filter(pk=user_id).first()
                if user is None:
                    return Response({"code": "ACCOUNT_NOT_FOUND"}, status=404)
                if user.role not in (User.Role.TEACHER, User.Role.STUDENT):
                    return Response({"code": "ACCOUNT_PROTECTED"}, status=403)
                if not user.auth_user_id or user.statut not in (User.Statut.ACTIF, User.Statut.DESACTIVE):
                    return Response({"code": "ACCOUNT_CONFLICT"}, status=409)
                action = data["action"]
                if action == "rename":
                    user.nom = data["nom"]
                    user.prenom = data["prenom"]
                    user.save(update_fields=["nom", "prenom"])
                elif action == "disable" and user.statut == User.Statut.ACTIF:
                    user.statut = User.Statut.DESACTIVE
                    user.is_active = False
                    user.date_desactivation = timezone.now()
                    user.save(update_fields=["statut", "is_active", "date_desactivation"])
                elif action == "enable" and user.statut == User.Statut.DESACTIVE:
                    if User.objects.exclude(pk=user.pk).filter(email__iexact=user.email).exclude(statut=User.Statut.DESACTIVE, auth_user_id__isnull=True, role__in=(User.Role.TEACHER, User.Role.STUDENT)).exists():
                        return Response({"code": "ACCOUNT_CONFLICT"}, status=409)
                    user.statut = User.Statut.ACTIF
                    user.is_active = True
                    user.date_desactivation = None
                    user.save(update_fields=["statut", "is_active", "date_desactivation"])
                elif action == "password":
                    if not creation_enabled():
                        return Response({"code": "CREATION_DISABLED"}, status=503)
                    reset_identity_password(uid=user.auth_user_id, email=user.email, password=data["password"])
                else:
                    return Response({"code": "ACCOUNT_CONFLICT"}, status=409)
        except IntegrityError:
            return Response({"code": "ACCOUNT_CONFLICT"}, status=409)
        except (DatabaseError, CreationUncertain):
            return Response({"code": "ACTION_UNCONFIRMED"}, status=503)
        return Response(DirectoryEntry(user).data)


    def delete_account(self, user_id):
        # Commit the application access block before contacting Supabase.
        # A provider failure must not restore access with a still-valid JWT.
        if not creation_enabled():
            return Response({"code": "CREATION_DISABLED"}, status=503)
        try:
            with transaction.atomic(durable=True):
                user = User.objects.select_for_update().filter(pk=user_id).first()
                if user is None:
                    return Response({"code": "ACCOUNT_NOT_FOUND"}, status=404)
                if user.role not in (User.Role.TEACHER, User.Role.STUDENT):
                    return Response({"code": "ACCOUNT_PROTECTED"}, status=403)
                if user.statut not in (User.Statut.ACTIF, User.Statut.DESACTIVE):
                    return Response({"code": "ACCOUNT_CONFLICT"}, status=409)
                if not user.auth_user_id:
                    return Response(DirectoryEntry(user).data)
                uid, email = user.auth_user_id, user.email
                if user.statut == User.Statut.ACTIF:
                    user.statut = User.Statut.DESACTIVE
                    user.is_active = False
                    user.date_desactivation = timezone.now()
                    user.save(update_fields=["statut", "is_active", "date_desactivation"])
            with transaction.atomic(durable=True):
                user = User.objects.select_for_update().get(pk=user_id)
                if user.role not in (User.Role.TEACHER, User.Role.STUDENT) or user.statut != User.Statut.DESACTIVE or user.is_active or user.auth_user_id != uid or user.email != email:
                    return Response({"code": "ACCOUNT_CONFLICT"}, status=409)
                delete_identity(uid=uid, email=email)
                # Keep the referenced academic profile; it cannot be reactivated.
                user.auth_user_id = None
                user.save(update_fields=["auth_user_id"])
            return Response(DirectoryEntry(user).data)
        except (DatabaseError, CreationUncertain, User.DoesNotExist):
            return Response({"code": "ACTION_UNCONFIRMED"}, status=503)
