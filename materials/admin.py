from django.contrib import admin

from .forms import MaterialForm
from .models import Material


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    form = MaterialForm
    list_display = ("title", "course", "category", "status", "publication_year")
    list_filter = ("status", "category", "course", "publication_year")
    search_fields = ("title", "course__name")
    ordering = ("-publication_year", "title", "id")
    list_select_related = ("course",)
    autocomplete_fields = ("course",)
    readonly_fields = ("available_from_year", "owner")

    def save_model(self, request, obj, form, change):
        if not change:
            obj.owner = request.user
        super().save_model(request, obj, form, change)
