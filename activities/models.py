from django.conf import settings
from django.db import models
from core.guards import ClosedFiscalYearGuardMixin


class ActivityLog(ClosedFiscalYearGuardMixin, models.Model):
    class Category(models.TextChoices):
        TECHNICAL = 'TECHNICAL', 'فنی'
        FINANCIAL = 'FINANCIAL', 'مالی'

    agreement = models.ForeignKey(
        'agreements.Agreement',
        related_name='activities',
        on_delete=models.PROTECT,
        verbose_name='توافقنامه',
    )
    fiscal_year = models.ForeignKey(
        'core.FiscalYear',
        on_delete=models.PROTECT,
        verbose_name='سال مالی',
    )
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.TECHNICAL,
        verbose_name='حوزه فعالیت',
    )
    description = models.TextField(verbose_name='شرح فعالیت / پیگیری')
    needs_followup = models.BooleanField(default=False, verbose_name='نیاز به پیگیری بعدی')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        verbose_name='ثبت‌کننده',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='زمان ثبت')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'ثبت فعالیت'
        verbose_name_plural = 'دفتر فعالیت‌ها و پیگیری‌ها'

    def __str__(self):
        return f"{self.get_category_display()} - {self.agreement.file_code}"


class Notification(models.Model):
    class NotifType(models.TextChoices):
        REPORT_APPROVAL = 'REPORT_APPROVAL', 'تایید گزارش فنی'
        AGREEMENT_EXPIRING = 'AGREEMENT_EXPIRING', 'هشدار ۲ روز مانده به پایان توافقنامه'

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='notifications',
        on_delete=models.CASCADE,
        verbose_name='گیرنده',
    )
    agreement = models.ForeignKey(
        'agreements.Agreement',
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        verbose_name='توافقنامه',
    )
    technical_report = models.ForeignKey(
        'technical.TechnicalReport',
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        verbose_name='گزارش فنی',
    )
    notif_type = models.CharField(
        max_length=30,
        choices=NotifType.choices,
        verbose_name='نوع اعلان',
    )
    title = models.CharField(max_length=255, verbose_name='عنوان')
    message = models.TextField(verbose_name='متن پیام')
    target_date = models.DateField(null=True, blank=True, verbose_name='تاریخ هدف اعلان')
    is_read = models.BooleanField(default=False, verbose_name='خوانده‌شده')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='زمان ایجاد')

    class Meta:
        ordering = ['-created_at', '-id']
        verbose_name = 'اعلان'
        verbose_name_plural = 'اعلان‌ها'

    def __str__(self):
        return f"{self.title} -> {self.recipient.username}"
