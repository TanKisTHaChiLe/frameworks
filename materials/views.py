from django.contrib.auth.decorators import permission_required
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from learning_portal.mixins import DataMixin

from .forms import MaterialFilterForm, MaterialForm
from .models import Material


class MaterialListView(DataMixin, ListView):
    template_name = "materials/material_list.html"
    title_page = "Учебные материалы"
    paginate_by = 2

    def get_queryset(self):
        params = self.request.GET.copy()
        if not params.get("status") and params.get("published") == "1":
            params["status"] = Material.Status.PUBLISHED
        self.filter_form = MaterialFilterForm(params)
        return self.filter_form.results()

    def paginate_queryset(self, queryset, page_size):
        paginator = Paginator(queryset, page_size)
        number = self.request.GET.get(self.page_kwarg)
        if number == "last":
            number = paginator.num_pages
        page = paginator.get_page(number)
        return paginator, page, page.object_list, page.has_other_pages()

    def get_context_data(self, **kwargs):
        return super().get_context_data(form=self.filter_form, **kwargs)


class MaterialDetailView(DataMixin, DetailView):
    model = Material
    pk_url_kwarg = "material_id"

    def get_queryset(self):
        return Material.objects.with_course()

    def get_mixin_context(self):
        return {"title_page": self.object.title}


class MaterialFormMixin(DataMixin):
    model = Material
    form_class = MaterialForm
    template_name = "materials/material_form.html"

    def get_success_url(self):
        return reverse("materials:detail", args=[self.object.pk])


@method_decorator(
    permission_required("materials.add_material", login_url="admin:login"),
    name="dispatch",
)
class MaterialCreateView(MaterialFormMixin, CreateView):
    title_page = "Новый материал"


@method_decorator(
    permission_required("materials.change_material", login_url="admin:login"),
    name="dispatch",
)
class MaterialUpdateView(MaterialFormMixin, UpdateView):
    title_page = "Редактирование материала"
    pk_url_kwarg = "material_id"


@permission_required("materials.change_material", login_url="admin:login")
@require_POST
def material_archive(request, material_id):
    updated = Material.objects.filter(pk=material_id).update(
        status=Material.Status.ARCHIVED,
    )
    if not updated:
        raise Http404
    return redirect("materials:detail", material_id=material_id)
