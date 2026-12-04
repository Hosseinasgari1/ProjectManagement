from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', 'ادمین'
        SECRETARIAT = 'SECRETARIAT', 'دبیرخانه'
        TECHNICAL = 'TECHNICAL', 'واحد فنی'
        ATELIER_MANAGER = 'ATELIER_MANAGER', 'مدیر آتلیه'
        FINANCIAL = 'FINANCIAL', 'واحد مالی'

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.ADMIN,
        verbose_name='نقش کاربری',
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

    def can_access_fiscal_year(self, fiscal_year):
        if self.role == self.Role.ADMIN and not self.allowed_fiscal_years.exists():
            return True
        if not self.allowed_fiscal_years.exists():
            return True
        return self.allowed_fiscal_years.filter(pk=fiscal_year.pk).exists()

    def get_full_name_or_username(self):
        full = self.get_full_name().strip()
        return full if full else self.username

    def __str__(self):
        return f"{self.get_full_name_or_username()} ({self.get_role_display()})"
