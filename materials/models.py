from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models

from courses.models import Course


class MaterialQuerySet(models.QuerySet):
    def with_course(self):
        return self.select_related("course")

    def published(self):
        return self.filter(status=Material.Status.PUBLISHED)

    def public(self):
        return self.filter(models.Q(owner__isnull=True) |
                           models.Q(status=Material.Status.PUBLISHED))

    def visible_to(self, user):
        if not user.is_authenticated:
            return self.public()
        if user.has_perm("materials.view_material") or user.has_perm(
            "materials.change_material"
        ) or user.has_perm("materials.archive_any_material"):
            return self
        return self.filter(models.Q(owner=user) | models.Q(owner__isnull=True) |
                           models.Q(status=Material.Status.PUBLISHED))

    def editable_by(self, user):
        return self if user.has_perm("materials.change_material") else self.filter(
            owner=user,
        )

    def archivable_by(self, user):
        if user.has_perm("materials.archive_any_material"):
            return self
        if user.has_perm("materials.change_material"):
            return self.filter(models.Q(owner=user) | models.Q(owner__isnull=True))
        return self.filter(owner=user)

    def available_to(self, student):
        return self.published().filter(
            course_id=student.course_id, course__is_active=True,
            available_from_year__lte=student.study_year,
        )

    def search(self, text):
        return self.filter(
            models.Q(title__icontains=text) | models.Q(course__name__icontains=text),
        )


class Material(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        PUBLISHED = "published", "Опубликован"
        ARCHIVED = "archived", "В архиве"

    objects = MaterialQuerySet.as_manager()

    class Category(models.TextChoices):
        LECTURE = "lecture", "Лекция"
        PRACTICE = "practice", "Практическое задание"
        EXAM = "exam", "Подготовка к экзамену"

    course = models.ForeignKey(
        Course, on_delete=models.PROTECT, related_name="materials", verbose_name="курс",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True,
        related_name="materials", verbose_name="автор",
    )
    title = models.CharField("название", max_length=255, db_index=True)
    category = models.CharField("категория", max_length=8, choices=Category.choices)
    publication_year = models.PositiveSmallIntegerField("год публикации")
    status = models.CharField(
        "статус", max_length=9, choices=Status.choices, default=Status.DRAFT,
    )
    min_study_year = models.PositiveSmallIntegerField(
        "минимальный год обучения", default=1,
    )
    cover = models.ImageField(
        "обложка", upload_to="materials/%Y/%m/", blank=True,
        validators=[FileExtensionValidator(["png", "jpg", "jpeg"])],
    )
    available_from_year = models.GeneratedField(
        verbose_name="доступен с года обучения",
        expression=models.Case(
            models.When(category="exam", min_study_year__lt=3, then=models.Value(3)),
            default=models.F("min_study_year"),
            output_field=models.PositiveSmallIntegerField(),
        ),
        output_field=models.PositiveSmallIntegerField(), db_persist=True,
    )

    class Meta:
        verbose_name = "материал"
        verbose_name_plural = "материалы"
        permissions = [("archive_any_material", "Может архивировать любые материалы")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(status__in=("draft", "published", "archived")),
                name="material_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(category__in=("lecture", "practice", "exam")),
                name="material_category_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(publication_year__range=(1900, 2100)),
                name="material_publication_year_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(min_study_year__range=(1, 6)),
                name="material_year_1_6",
            ),
        ]

    def __str__(self):
        return self.title

    def editable_by(self, user):
        return user.is_authenticated and (
            self.owner_id == user.pk or user.has_perm("materials.change_material")
        )

    def archivable_by(self, user):
        return user.is_authenticated and (
            self.owner_id == user.pk or user.has_perm("materials.archive_any_material")
            or (self.owner_id is None and user.has_perm("materials.change_material"))
        )
