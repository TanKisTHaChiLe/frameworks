"""Проверки веб-интерфейса Django."""

import os

import django
import pytest
from django.contrib.staticfiles import finders
from django.test import Client
from django.urls import reverse


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "learning_portal.settings")
django.setup()

pytestmark = pytest.mark.usefixtures("portal_database")


def test_main_pages_are_available():
    client = Client()
    for url in ("/", "/courses/", "/materials/", "/courses/statistics/"):
        assert client.get(url).status_code == 200


def test_detail_pages_use_project_data():
    client = Client()
    assert "Программирование на Python" in client.get("/courses/1/").content.decode()
    assert "Основы Python" in client.get("/materials/1/").content.decode()


def test_missing_objects_return_404():
    client = Client()
    assert client.get("/courses/999/").status_code == 404
    assert client.get("/materials/999/").status_code == 404


def test_named_routes_and_static_files_are_configured():
    assert reverse("homepage:index") == "/"
    assert reverse("courses:detail", args=[1]) == "/courses/1/"
    assert reverse("materials:list") == "/materials/"
    assert finders.find("css/style.css") is not None
    assert finders.find("js/main.js") is not None


def test_material_search_and_statistics_use_sqlite():
    client = Client()
    response = client.get("/materials/", {"q": "Python", "category": "exam"})
    content = response.content.decode()
    assert "Подготовка к экзамену по Python" in content
    assert "Основы Python" not in content

    response = client.get("/courses/statistics/", {"minimum": 2})
    content = response.content.decode()
    assert "Программирование на Python" in content
    assert "Алгоритмы и структуры данных" not in content


def test_filtered_pagination_keeps_query_and_order():
    from html import unescape
    import re

    client = Client()
    params = {"q": "Python", "published": "1", "sort": "title"}
    first = client.get("/materials/", params).content.decode()
    assert "Страница 1 из 2" in first
    link = unescape(re.search(r'href="([^"]+)">Далее', first)[1])
    second = client.get("/materials/" + link).content.decode()
    assert "Страница 2 из 2" in second
    assert "Подготовка к экзамену по Python" in second
    assert "Основы Python" not in second
    assert "published=1" in link and "sort=title" in link and "q=Python" in link


def test_import_matches_source_and_preserves_relations():
    import sqlite3
    from contextlib import closing

    from django.conf import settings
    from django.core.management import call_command
    from courses.models import Course, Student
    from materials.models import Material

    call_command("import_pr7")
    source = settings.BASE_DIR / "data/learning_portal.sqlite"
    with closing(sqlite3.connect(source)) as db:
        for table, model in [
            ("courses", Course), ("students", Student), ("materials", Material),
        ]:
            fields = [row[1] for row in db.execute(f"PRAGMA table_info({table})")]
            sql = f"SELECT {', '.join(fields)} FROM {table} ORDER BY id"
            expected = db.execute(sql).fetchall()
            if model is Material:
                index = fields.index("is_published")
                fields[index] = "status"
                expected = [
                    (*row[:index], "published" if row[index] else "draft",
                     *row[index + 1:]) for row in expected
                ]
            assert list(model.objects.order_by("pk").values_list(*fields)) == expected


def test_material_crud_and_course_protection():
    from django.db.models.deletion import ProtectedError
    from courses.models import Course

    course = Course.objects.create(name="Учебный курс")
    material = course.materials.create(
        title="Пример", category="lecture", publication_year=2026,
    )
    try:
        material.status = material.Status.PUBLISHED
        material.save(update_fields=["status"])
        assert course.materials.get(pk=material.pk).status == "published"
        with pytest.raises(ProtectedError):
            course.delete()
    finally:
        material.delete()
        course.delete()


def test_student_access_depends_on_status_course_and_effective_year():
    from django.db import transaction
    from courses.models import Student
    from materials.models import Material

    with transaction.atomic():
        students = Student.objects.in_bulk([1, 2])
        junior, senior = students[1], students[2]
        exam = Material.objects.get(pk=3)
        exam.min_study_year = 1
        exam.save()
        exam.refresh_from_db()
        assert exam.available_from_year == 3
        junior_ids = Material.objects.available_to(junior).values_list("pk", flat=True)
        assert list(junior_ids) == [1]
        assert Material.objects.available_to(senior).filter(pk=exam.pk).exists()
        for status in (Material.Status.ARCHIVED, Material.Status.DRAFT):
            exam.status = status
            exam.save()
            assert not Material.objects.available_to(senior).filter(pk=exam.pk).exists()
        senior.course.is_active = False
        senior.course.save()
        assert not Material.objects.available_to(senior).exists()
        transaction.set_rollback(True)


def test_course_slug_and_related_query_count():
    from django.db import connection
    from django.test.utils import CaptureQueriesContext
    from courses.models import Course
    from materials.models import Material

    course = Course.objects.get(pk=1)
    response = Client().get(course.get_absolute_url())
    assert response.status_code == 200 and course.name in response.content.decode()
    with CaptureQueriesContext(connection) as queries:
        names = [material.course.name for material in Material.objects.with_course()]
    assert len(names) == 5 and len(queries) == 1


def test_admin_filters_and_inlines():
    from django.contrib.auth import get_user_model

    client = Client()
    user = get_user_model().objects.create_superuser(username="test-pr10")
    client.force_login(user)
    response = client.get(reverse("admin:materials_material_changelist"), {
        "q": "Python", "status__exact": "published",
    })
    assert response.status_code == 200 and "Основы Python" in response.content.decode()
    response = client.get(reverse("admin:courses_course_change", args=[1]))
    assert "Основы Python" in response.content.decode()
    assert "Анна Иванова" in response.content.decode()


def test_material_forms_validate_save_cover_and_archive(tmp_path):
    from io import BytesIO

    from PIL import Image
    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.contrib.auth import get_user_model
    from django.test import override_settings
    from materials.models import Material

    client = Client(enforce_csrf_checks=True)
    user = get_user_model().objects.create_superuser(username="forms-editor")
    client.force_login(user)
    new = reverse("materials:create")
    assert client.get(new).status_code == 200
    data = dict(title="  Новая   лекция ", course=1, category="lecture",
                status="published", publication_year=2025, min_study_year=1)
    assert client.post(new, data).status_code == 403
    data["csrfmiddlewaretoken"] = client.cookies["csrftoken"].value
    before = Material.objects.count()
    for changes, error in [
        ({"title": ""}, "Обязательное поле"),
        ({"course": 3}, "завершённого курса"),
        ({"publication_year": 2099}, "будущего года"),
        ({"cover": SimpleUploadedFile("bad.png", b"invalid")}, "изображение"),
    ]:
        response = client.post(new, {**data, **changes})
        assert error in response.content.decode()
        assert Material.objects.count() == before

    stream = BytesIO()
    Image.new("RGB", (10, 10), "navy").save(stream, "PNG")
    with override_settings(MEDIA_ROOT=tmp_path):
        image = SimpleUploadedFile("cover.png", stream.getvalue(), "image/png")
        response = client.post(new, {**data, "cover": image})
        material = Material.objects.get(title="Новая лекция")
        assert response.status_code == 302 and material.cover.storage.exists(
            material.cover.name
        )
        assert material.cover.url in client.get(response.url).content.decode()
        edit = reverse("materials:edit", args=[material.pk])
        assert material.title in client.get(edit).content.decode()
        assert client.post(edit, {**data, "title": "Правка"}).status_code == 302
        material.refresh_from_db()
        assert material.title == "Правка" and material.cover
        archive = reverse("materials:archive", args=[material.pk])
        assert client.get(archive).status_code == 405
        assert client.post(archive, data).status_code == 302
        material.refresh_from_db()
        assert material.status == Material.Status.ARCHIVED
        assert client.get(reverse("materials:edit", args=[999])).status_code == 404
        missing = reverse("materials:archive", args=[999])
        assert client.post(missing, data).status_code == 404
        material.delete()


def test_invalid_filter_and_anonymous_writes():
    client = Client()
    response = client.get("/materials/", {"year": "abc", "student": "missing"})
    assert response.status_code == 200
    assert "errorlist" in response.content.decode()
    assert "Материалы не найдены" in response.content.decode()
    assert client.post("/materials/1/archive/").status_code == 302
