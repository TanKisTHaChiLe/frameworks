from django import forms
from django.utils import timezone

from courses.models import Student
from .models import Material


SORTS = {
    "recent": ("-publication_year", "title", "id"),
    "title": ("title", "id"),
    "course": ("course__name", "title", "id"),
}


class BootstrapFields:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            widget.attrs["class"] = (
                "form-select" if isinstance(widget, forms.Select) else "form-control"
            )


class MaterialFilterForm(BootstrapFields, forms.Form):
    q = forms.CharField(label="Название материала или курса", required=False,
                        max_length=255)
    category = forms.ChoiceField(
        label="Категория", required=False,
        choices=[("", "Все категории"), *Material.Category.choices],
    )
    status = forms.ChoiceField(
        label="Статус", required=False,
        choices=[("", "Все статусы"), *Material.Status.choices],
    )
    student = forms.ModelChoiceField(
        label="Доступно студенту", required=False, empty_label="Весь каталог",
        queryset=Student.objects.order_by("name", "pk"),
    )
    year = forms.IntegerField(label="Год публикации", required=False,
                              min_value=1900, max_value=2100)
    sort = forms.ChoiceField(
        label="Сортировка", required=False,
        choices=[("recent", "Сначала новые"), ("title", "По названию"),
                 ("course", "По курсу")],
    )

    def results(self, materials):
        materials = materials.with_course()
        if not self.is_valid():
            return materials.none()
        data = self.cleaned_data
        if data["student"]:
            materials = materials.available_to(data["student"])
        if data["q"]:
            materials = materials.search(data["q"])
        if data["category"]:
            materials = materials.filter(category=data["category"])
        if data["status"]:
            materials = materials.filter(status=data["status"])
        if data["year"]:
            materials = materials.filter(publication_year=data["year"])
        return materials.order_by(*SORTS[data["sort"] or "recent"])


class MaterialForm(BootstrapFields, forms.ModelForm):
    publication_year = forms.IntegerField(label="Год публикации",
                                          min_value=1900, max_value=2100)
    min_study_year = forms.IntegerField(
        label="Минимальный год обучения", min_value=1, max_value=6, initial=1,
        help_text="Экзаменационные материалы доступны с третьего года обучения.",
    )

    class Meta:
        model = Material
        fields = ("title", "course", "category", "status", "publication_year",
                  "min_study_year", "cover")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Название материала"}),
        }
        help_texts = {"cover": "Необязательное изображение в формате PNG или JPEG."}

    def __init__(self, *args, allow_archiving=True, **kwargs):
        super().__init__(*args, **kwargs)
        if not allow_archiving and self.instance.status != Material.Status.ARCHIVED:
            status = self.fields["status"]
            status.choices = [
                (value, label) for value, label in status.choices
                if value != Material.Status.ARCHIVED
            ]

    def clean_title(self):
        return " ".join(self.cleaned_data["title"].split())

    def clean(self):
        data = super().clean()
        if data.get("status") == Material.Status.PUBLISHED:
            year = data.get("publication_year")
            if year and year > timezone.localdate().year:
                self.add_error("publication_year",
                               "Для будущего года сохраните материал как черновик.")
            course = data.get("course")
            if course and not course.is_active:
                raise forms.ValidationError(
                    "Нельзя публиковать материал завершённого курса."
                )
        return data
