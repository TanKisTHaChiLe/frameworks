from uuid import uuid4

from django.db import models
from django.urls import reverse


def new_course_slug():
    return f"course-{uuid4().hex}"


class Course(models.Model):
    name = models.CharField("название", max_length=255, unique=True)
    slug = models.SlugField("адрес курса", unique=True, default=new_course_slug)
    is_active = models.BooleanField("активный курс", default=True)

    class Meta:
        verbose_name = "курс"
        verbose_name_plural = "курсы"

    def get_absolute_url(self):
        return reverse("courses:by_slug", kwargs={"slug": self.slug})

    def __str__(self):
        return self.name


class Student(models.Model):
    course = models.ForeignKey(
        Course, on_delete=models.PROTECT, related_name="students", verbose_name="курс",
    )
    name = models.CharField("ФИО", max_length=255)
    study_year = models.PositiveSmallIntegerField("год обучения")

    class Meta:
        verbose_name = "студент"
        verbose_name_plural = "студенты"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(study_year__range=(1, 6)), name="student_year_1_6",
            ),
        ]

    def __str__(self):
        return self.name
