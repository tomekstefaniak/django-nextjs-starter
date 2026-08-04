from django.contrib import admin
from unfold.admin import ModelAdmin

from oauth.models import SocialAccount


@admin.register(SocialAccount)
class SocialAccountAdmin(ModelAdmin):
    list_display = ("id", "user_id", "user", "provider", "uid", "email", "created_at")
    list_filter = ("provider",)
    search_fields = ("user__email", "uid")
