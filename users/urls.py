from django.contrib.auth import views as auth
from django.urls import path, reverse_lazy
from django.views.generic import TemplateView

from .views import ProfileView, SignupView


app_name = "users"

urlpatterns = [
    path("register/", SignupView.as_view(), name="register"),
    path("register-done/", TemplateView.as_view(
        template_name="users/status.html",
        extra_context={
            "title_page": "Регистрация завершена",
            "message": "Учётная запись создана. Теперь можно войти на портал.",
            "link_name": "users:login",
            "link_label": "Перейти ко входу",
        },
    ), name="register_done"),
    path("login/", auth.LoginView.as_view(
        template_name="users/login.html", redirect_authenticated_user=True,
    ), name="login"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("password-change/", auth.PasswordChangeView.as_view(
        template_name="users/form.html",
        extra_context={"submit_label": "Сменить пароль"},
        success_url=reverse_lazy("users:password_change_done"),
    ), name="password_change"),
    path("password-change/done/", auth.PasswordChangeDoneView.as_view(
        template_name="users/status.html",
        extra_context={
            "message": "Новый пароль сохранён.",
            "link_name": "users:profile",
            "link_label": "Вернуться в профиль",
        },
    ), name="password_change_done"),
    path("password-reset/", auth.PasswordResetView.as_view(
        template_name="users/form.html",
        extra_context={"submit_label": "Отправить ссылку"},
        email_template_name="users/password_reset_email.txt",
        subject_template_name="users/password_reset_subject.txt",
        success_url=reverse_lazy("users:password_reset_done"),
    ), name="password_reset"),
    path("password-reset/done/", auth.PasswordResetDoneView.as_view(
        template_name="users/status.html",
        extra_context={
            "message": "Если адрес связан с активной учётной записью, "
                       "на него отправлена ссылка для восстановления.",
        },
    ), name="password_reset_done"),
    path("reset/<uidb64>/<token>/", auth.PasswordResetConfirmView.as_view(
        template_name="users/password_reset_confirm.html",
        extra_context={"submit_label": "Сохранить пароль"},
        success_url=reverse_lazy("users:password_reset_complete"),
    ), name="password_reset_confirm"),
    path("reset/done/", auth.PasswordResetCompleteView.as_view(
        template_name="users/status.html",
        extra_context={
            "message": "Теперь можно войти с новым паролем.",
            "link_name": "users:login",
            "link_label": "Перейти ко входу",
        },
    ), name="password_reset_complete"),
]
