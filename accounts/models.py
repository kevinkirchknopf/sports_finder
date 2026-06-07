from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):


    bio = models.TextField(blank=True)
    profile_pic = models.ImageField(upload_to="avatars/%Y/%m/", blank=True, null=True)
    location = models.CharField(max_length=100, blank=True)

    def __str__(self):
        return self.username

    def get_display_name(self):
        return self.get_full_name() or self.username
