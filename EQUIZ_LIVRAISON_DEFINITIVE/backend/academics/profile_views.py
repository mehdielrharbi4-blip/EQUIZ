"""Optional self-profile information; never part of the login contract."""
from rest_framework.response import Response
from accounts.models import User
from accounts.permissions import RolePermission
from .models import Promotion
from .module_views import ModuleBase, active_teacher_promotions
from .views import promotion_data


class MyPromotionsView(ModuleBase):
    permission_classes = [RolePermission]
    required_roles = (User.Role.ADMIN, User.Role.TEACHER, User.Role.STUDENT)
    http_method_names = ["get", "head", "options"]

    def get(self, request):
        user = request.user
        if user.role == User.Role.TEACHER:
            rows = active_teacher_promotions(user)
        elif user.role == User.Role.STUDENT:
            rows = Promotion.objects.filter(
                date_archivage__isnull=True,
                affectations__etudiant_id=user.pk,
                affectations__fin__isnull=True,
            )
        else:
            return Response({"promotions": []})
        rows = rows.select_related("annee", "cursus").order_by(
            "-annee__debut", "cursus__nom", "niveau", "id"
        ).distinct()
        return Response({"promotions": [promotion_data(p) for p in rows]})
