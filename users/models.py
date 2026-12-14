from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    display_name = models.CharField("имя для отображения", max_length=150, blank=True)

    class Meta(AbstractUser.Meta):
        db_table = "auth_user"

    def get_display_name(self):
        return self.display_name or self.get_full_name() or self.username
