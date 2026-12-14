from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class ProfileFieldsMixin:
    def clean_display_name(self):
        name = " ".join(self.cleaned_data["display_name"].split())
        if not name:
            raise forms.ValidationError("Введите имя для отображения.")
        return name

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        existing = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if existing.exists():
            raise forms.ValidationError("Этот адрес уже связан с учётной записью.")
        return email


class SignupForm(ProfileFieldsMixin, UserCreationForm):
    display_name = forms.CharField(label="Имя для отображения", max_length=150)
    email = forms.EmailField(label="Электронная почта")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "display_name", "email")


class ProfileForm(ProfileFieldsMixin, forms.ModelForm):
    display_name = forms.CharField(label="Имя для отображения", max_length=150)
    email = forms.EmailField(label="Электронная почта")

    class Meta:
        model = User
        fields = ("display_name", "email")
