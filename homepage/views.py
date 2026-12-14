"""Представления главной и служебных страниц."""

from django.shortcuts import render
from django.views.generic import TemplateView

from learning_portal.mixins import DataMixin


class HomeView(DataMixin, TemplateView):
    template_name = "homepage/index.html"
    title_page = "Система учёта учебных материалов"


def page_not_found(request, exception):
    return render(request, "homepage/404.html", status=404)
