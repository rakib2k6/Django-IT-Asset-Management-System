from django.urls import path

from . import views

app_name = "vendors"

urlpatterns = [
    path("", views.vendor_list, name="vendor_list"),
    path("create/", views.vendor_create, name="vendor_create"),
    path("<int:pk>/", views.vendor_detail, name="vendor_detail"),
    path("<int:pk>/edit/", views.vendor_update, name="vendor_update"),
    path("<int:pk>/toggle-status/", views.vendor_toggle_status, name="vendor_toggle_status"),
    path("<int:pk>/delete/", views.vendor_delete, name="vendor_delete"),
    path("purchases/", views.purchase_list, name="purchase_list"),
    path("purchases/create/", views.purchase_create, name="purchase_create"),
    path("purchases/<int:pk>/", views.purchase_detail, name="purchase_detail"),
    path("purchases/<int:pk>/edit/", views.purchase_update, name="purchase_update"),
    path("purchases/<int:pk>/cancel/", views.purchase_cancel, name="purchase_cancel"),
    path("purchases/<int:pk>/delete/", views.purchase_delete, name="purchase_delete"),
    path(
        "purchases/<int:pk>/invoice-file/",
        views.purchase_document_download,
        name="purchase_document_download",
    ),
    path(
        "purchases/items/<int:item_pk>/register-assets/",
        views.purchase_item_register_assets,
        name="purchase_item_register_assets",
    ),
]
