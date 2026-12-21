
from django.urls import path
from . import views

urlpatterns = [
    path("", views.assignment_list, name="assignment_list"),
    path("create/", views.assignment_create, name="assignment_create"),
    path("<int:assignment_id>/", views.assignment_detail, name="assignment_detail"),
    path(
        "<int:assignment_id>/update/",
        views.assignment_update,
        name="assignment_update",
    ),
    path(
        "<int:assignment_id>/return/",
        views.assignment_return,
        name="assignment_return",
    ),
    path(
        "<int:assignment_id>/delete/",
        views.assignment_delete,
        name="assignment_delete",
    ),
]
