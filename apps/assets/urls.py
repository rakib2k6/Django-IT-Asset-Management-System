
from django.urls import path
from . import views

urlpatterns = [
    path("", views.asset_list, name="asset_list"),
    path("create/", views.asset_create, name="asset_create"),
    path("<int:pk>/", views.asset_detail, name="asset_detail"),
    path("update/<int:pk>/", views.asset_update, name="asset_update"),
    path("delete/<int:pk>/", views.asset_delete, name="asset_delete"),

]
