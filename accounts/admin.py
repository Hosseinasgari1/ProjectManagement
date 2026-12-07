from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from accounts.models import AppPermission, Role, User


@admin.register(AppPermission)
class AppPermissionAdmin(admin.ModelAdmin):
    list_display = ('code', 'module_label', 'action_label', 'name')
    list_filter = ('module_label', 'action_label')
    search_fields = ('code', 'name', 'module_label')


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'is_system', 'is_full_access')
    filter_horizontal = ('permissions',)
    search_fields = ('name', 'code')


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'first_name', 'last_name', 'role', 'is_active', 'is_staff')
    filter_horizontal = ('roles', 'allowed_fiscal_years', 'groups', 'user_permissions')
    fieldsets = BaseUserAdmin.fieldsets + (
        ('نقش‌ها و سال‌های مالی', {'fields': ('role', 'roles', 'allowed_fiscal_years')}),
    )
