from decimal import Decimal
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from simple_history.models import HistoricalRecords
from core.guards import ClosedFiscalYearGuardMixin


class TechnicalReport(ClosedFiscalYearGuardMixin, models.Model):
    class ApprovalStatus(models.TextChoices):
        NOT_REQUIRED = 'NOT_REQUIRED', 'گزارش عادی (بدون نیاز به تایید)'
        PENDING = 'PENDING', 'منتظر تایید مدیر آتلیه'
        APPROVED = 'APPROVED', 'تاییدشده'
        REJECTED = 'REJECTED', 'تاییدنشده'

    agreement = models.ForeignKey(
        'agreements.Agreement',
        related_name='technical_reports',
        on_delete=models.PROTECT,
        verbose_name='توافقنامه',
    )
    fiscal_year = models.ForeignKey(
        'core.FiscalYear',
        on_delete=models.PROTECT,
        verbose_name='سال مالی',
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='created_reports',
        on_delete=models.PROTECT,
        verbose_name='ثبت‌کننده',
    )
    title = models.CharField(max_length=255, verbose_name='عنوان گزارش')
    description = models.TextField(verbose_name='شرح گزارش')
    report_date = models.DateField(verbose_name='تاریخ گزارش')
    attachment = models.FileField(
        upload_to='technical/reports/',
        null=True,
        blank=True,
        verbose_name='فایل پیوست',
    )
    has_progress = models.BooleanField(
        default=False,
        verbose_name='شامل درصد پیشرفت است',
    )
    project_progress_total = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('100.00'))],
        verbose_name='درصد پیشرفت کل طرح (تجمعی)',
    )
    approval_status = models.CharField(
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.NOT_REQUIRED,
        verbose_name='وضعیت تایید',
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name='reviewed_reports',
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        verbose_name='بررسی‌کننده',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name='زمان بررسی')
    review_note = models.TextField(blank=True, verbose_name='یادداشت مدیر آتلیه')
    created_at = models.DateTimeField(auto_now_add=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ['-report_date', '-id']
        verbose_name = 'گزارش فنی'
        verbose_name_plural = 'گزارش‌های فنی'
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(project_progress_total__isnull=True)
                    | (Q(project_progress_total__gte=0) & Q(project_progress_total__lte=100))
                ),
                name='tech_report_progress_range',
            ),
        ]

    def __str__(self):
        return f"{self.title} ({self.agreement.file_code})"


class ReportEngineerProgress(models.Model):
    technical_report = models.ForeignKey(
        TechnicalReport,
        related_name='engineer_progresses',
        on_delete=models.CASCADE,
        verbose_name='گزارش فنی',
    )
    engineer_contract = models.ForeignKey(
        'engineers.EngineerContract',
        related_name='progress_records',
        on_delete=models.PROTECT,
        verbose_name='قرارداد مهندس',
    )
    progress_total = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('100.00'))],
        verbose_name='درصد پیشرفت تجمعی مهندس',
    )

    class Meta:
        verbose_name = 'پیشرفت مهندس در گزارش'
        verbose_name_plural = 'پیشرفت مهندسان در گزارش‌ها'
        constraints = [
            models.UniqueConstraint(
                fields=['technical_report', 'engineer_contract'],
                name='unique_report_engineer_contract',
            ),
            models.CheckConstraint(
                condition=Q(progress_total__gte=0) & Q(progress_total__lte=100),
                name='eng_progress_range',
            ),
        ]

    def __str__(self):
        return f"{self.engineer_contract.engineer.full_name}: {self.progress_total}%"
