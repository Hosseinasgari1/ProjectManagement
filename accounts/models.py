from django.contrib.auth.models import AbstractUser
from django.db import models

from accounts.permissions import ALL_PERMISSION_CODES


class AppPermission(models.Model):
    code = models.CharField(max_length=100, unique=True, verbose_name='کد دسترسی')
    module = models.CharField(max_length=50, db_index=True, verbose_name='ماژول')
    module_label = models.CharField(max_length=120, verbose_name='نام ماژول')
    action = models.CharField(max_length=50, verbose_name='نوع عملیات')
    action_label = models.CharField(max_length=80, verbose_name='عنوان عملیات')
    name = models.CharField(max_length=200, verbose_name='شرح دسترسی')
    sort_order = models.PositiveIntegerField(default=0, verbose_name='ترتیب')

    class Meta:
        ordering = ['sort_order', 'id']
        verbose_name = 'دسترسی سامانه'
        verbose_name_plural = 'دسترسی‌های سامانه'

    def __str__(self):
        return f"{self.module_label} - {self.action_label} ({self.code})"


class Role(models.Model):
    code = models.CharField(max_length=50, unique=True, verbose_name='کد یکتای نقش')
    name = models.CharField(max_length=120, unique=True, verbose_name='عنوان نقش')
    description = models.TextField(blank=True, verbose_name='توضیحات')
    is_system = models.BooleanField(default=False, verbose_name='نقش سیستمی')
    is_full_access = models.BooleanField(
        default=False,
        verbose_name='دسترسی کامل به تمام بخش‌ها (سوپرادمین)',
    )
    permissions = models.ManyToManyField(
        AppPermission,
        blank=True,
        related_name='roles',
        verbose_name='دسترسی‌ها',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاریخ ایجاد')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='آخرین ویرایش')

    class Meta:
        ordering = ['-is_system', 'id']
        verbose_name = 'نقش کاربری'
        verbose_name_plural = 'نقش‌های کاربری'

    def has_perm_code(self, code: str) -> bool:
        if self.is_full_access:
            return True
        return self.permissions.filter(code=code).exists()

    def get_perm_codes(self) -> set[str]:
        if self.is_full_access:
            return set(ALL_PERMISSION_CODES)
        return set(self.permissions.values_list('code', flat=True))

    def __str__(self):
        return self.name


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'ادمین'
        SECRETARIAT = 'SECRETARIAT', 'دبیرخانه'
        TECHNICAL = 'TECHNICAL', 'واحد فنی'
        ATELIER_MANAGER = 'ATELIER_MANAGER', 'مدیر آتلیه'
        FINANCIAL = 'FINANCIAL', 'واحد مالی'

    role = models.CharField(
        max_length=50,
        default=Role.ADMIN,
        blank=True,
        verbose_name='کد نقش اصلی',
    )
    roles = models.ManyToManyField(
        'accounts.Role',
        blank=True,
        related_name='users',
        verbose_name='نقش‌های کاربری',
    )
    allowed_fiscal_years = models.ManyToManyField(
        'core.FiscalYear',
        blank=True,
        related_name='allowed_users',
        verbose_name='سال‌های مالی مجاز',
    )

    class Meta:
        verbose_name = 'کاربر'
        verbose_name_plural = 'کاربران'

    def get_active_roles(self):
        if not self.pk:
            return []
        assigned = list(self.roles.prefetch_related('permissions').all())
        if assigned:
            return assigned
        if self.role:
            fallback = Role.objects.filter(code=self.role).prefetch_related('permissions').first()
            if fallback:
                return [fallback]
        return []

    def get_perm_codes(self) -> set[str]:
        if not self.is_active:
            return set()
        if hasattr(self, '_cached_perm_codes') and self._cached_perm_codes is not None:
            return self._cached_perm_codes

        active_roles = self.get_active_roles()
        codes: set[str] = set()
        if any(r.is_full_access for r in active_roles):
            codes = set(ALL_PERMISSION_CODES)
        elif active_roles:
            for r in active_roles:
                codes.update(p.code for p in r.permissions.all())
        elif self.is_superuser:
            codes = set(ALL_PERMISSION_CODES)

        # Safety net: superusers always retain access to role/user management so they cannot lock themselves out
        if self.is_superuser:
            codes.update({'role.view', 'role.update', 'user.view', 'user.update'})

        self._cached_perm_codes = codes
        return codes

    def clear_perm_cache(self):
        self._cached_perm_codes = None

    def has_perm_code(self, code: str) -> bool:
        return code in self.get_perm_codes()

    def has_any_perm_code(self, *codes: str) -> bool:
        user_codes = self.get_perm_codes()
        return any(c in user_codes for c in codes)

    def sync_primary_role(self):
        if not self.pk:
            return
        first_role = self.roles.order_by('id').first()
        if first_role and self.role != first_role.code:
            self.role = first_role.code
            self.save(update_fields=['role'])

    def get_role_display(self):
        if self.pk:
            assigned = list(self.roles.all())
            if assigned:
                return '، '.join(r.name for r in assigned)
            if self.role:
                r = Role.objects.filter(code=self.role).first()
                if r:
                    return r.name
        return dict(self.Role.choices).get(self.role, self.role or 'بدون نقش')

    def can_access_fiscal_year(self, fiscal_year):
        if not self.allowed_fiscal_years.exists():
            return True
        return self.allowed_fiscal_years.filter(pk=fiscal_year.pk).exists()

    def get_full_name_or_username(self):
        full = self.get_full_name().strip()
        return full if full else self.username

    def __str__(self):
        return f"{self.get_full_name_or_username()} ({self.get_role_display()})"
