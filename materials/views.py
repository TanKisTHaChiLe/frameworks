from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_POST, require_safe
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from learning_portal.mixins import DataMixin

from .forms import MaterialFilterForm, MaterialForm
from .models import Material


class MaterialListView(DataMixin, ListView):
    template_name = "materials/material_list.html"
    title_page = "Учебные материалы"
    paginate_by = 2

    def get_materials(self):
        return Material.objects.public()

    def get_queryset(self):
        params = self.request.GET.copy()
        if not params.get("status") and params.get("published") == "1":
            params["status"] = Material.Status.PUBLISHED
        self.filter_form = MaterialFilterForm(params)
        return self.filter_form.results(self.get_materials())

    def paginate_queryset(self, queryset, page_size):
        paginator = Paginator(queryset, page_size)
        number = self.request.GET.get(self.page_kwarg)
        if number == "last":
            number = paginator.num_pages
        page = paginator.get_page(number)
        return paginator, page, page.object_list, page.has_other_pages()

    def get_context_data(self, **kwargs):
        return super().get_context_data(form=self.filter_form, **kwargs)


class MyMaterialListView(LoginRequiredMixin, MaterialListView):
    title_page = "Мои материалы"

    def get_materials(self):
        return Material.objects.filter(owner=self.request.user)


class MaterialDetailView(DataMixin, DetailView):
    model = Material
    pk_url_kwarg = "material_id"

    def get_queryset(self):
        return Material.objects.visible_to(self.request.user).select_related(
            "course", "owner",
        )

    def get_mixin_context(self):
        return {
            "title_page": self.object.title,
            "can_edit": self.object.editable_by(self.request.user),
            "can_archive": self.object.archivable_by(self.request.user),
        }


class MaterialFormMixin(DataMixin):
    model = Material
    form_class = MaterialForm
    template_name = "materials/material_form.html"

    def get_success_url(self):
        return reverse("materials:detail", args=[self.object.pk])


class MaterialCreateView(LoginRequiredMixin, MaterialFormMixin, CreateView):
    title_page = "Новый материал"

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MaterialUpdateView(LoginRequiredMixin, MaterialFormMixin, UpdateView):
    title_page = "Редактирование материала"
    pk_url_kwarg = "material_id"

    def get_queryset(self):
        return Material.objects.editable_by(self.request.user)

    def get_form_kwargs(self):
        return {
            **super().get_form_kwargs(),
            "allow_archiving": self.object.archivable_by(self.request.user),
        }


@login_required
@require_POST
def material_archive(request, material_id):
    materials = Material.objects.archivable_by(request.user)
    if not materials.filter(pk=material_id).update(status=Material.Status.ARCHIVED):
        raise Http404
    return redirect("materials:detail", material_id=material_id)


@require_safe
def material_cover(request, cover_path):
    material = Material.objects.visible_to(request.user).filter(
        cover=f"materials/{cover_path}",
    ).first()
    if material is None:
        raise Http404
    try:
        return FileResponse(material.cover.open("rb"))
    except FileNotFoundError as error:
        raise Http404 from error
