from django.urls import path

from . import views


app_name = "materials"

urlpatterns = [
    path("", views.material_list, name="list"),
    path("new/", views.material_create, name="create"),
    path("<int:material_id>/edit/", views.material_edit, name="edit"),
    path("<int:material_id>/archive/", views.material_archive, name="archive"),
    path("<int:material_id>/", views.material_detail, name="detail"),
]
