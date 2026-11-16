from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, render

from courses.models import Student
from .models import Material


SORTS = {
    "recent": ("-publication_year", "title", "id"),
    "title": ("title", "id"),
    "course": ("course__name", "title", "id"),
}


def material_list(request):
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    sort = request.GET.get("sort", "recent")
    if sort not in SORTS:
        sort = "recent"
    status = request.GET.get("status", "")
    if not status and request.GET.get("published") == "1":
        status = Material.Status.PUBLISHED
    student_id = request.GET.get("student", "")
    materials = Material.objects.with_course()
    if student_id:
        try:
            student = Student.objects.filter(pk=int(student_id)).first()
        except ValueError:
            student = None
        materials = materials.available_to(student) if student else materials.none()
    if status in Material.Status.values:
        materials = materials.filter(status=status)
    if query:
        materials = materials.search(query)
    if category in Material.Category.values:
        materials = materials.filter(category=category)
    page = Paginator(materials.order_by(*SORTS[sort]), 2).get_page(
        request.GET.get("page"),
    )
    return render(request, "materials/material_list.html", {
        "page_obj": page, "query": query, "selected_category": category,
        "sort": sort, "status": status,
        "statuses": Material.Status.choices, "student_id": student_id,
        "students": Student.objects.order_by("name", "pk").values("pk", "name"),
    })


def material_detail(request, material_id):
    material = get_object_or_404(
        Material.objects.with_course(),
        pk=material_id,
    )
    return render(request, "materials/material_detail.html", {"material": material})
