from django.core.exceptions import ValidationError


class ClosedFiscalYearGuardMixin:
    """
    Prevent creating, modifying, or deleting records belonging to a closed FiscalYear,
    even when the active session fiscal year is open.
    """

    def _check_fiscal_year_open(self, allow_status_completion=False):
        if allow_status_completion:
            return
        if self.pk is not None:
            orig_closed = (
                self.__class__.objects.filter(pk=self.pk)
                .values_list('fiscal_year__is_closed', flat=True)
                .first()
            )
            if orig_closed:
                raise ValidationError('این سال مالی بسته شده و فقط قابل مشاهده است.')
        if getattr(self, 'fiscal_year_id', None) and self.fiscal_year.is_closed:
            raise ValidationError('این سال مالی بسته شده و فقط قابل مشاهده است.')

    def save(self, *args, **kwargs):
        allow_status = getattr(self, '_allow_status_completion', False)
        self._check_fiscal_year_open(allow_status_completion=allow_status)
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        self._check_fiscal_year_open(allow_status_completion=False)
        return super().delete(*args, **kwargs)
