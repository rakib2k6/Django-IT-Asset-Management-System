from django.urls import path

from . import views

app_name = "maintenance"

urlpatterns = [
    path("", views.maintenance_list, name="maintenance_list"),
    path("create/", views.maintenance_create, name="maintenance_create"),
    path("<int:pk>/", views.maintenance_detail, name="maintenance_detail"),
    path("<int:pk>/edit/", views.maintenance_update, name="maintenance_update"),
    path(
        "<int:pk>/status/<str:target_status>/",
        views.maintenance_transition,
        name="maintenance_transition",
    ),
    path("<int:pk>/delete/", views.maintenance_delete, name="maintenance_delete"),
    path(
        "asset/<int:asset_id>/",
        views.asset_maintenance_history,
        name="asset_history",
    ),
]
