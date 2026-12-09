from django.contrib import admin  # noqa: F401

# --- accounts ---
from django.contrib import admin

from app.models.accounts import ConsentGrant, User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("phone", "full_name", "role", "plan", "is_active", "date_joined")
    list_filter = ("role", "plan", "is_demo")
    search_fields = ("phone", "full_name")
    exclude = ("password", "totp_secret")


admin.site.register(ConsentGrant)

# --- core ---
from django.contrib import admin

from app.models.core import AccessLog, AuditLog, Holiday


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("at", "actor", "actor_role", "action", "object_type", "object_id", "summary")
    list_filter = ("action", "actor_role")
    search_fields = ("summary", "object_id")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(AccessLog)
admin.site.register(Holiday)
