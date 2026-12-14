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


def test_account_registration_profile_and_password_change():
    from django.contrib.auth import get_user_model

    client = Client()
    password = "Notebook-glacier-7041"
    new_password = "Cardamom-blueprint-9327"
    register = reverse("users:register")
    profile = reverse("users:profile")
    data = {
        "username": "pr14-profile",
        "display_name": "  Анна   Иванова  ",
        "email": "ANNA@example.test",
        "password1": password,
        "password2": password,
    }
    assert client.get(profile).url.endswith(f"?next={profile}")
    invalid = client.post(register, {**data, "password2": "mismatch"})
    assert "password2" in invalid.context_data["form"].errors
    response = client.post(register, data)
    assert response.url == reverse("users:register_done")
    duplicate = client.post(register, {**data, "username": "pr14-duplicate"})
    assert "email" in duplicate.context_data["form"].errors

    login = reverse("users:login")
    assert client.post(login, {
        "username": data["username"], "password": password, "next": profile,
    }).url == profile
    assert "Анна Иванова" in client.get(profile).content.decode()
    assert client.post(profile, {
        "display_name": "Анна", "email": "anna2@example.test",
        "username": "renamed", "is_staff": True,
    }).url == profile
    user = get_user_model().objects.get(username=data["username"])
    assert user.display_name == "Анна" and user.email == "anna2@example.test"
    assert not user.is_staff

    assert client.post(reverse("users:password_change"), {
        "old_password": password,
        "new_password1": new_password,
        "new_password2": new_password,
    }).url == reverse("users:password_change_done")
    assert client.get(profile).status_code == 200
    logout = reverse("users:logout")
    assert client.get(logout).status_code == 405
    assert client.post(logout).url == reverse("homepage:index")
    assert client.get(profile).status_code == 302
    assert client.login(username=user.username, password=new_password)


def test_password_reset_writes_email_and_accepts_token_once(tmp_path):
    import re
    from email import policy
    from email.parser import BytesParser
    from urllib.parse import urlsplit

    from django.contrib.auth import get_user_model
    from django.test import override_settings

    user = get_user_model().objects.create_user(
        "pr14-reset", "reset@example.test", "Treeline-emerald-9352",
    )
    client = Client()
    reset = reverse("users:password_reset")
    with override_settings(EMAIL_FILE_PATH=tmp_path):
        unknown = client.post(reset, {"email": "unknown@example.test"})
        assert unknown.url == reverse("users:password_reset_done")
        assert not list(tmp_path.iterdir())
        response = client.post(reset, {"email": user.email})
    assert response.url == unknown.url
    mail_file, = tmp_path.iterdir()
    message = BytesParser(policy=policy.default).parsebytes(mail_file.read_bytes())
    assert message["To"] == user.email
    url = re.search(r"https?://\S+", message.get_payload(decode=True).decode())
    reset_link = urlsplit(url.group()).path
    form_url = client.get(reset_link).url
    password = "Museum-sunrise-5723"
    assert client.post(form_url, {
        "new_password1": password, "new_password2": password,
    }).url == reverse("users:password_reset_complete")
    assert not client.get(reset_link).context_data["validlink"]
    assert client.login(username=user.username, password=password)


def test_material_ownership_filters_and_manager_permissions(tmp_path):
    from io import BytesIO

    from PIL import Image
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group, Permission
    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.test import override_settings

    from materials.models import Material

    users = get_user_model().objects
    author = users.create_user("pr14-author")
    other = users.create_user("pr14-other")
    first = Client()
    second = Client()
    first.force_login(author)
    second.force_login(other)
    new = reverse("materials:create")
    mine = reverse("materials:mine")
    data = {
        "title": "Личный учебный материал", "course": 1, "category": "lecture",
        "publication_year": 2024, "status": "draft", "min_study_year": 1,
        "owner": other.pk,
    }
    assert Client().get(mine).status_code == 302
    assert Client().get(new).status_code == 302
    redirect_url = first.post(new, data).url
    material = Material.objects.get(title=data["title"])
    assert material.owner == author
    detail = reverse("materials:detail", args=[material.pk])
    edit = reverse("materials:edit", args=[material.pk])
    archive = reverse("materials:archive", args=[material.pk])
    try:
        assert redirect_url == detail
        assert first.get(detail).status_code == 200
        assert first.get(edit).status_code == 200
        assert data["title"] in first.get(mine, {"status": "draft"}).content.decode()
        filtered = second.get(mine, {"q": data["title"]})
        assert filtered.context_data["paginator"].count == 0
        for path in (detail, edit):
            assert second.get(path).status_code == 404
        assert second.post(edit, data).status_code == 404
        assert second.post(archive).status_code == 404
        assert Client().get(detail).status_code == 404
        assert data["title"] not in second.get("/courses/1/").content.decode()

        image = BytesIO()
        Image.new("RGB", (10, 10), "navy").save(image, "PNG")
        with override_settings(MEDIA_ROOT=tmp_path):
            cover = SimpleUploadedFile("draft.png", image.getvalue(), "image/png")
            assert first.post(edit, {**data, "cover": cover}).url == detail
            material.refresh_from_db()
            response = first.get(material.cover.url)
            assert b"".join(response.streaming_content) == image.getvalue()
            assert second.get(material.cover.url).status_code == 404
            assert Client().get(material.cover.url).status_code == 404

        group = Group.objects.get(name="Менеджеры материалов")
        other.groups.add(group)
        assert second.get(edit).status_code == 200
        assert "Менеджер материалов" in second.get("/").content.decode()
        other.groups.remove(group)
        assert second.get(edit).status_code == 404
        permission = Permission.objects.get(
            content_type__app_label="materials", codename="archive_any_material",
        )
        other.user_permissions.add(permission)
        assert second.post(archive).url == detail
        material.refresh_from_db()
        assert material.status == Material.Status.ARCHIVED and material.owner == author
        other.user_permissions.remove(permission)
        assert second.post(archive).status_code == 404

        assert first.post(edit, {**data, "status": "published"}).url == detail
        assert Client().get(detail).status_code == 200
        assert second.get(edit).status_code == 404
        assert first.post(archive).url == detail
    finally:
        material.delete()
