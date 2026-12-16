from django.urls import path

from . import views

app_name = "warranty_repairs"

urlpatterns = [
    path("warranties/", views.warranty_list, name="warranty_list"),
    path("warranties/create/", views.warranty_create, name="warranty_create"),
    path("warranties/<int:pk>/", views.warranty_detail, name="warranty_detail"),
    path("warranties/<int:pk>/edit/", views.warranty_update, name="warranty_update"),
    path("warranties/<int:pk>/delete/", views.warranty_delete, name="warranty_delete"),
    path(
        "warranties/<int:pk>/document/",
        views.warranty_document_download,
        name="warranty_document_download",
    ),
    path("claims/", views.claim_list, name="claim_list"),
    path("claims/create/", views.claim_create, name="claim_create"),
    path("claims/<int:pk>/", views.claim_detail, name="claim_detail"),
    path("claims/<int:pk>/edit/", views.claim_update, name="claim_update"),
    path("repairs/", views.repair_list, name="repair_list"),
    path("repairs/create/", views.repair_create, name="repair_create"),
    path("repairs/<int:pk>/", views.repair_detail, name="repair_detail"),
    path("repairs/<int:pk>/edit/", views.repair_update, name="repair_update"),
    path("repairs/<int:pk>/delete/", views.repair_delete, name="repair_delete"),
    path("history/", views.repair_history, name="repair_history"),
]
