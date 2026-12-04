from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from simple_history.models import HistoricalRecords
from core.guards import ClosedFiscalYearGuardMixin


class Specialty(models.Model):
    name = models.CharField(max_length=100, unique=True, verbose_name='عنوان تخصص')

    class Meta:
        ordering = ['name']
        verbose_name = 'تخصص'
        verbose_name_plural = 'تخصص‌ها'

    def __str__(self):
        return self.name


class Engineer(models.Model):
    first_name = models.CharField(max_length=100, verbose_name='نام')
    last_name = models.CharField(max_length=100, verbose_name='نام خانوادگی')
    national_code = models.CharField(max_length=10, unique=True, verbose_name='کد ملی')
    photo = models.ImageField(
        upload_to='engineers/photos/',
        null=True,
        blank=True,
        verbose_name='تصویر',
    )
    mobile = models.CharField(max_length=20, blank=True, verbose_name='تلفن همراه')
    phone = models.CharField(max_length=20, blank=True, verbose_name='تلفن ثابت')
    email = models.EmailField(blank=True, verbose_name='ایمیل')
    primary_specialty = models.ForeignKey(
        Specialty,
        related_name='primary_engineers',
        on_delete=models.PROTECT,
        verbose_name='تخصص اصلی',
    )
    extra_specialties = models.ManyToManyField(
        Specialty,
        related_name='extra_engineers',
        blank=True,
        verbose_name='تخصص‌های فرعی',
    )
    bank_account_number = models.CharField(
        max_length=50,
        blank=True,
        verbose_name='شماره حساب بانکی',
    )
    sheba_number = models.CharField(max_length=30, blank=True, verbose_name='شماره شبا')
    is_active = models.BooleanField(default=True, verbose_name='فعال')

    class Meta:
        ordering = ['last_name', 'first_name']
        verbose_name = 'مهندس'
        verbose_name_plural = 'مهندسان'

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def __str__(self):
        return f"{self.full_name} ({self.primary_specialty.name})"


class EngineerDocument(models.Model):
    engineer = models.ForeignKey(
        Engineer,
        related_name='documents',
        on_delete=models.PROTECT,
        verbose_name='مهندس',
    )
    title = models.CharField(max_length=150, verbose_name='عنوان مدرک')
    file = models.FileField(upload_to='engineers/docs/', verbose_name='فایل مدرک')
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name='تاریخ بارگذاری')

    class Meta:
        ordering = ['-uploaded_at']
        verbose_name = 'مدرک مهندس'
        verbose_name_plural = 'مدارک مهندسان'

    def __str__(self):
        return f"{self.title} - {self.engineer.full_name}"


class EngineerContract(ClosedFiscalYearGuardMixin, models.Model):
    class InsuranceResponsibility(models.TextChoices):
        EMPLOYER = 'EMPLOYER', 'کارفرما'
        CONSULTANT = 'CONSULTANT', 'مشاور'

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'فعال'
        FINISHED = 'FINISHED', 'خاتمه‌یافته'
        TERMINATED = 'TERMINATED', 'فسخ‌شده'

    agreement = models.ForeignKey(
        'agreements.Agreement',
        related_name='engineer_contracts',
        on_delete=models.PROTECT,
        verbose_name='توافقنامه / پروژه',
    )
    engineer = models.ForeignKey(
        Engineer,
        related_name='contracts',
        on_delete=models.PROTECT,
        verbose_name='مهندس',
    )
    fiscal_year = models.ForeignKey(
        'core.FiscalYear',
        on_delete=models.PROTECT,
        verbose_name='سال مالی',
    )
    contract_number = models.CharField(max_length=100, verbose_name='شماره قرارداد')
    title = models.CharField(max_length=200, verbose_name='موضوع فعالیت')
    contract_amount = models.BigIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='مبلغ قرارداد (ریال)',
    )
    contract_date = models.DateField(verbose_name='تاریخ قرارداد')
    start_date = models.DateField(verbose_name='تاریخ شروع')
    end_date = models.DateField(verbose_name='تاریخ پایان')
    insurance_responsibility = models.CharField(
        max_length=20,
        choices=InsuranceResponsibility.choices,
        default=InsuranceResponsibility.CONSULTANT,
        verbose_name='مسئولیت بیمه',
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
        verbose_name='وضعیت قرارداد',
    )
    history = HistoricalRecords()

    class Meta:
        ordering = ['-contract_date', '-id']
        verbose_name = 'قرارداد مهندس'
        verbose_name_plural = 'قراردادهای مهندسان'

    def get_approved_progress(self, fiscal_year=None):
        qs = self.progress_records.filter(
            technical_report__has_progress=True,
            technical_report__approval_status='APPROVED',
        )
        if fiscal_year is not None:
            qs = qs.filter(technical_report__fiscal_year__year__lte=fiscal_year.year)
        latest = qs.order_by(
            '-technical_report__fiscal_year__year',
            '-technical_report__report_date',
            '-technical_report__id',
        ).first()
        if latest:
            return latest.progress_total
        return Decimal('0.00')

    def __str__(self):
        return f"{self.contract_number} - {self.engineer.full_name} ({self.agreement.file_code})"
