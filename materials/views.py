from django.contrib.auth.decorators import permission_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from .forms import MaterialFilterForm, MaterialForm
from .models import Material


def material_list(request):
    params = request.GET.copy()
    if not params.get("status") and params.get("published") == "1":
        params["status"] = Material.Status.PUBLISHED
    form = MaterialFilterForm(params)
    page = Paginator(form.results(), 2).get_page(request.GET.get("page"))
    return render(request, "materials/material_list.html", {
        "form": form, "page_obj": page,
    })


def missing_material(request):
    return render(
        request, "homepage/404.html", {"object_name": "Материал"}, status=404,
    )


def material_detail(request, material_id):
    material = get_object_or_404(
        Material.objects.with_course(),
        pk=material_id,
    )
    return render(request, "materials/material_detail.html", {"material": material})


def material_editor(request, material=None):
    if request.method == "POST":
        form = MaterialForm(request.POST, request.FILES, instance=material)
        if form.is_valid():
            saved = form.save()
            return redirect("materials:detail", material_id=saved.pk)
    else:
        form = MaterialForm(instance=material)
    return render(request, "materials/material_form.html", {
        "form": form, "material": material,
    })


@permission_required("materials.add_material", login_url="admin:login")
@require_http_methods(["GET", "POST"])
def material_create(request):
    return material_editor(request)


@permission_required("materials.change_material", login_url="admin:login")
@require_http_methods(["GET", "POST"])
def material_edit(request, material_id):
    material = Material.objects.filter(pk=material_id).first()
    if material is None:
        return missing_material(request)
    return material_editor(request, material)


@permission_required("materials.change_material", login_url="admin:login")
@require_POST
def material_archive(request, material_id):
    updated = Material.objects.filter(pk=material_id).update(
        status=Material.Status.ARCHIVED,
    )
    if not updated:
        return missing_material(request)
    return redirect("materials:detail", material_id=material_id)
