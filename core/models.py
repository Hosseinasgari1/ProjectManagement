from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from simple_history.models import HistoricalRecords


class FiscalYear(models.Model):
    year = models.PositiveIntegerField(unique=True, verbose_name='سال مالی')
    start_date = models.DateField(verbose_name='تاریخ شروع')
    end_date = models.DateField(verbose_name='تاریخ پایان')
    is_closed = models.BooleanField(default=False, verbose_name='بسته شده')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='زمان بستن')
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='closed_fiscal_years',
        verbose_name='بسته شده توسط',
    )
    history = HistoricalRecords()

    class Meta:
        ordering = ['-year']
        verbose_name = 'سال مالی'
        verbose_name_plural = 'سال‌های مالی'

    def __str__(self):
        status = 'بسته' if self.is_closed else 'باز'
        return f"سال مالی {self.year} ({status})"


class County(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name='نام شهرستان')
    map_code = models.CharField(max_length=50, unique=True, verbose_name='کد نقشه')

    class Meta:
        ordering = ['name']
        verbose_name = 'شهرستان'
        verbose_name_plural = 'شهرستان‌ها'

    def __str__(self):
        return self.name


class Employer(models.Model):
    name = models.CharField(max_length=200, verbose_name='نام کارفرما / شهرداری')
    county = models.ForeignKey(
        County,
        on_delete=models.PROTECT,
        related_name='employers',
        verbose_name='شهرستان',
    )
    is_active = models.BooleanField(default=True, verbose_name='فعال')

    class Meta:
        ordering = ['name']
        verbose_name = 'کارفرما'
        verbose_name_plural = 'کارفرمایان'

    def __str__(self):
        return f"{self.name} ({self.county.name})"


class SystemSetting(models.Model):
    vat_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('10.00'),
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('100.00'))],
        verbose_name='نرخ مالیات بر ارزش افزوده (درصد)',
    )

    class Meta:
        verbose_name = 'تنظیمات پایه'
        verbose_name_plural = 'تنظیمات پایه'

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1, defaults={'vat_rate': Decimal('10.00')})
        return obj

    def __str__(self):
        return f"تنظیمات پایه (مالیات: {self.vat_rate}%)"
