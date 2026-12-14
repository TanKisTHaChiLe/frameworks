from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, UpdateView

from learning_portal.mixins import DataMixin

from .forms import ProfileForm, SignupForm


class SignupView(DataMixin, CreateView):
    template_name = "users/form.html"
    title_page = "Регистрация"
    extra_context = {"submit_label": "Создать учётную запись"}
    form_class = SignupForm
    success_url = reverse_lazy("users:register_done")


class ProfileView(LoginRequiredMixin, DataMixin, UpdateView):
    template_name = "users/profile.html"
    title_page = "Мой профиль"
    form_class = ProfileForm
    success_url = reverse_lazy("users:profile")

    def get_object(self, queryset=None):
        return self.request.user
