from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q
from simple_history.models import HistoricalRecords
from core.guards import ClosedFiscalYearGuardMixin


class Agreement(ClosedFiscalYearGuardMixin, models.Model):
    class DurationUnit(models.TextChoices):
        DAY = 'DAY', 'روز'
        MONTH = 'MONTH', 'ماه'
        YEAR = 'YEAR', 'سال'

    class InsuranceResponsibility(models.TextChoices):
        EMPLOYER = 'EMPLOYER', 'کارفرما'
        CONSULTANT = 'CONSULTANT', 'مشاور'

    class Status(models.TextChoices):
        IN_PROGRESS = 'IN_PROGRESS', 'در حال اجرا'
        COMPLETED = 'COMPLETED', 'تکمیل‌شده'

    file_code = models.CharField(
        max_length=30,
        unique=True,
        blank=True,
        verbose_name='کد پرونده',
    )
    fiscal_year = models.ForeignKey(
        'core.FiscalYear',
        on_delete=models.PROTECT,
        related_name='agreements',
        verbose_name='سال مالی ثبت',
    )
    title = models.CharField(max_length=255, verbose_name='نام توافقنامه')
    agreement_number = models.CharField(max_length=100, verbose_name='شماره توافقنامه')
    agreement_date = models.DateField(verbose_name='تاریخ توافقنامه')
    employer = models.ForeignKey(
        'core.Employer',
        on_delete=models.PROTECT,
        related_name='agreements',
        verbose_name='کارفرما / شهرداری',
    )
    county = models.ForeignKey(
        'core.County',
        on_delete=models.PROTECT,
        related_name='agreements',
        verbose_name='شهرستان',
    )
    subject = models.CharField(max_length=255, verbose_name='موضوع توافقنامه')
    initial_amount = models.BigIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='مبلغ کل اولیه (ریال)',
    )
    duration = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='مدت توافقنامه',
    )
    duration_unit = models.CharField(
        max_length=10,
        choices=DurationUnit.choices,
        default=DurationUnit.MONTH,
        verbose_name='واحد مدت',
    )
    start_date = models.DateField(verbose_name='تاریخ شروع')
    end_date = models.DateField(verbose_name='تاریخ پایان')
    secretariat_reg_number = models.CharField(
        max_length=100,
        verbose_name='شماره ثبت دبیرخانه',
    )
    secretariat_delivery_date = models.DateField(verbose_name='تاریخ تحویل به دبیرخانه')
    insurance_responsibility = models.CharField(
        max_length=20,
        choices=InsuranceResponsibility.choices,
        default=InsuranceResponsibility.EMPLOYER,
        verbose_name='مسئولیت بیمه',
    )
    main_file = models.FileField(
        upload_to='agreements/main/',
        verbose_name='فایل اسکن توافقنامه',
    )
    description = models.TextField(blank=True, verbose_name='توضیحات')
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
        verbose_name='وضعیت',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ['-id']
        verbose_name = 'توافقنامه'
        verbose_name_plural = 'توافقنامه‌ها'
        constraints = [
            models.UniqueConstraint(
                fields=['agreement_number', 'employer'],
                name='unique_agreement_per_employer',
            ),
            models.CheckConstraint(
                condition=Q(end_date__gte=F('start_date')),
                name='agreement_end_gte_start',
            ),
            models.CheckConstraint(
                condition=Q(initial_amount__gt=0),
                name='agreement_positive_amount',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.file_code:
            year_val = self.fiscal_year.year
            prefix = f"PR-{year_val}-"
            existing_codes = (
                Agreement.objects.filter(file_code__startswith=prefix)
                .values_list('file_code', flat=True)
            )
            max_seq = 0
            for code in existing_codes:
                try:
                    seq = int(code.split('-')[-1])
                    if seq > max_seq:
                        max_seq = seq
                except (ValueError, IndexError):
                    continue
            self.file_code = f"{prefix}{max_seq + 1:03d}"
        super().save(*args, **kwargs)

    @property
    def latest_addendum(self):
        return self.addendums.order_by('-addendum_date', '-id').first()

    @property
    def effective_amount(self):
        latest = self.latest_addendum
        return latest.new_total_amount if latest else self.initial_amount

    @property
    def effective_end_date(self):
        latest = self.latest_addendum
        return latest.new_end_date if latest else self.end_date

    def get_effective_amount_up_to(self, fiscal_year=None):
        qs = self.addendums.all()
        if fiscal_year is not None:
            qs = qs.filter(fiscal_year__year__lte=fiscal_year.year)
        latest = qs.order_by('-addendum_date', '-id').first()
        return latest.new_total_amount if latest else self.initial_amount

    def get_approved_progress(self, fiscal_year=None):
        qs = self.technical_reports.filter(
            has_progress=True,
            approval_status='APPROVED',
            project_progress_total__isnull=False,
        )
        if fiscal_year is not None:
            qs = qs.filter(fiscal_year__year__lte=fiscal_year.year)
        latest = qs.order_by('-fiscal_year__year', '-report_date', '-id').first()
        if latest and latest.project_progress_total is not None:
            return latest.project_progress_total
        return Decimal('0.00')

    def __str__(self):
        return f"{self.file_code} - {self.title}"


class AgreementAddendum(ClosedFiscalYearGuardMixin, models.Model):
    agreement = models.ForeignKey(
        Agreement,
        related_name='addendums',
        on_delete=models.PROTECT,
        verbose_name='توافقنامه',
    )
    fiscal_year = models.ForeignKey(
        'core.FiscalYear',
        on_delete=models.PROTECT,
        verbose_name='سال مالی',
    )
    addendum_number = models.CharField(max_length=100, verbose_name='شماره الحاقیه')
    addendum_date = models.DateField(verbose_name='تاریخ الحاقیه')
    previous_amount = models.BigIntegerField(verbose_name='مبلغ قبلی (ریال)')
    new_total_amount = models.BigIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='مبلغ کل جدید (ریال)',
    )
    previous_end_date = models.DateField(verbose_name='تاریخ پایان قبلی')
    new_duration = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='مدت جدید',
    )
    new_end_date = models.DateField(verbose_name='تاریخ پایان جدید')
    file = models.FileField(upload_to='agreements/addendums/', verbose_name='فایل الحاقیه')
    description = models.TextField(blank=True, verbose_name='توضیحات')
    created_at = models.DateTimeField(auto_now_add=True)
    history = HistoricalRecords()

    class Meta:
        ordering = ['addendum_date', 'id']
        verbose_name = 'الحاقیه توافقنامه'
        verbose_name_plural = 'الحاقیه‌های توافقنامه'

    def __str__(self):
        return f"الحاقیه {self.addendum_number} ({self.agreement.file_code})"


class ProjectDocument(models.Model):
    class Category(models.TextChoices):
        AGREEMENT = 'AGREEMENT', 'توافقنامه'
        TECHNICAL = 'TECHNICAL', 'فنی'
        FINANCIAL = 'FINANCIAL', 'مالی'
        OTHER = 'OTHER', 'سایر'

    agreement = models.ForeignKey(
        Agreement,
        related_name='documents',
        on_delete=models.PROTECT,
        verbose_name='توافقنامه',
    )
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.OTHER,
        verbose_name='دسته‌بندی',
    )
    title = models.CharField(max_length=200, verbose_name='عنوان سند')
    file = models.FileField(upload_to='agreements/docs/', verbose_name='فایل')
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        verbose_name='بارگذاری‌کننده',
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاریخ بارگذاری')

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'سند پرونده پروژه'
        verbose_name_plural = 'اسناد پرونده پروژه'

    def __str__(self):
        return f"{self.title} ({self.agreement.file_code})"
