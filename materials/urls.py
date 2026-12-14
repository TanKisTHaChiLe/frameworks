from django.urls import path

from . import views


app_name = "materials"

urlpatterns = [
    path("", views.MaterialListView.as_view(), name="list"),
    path("mine/", views.MyMaterialListView.as_view(), name="mine"),
    path("new/", views.MaterialCreateView.as_view(), name="create"),
    path("<int:material_id>/edit/", views.MaterialUpdateView.as_view(), name="edit"),
    path("<int:material_id>/archive/", views.material_archive, name="archive"),
    path("<int:material_id>/", views.MaterialDetailView.as_view(), name="detail"),
]
