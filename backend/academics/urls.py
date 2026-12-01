from django.urls import path
from .views import AdminPromotionsView

app_name = "academics"
urlpatterns = [path("admin/promotions/", AdminPromotionsView.as_view(), name="admin-promotions")]
