from django.urls import path

from . import views
from . import views_profiles
from . import views_users

app_name = "asset_movement"

urlpatterns = [
    path("", views.home, name="home"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("api/preview/checkout/", views.checkout_preview, name="checkout_preview"),
    path("api/preview/checkin/", views.checkin_preview, name="checkin_preview"),
    path("assets/", views_profiles.asset_index, name="asset_index"),
    path("assets/<str:asset_barcode>/", views_profiles.asset_detail, name="asset_detail"),
    path("patrons/", views_profiles.student_index, name="patron_index"),
    path("patrons/<str:cardnumber>/", views_profiles.student_detail, name="patron_detail"),
    path("students/", views_profiles.student_index, name="student_index"),
    path("students/<str:cardnumber>/", views_profiles.student_detail, name="student_detail"),
    path("checkout/", views.checkout_view, name="checkout"),
    path("checkin/", views.checkin_view, name="checkin"),
    path("reports/", views.report_view, name="reports"),
    path("reports/export.xlsx", views.report_export_xlsx, name="report_export_xlsx"),
    path("users/", views_users.user_list, name="user_list"),
    path("users/create/", views_users.user_create, name="user_create"),
    path("users/<int:user_id>/edit/", views_users.user_update, name="user_update"),
    path("users/<int:user_id>/delete/", views_users.user_delete, name="user_delete"),
]
