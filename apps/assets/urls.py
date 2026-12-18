
from django.urls import path
from . import views

urlpatterns = [
    path("", views.asset_list, name="asset_list"),
    path("create/", views.asset_create, name="asset_create"),
    path("generate-tag/", views.asset_generate_tag, name="asset_generate_tag"),
    path("<int:pk>/", views.asset_detail, name="asset_detail"),
    path("update/<int:pk>/", views.asset_update, name="asset_update"),
    path("delete/<int:pk>/", views.asset_delete, name="asset_delete"),

    # Asset Categories
    path("categories/", views.category_list, name="category_list"),
    path("categories/create/", views.category_create, name="category_create"),
    path("categories/quick-create/", views.category_quick_create, name="category_quick_create"),
    path("categories/<int:pk>/edit/", views.category_update, name="category_update"),
    path("categories/<int:pk>/toggle-status/", views.category_toggle_status, name="category_toggle_status"),
]
