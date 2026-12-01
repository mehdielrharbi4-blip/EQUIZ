"""Autorisations métier E-QUIZ : rôles indépendants, refus par défaut.

Les droits sur les promotions, modules et objets pédagogiques devront être
vérifiés en plus du rôle, par les vues/services concernés.
"""

from rest_framework import permissions

from .models import User
from .jwt_service import JWTClaims


def _active_user(request):
    user = getattr(request, "user", None)
    return (
        isinstance(user, User)
        and user.is_authenticated
        and user.is_active
        and user.statut == User.Statut.ACTIF
    )


def _aal(request):
    claims = getattr(request, "auth", None)
    if isinstance(claims, JWTClaims) and claims.aal in ("aal1", "aal2"):
        return claims.aal
    return None


class IsActiveUser(permissions.BasePermission):
    """Profil actif : réservé aux parcours d'authentification explicites.

    Réservé aux parcours de profil. Ne remplace pas une permission métier.
    """

    message = "Utilisateur inactif ou désactivé"
    code = "USER_INACTIVE"

    def has_permission(self, request, view) -> bool:
        return bool(_active_user(request))


class IsAuthenticatedAndActive(IsActiveUser):
    """Session métier valide pour tout rôle actif.

    Ne remplace pas une restriction de rôle ou de périmètre métier.
    """

    def has_permission(self, request, view) -> bool:
        self.message = IsActiveUser.message
        self.code = IsActiveUser.code
        if not super().has_permission(request, view):
            return False
        aal = _aal(request)
        if request.user.role not in User.Role.values:
            self.code = "INSUFFICIENT_ROLE"
            self.message = "Rôle métier invalide"
            return False
        if aal is None:
            self.message = "Niveau d'authentification non confirmé"
            self.code = "INVALID_AAL"
            return False
        return True


class RolePermission(permissions.BasePermission):
    """Autorisation explicite, sans héritage entre rôles.

    Par défaut (allowed_roles=None), la vue doit définir required_roles.
    Une classe spécialisée peut être restreinte par required_roles,
    mais jamais élargie. Une liste vide ou invalide refuse tout accès.
    """

    allowed_roles = None
    message = "Rôle insuffisant pour accéder à cette ressource"
    code = "INSUFFICIENT_ROLE"

    @staticmethod
    def _valid_roles(roles):
        return (
            isinstance(roles, (list, tuple, set, frozenset))
            and bool(roles)
            and all(isinstance(role, str) and role in User.Role.values for role in roles)
        )

    def has_permission(self, request, view) -> bool:
        self.message = type(self).message
        self.code = type(self).code

        gate = IsAuthenticatedAndActive()
        if not gate.has_permission(request, view):
            self.message, self.code = gate.message, gate.code
            return False

        configured = getattr(view, "required_roles", None)
        fixed = self.allowed_roles

        if fixed is None:
            allowed = configured
        else:
            if not self._valid_roles(fixed):
                return False
            if configured is not None:
                if not self._valid_roles(configured):
                    return False
                allowed = set(fixed).intersection(configured)
            else:
                allowed = fixed

        return bool(
            self._valid_roles(allowed)
            and request.user.role in allowed
        )


class IsAdminUser(RolePermission):
    allowed_roles = (User.Role.ADMIN,)
    message = "Accès réservé aux administrateurs"
    code = "ADMIN_REQUIRED"


class IsTeacherUser(RolePermission):
    allowed_roles = (User.Role.TEACHER,)
    message = "Accès réservé aux enseignants"
    code = "TEACHER_REQUIRED"


class IsStudentUser(RolePermission):
    allowed_roles = (User.Role.STUDENT,)
    message = "Accès réservé aux étudiants"
    code = "STUDENT_REQUIRED"


class IsAdminOrTeacher(RolePermission):
    """Usage explicite pour une opération réellement commune aux deux rôles."""

    allowed_roles = (User.Role.ADMIN, User.Role.TEACHER)
    message = "Accès réservé aux administrateurs et enseignants"
    code = "ADMIN_OR_TEACHER_REQUIRED"


class IsOwner(IsAuthenticatedAndActive):
    """Propriétaire uniquement, sans exception globale ADMIN.

    À composer avec une permission de rôle et un queryset filtré.
    Les objets ambigus ou dépourvus de propriétaire sont refusés.
    """

    message = "Vous n'êtes pas autorisé à accéder à cet objet"
    code = "NOT_OWNER"

    def has_object_permission(self, request, view, obj) -> bool:
        if not self.has_permission(request, view):
            return False
        self.message = IsOwner.message
        self.code = IsOwner.code
        owners = [
            owner for owner in (getattr(obj, "user", None), getattr(obj, "owner", None))
            if owner is not None
        ]
        return bool(owners and all(owner == request.user for owner in owners))


# Compatibilité des imports historiques. Aucun accès ADMIN universel.
# Préférer IsOwner pour les nouvelles vues.
IsOwnerOrAdmin = IsOwner



def role_required(*roles: User.Role):
    """Construit une permission explicite ; aucun rôle = refus."""

    class DynamicRolePermission(RolePermission):
        allowed_roles = tuple(roles)

    return DynamicRolePermission


# Alias historiques (ne pas confondre IsAdminUser avec la classe native DRF).
IsAdmin = IsAdminUser
IsTeacher = IsTeacherUser
IsStudent = IsStudentUser
IsAdminTeacher = IsAdminOrTeacher
