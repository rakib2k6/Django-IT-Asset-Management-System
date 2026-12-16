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
]
