from django.core.validators import MinValueValidator
from django.db import models
from simple_history.models import HistoricalRecords
from core.guards import ClosedFiscalYearGuardMixin


class EmployerInvoice(ClosedFiscalYearGuardMixin, models.Model):
    agreement = models.ForeignKey(
        'agreements.Agreement',
        related_name='employer_invoices',
        on_delete=models.PROTECT,
        verbose_name='توافقنامه',
    )
    fiscal_year = models.ForeignKey(
        'core.FiscalYear',
        on_delete=models.PROTECT,
        verbose_name='سال مالی',
    )
    invoice_number = models.CharField(max_length=100, verbose_name='شماره صورت‌وضعیت / درخواست')
    invoice_date = models.DateField(verbose_name='تاریخ درخواست')
    requested_amount = models.BigIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='مبلغ درخواستی (ریال)',
    )
    deductions = models.BigIntegerField(
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='کسورات (ریال)',
    )
    description = models.TextField(blank=True, verbose_name='توضیحات')
    history = HistoricalRecords()

    class Meta:
        ordering = ['-invoice_date', '-id']
        verbose_name = 'درخواست وجه کارفرما'
        verbose_name_plural = 'درخواست‌های وجه کارفرما'

    def __str__(self):
        return f"{self.invoice_number} - {self.agreement.file_code}"


class EmployerReceipt(ClosedFiscalYearGuardMixin, models.Model):
    agreement = models.ForeignKey(
        'agreements.Agreement',
        related_name='employer_receipts',
        on_delete=models.PROTECT,
        verbose_name='توافقنامه',
    )
    fiscal_year = models.ForeignKey(
        'core.FiscalYear',
        on_delete=models.PROTECT,
        verbose_name='سال مالی',
    )
    invoice = models.ForeignKey(
        EmployerInvoice,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='receipts',
        verbose_name='صورت‌وضعیت مرتبط',
    )
    received_amount = models.BigIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='مبلغ دریافتی (ریال)',
    )
    receipt_date = models.DateField(verbose_name='تاریخ دریافت')
    deductions = models.BigIntegerField(
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='کسورات (ریال)',
    )
    reference_number = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='شماره سند / مرجع بانکی',
    )
    description = models.TextField(blank=True, verbose_name='توضیحات')
    history = HistoricalRecords()

    class Meta:
        ordering = ['-receipt_date', '-id']
        verbose_name = 'دریافتی از کارفرما'
        verbose_name_plural = 'دریافتی‌های از کارفرما'

    def __str__(self):
        return f"دریافتی {self.received_amount:,} ریال ({self.agreement.file_code})"


class EngineerPayment(ClosedFiscalYearGuardMixin, models.Model):
    engineer_contract = models.ForeignKey(
        'engineers.EngineerContract',
        related_name='payments',
        on_delete=models.PROTECT,
        verbose_name='قرارداد مهندس',
    )
    fiscal_year = models.ForeignKey(
        'core.FiscalYear',
        on_delete=models.PROTECT,
        verbose_name='سال مالی',
    )
    paid_amount = models.BigIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='مبلغ پرداختی (ریال)',
    )
    payment_date = models.DateField(verbose_name='تاریخ پرداخت')
    deductions = models.BigIntegerField(
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name='کسورات (ریال)',
    )
    reference_number = models.CharField(
        max_length=100,
        blank=True,
        verbose_name='شماره فیش / مرجع',
    )
    description = models.TextField(blank=True, verbose_name='توضیحات')
    history = HistoricalRecords()

    class Meta:
        ordering = ['-payment_date', '-id']
        verbose_name = 'پرداختی به مهندس'
        verbose_name_plural = 'پرداختی‌های به مهندسان'

    def __str__(self):
        return f"پرداخت {self.paid_amount:,} ریال به {self.engineer_contract.engineer.full_name}"
