from django.contrib import admin
from django.db.models import Count

from materials.models import Material
from .models import Course, Student


class MaterialInline(admin.TabularInline):
    model = Material
    fields = ("title", "category", "status", "available_from_year")
    readonly_fields = fields
    can_delete = False
    show_change_link = True
    extra = 0

    def has_add_permission(self, request, obj=None):
        return False


class StudentInline(admin.TabularInline):
    model = Student
    fields = ("name", "study_year")
    extra = 0


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "material_count", "slug")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    ordering = ("name",)
    inlines = (MaterialInline, StudentInline)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(num_materials=Count("materials"))

    @admin.display(description="Материалов", ordering="num_materials")
    def material_count(self, obj):
        return obj.num_materials


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("name", "course", "study_year")
    list_filter = ("study_year", "course")
    search_fields = ("name", "course__name")
    ordering = ("name", "id")
    list_select_related = ("course",)
    autocomplete_fields = ("course",)


admin.site.site_header = "Управление учебным порталом"
admin.site.site_title = "Учебный портал"
