from django.core.management.base import BaseCommand
from activities.services import check_expiring_agreements


class Command(BaseCommand):
    help = 'بررسی توافقنامه‌های در حال اجرا که ۲ روز یا کمتر تا تاریخ پایان موثر آن‌ها باقی مانده است.'

    def handle(self, *args, **options):
        created = check_expiring_agreements(days_ahead=2)
        self.stdout.write(self.style.SUCCESS(f'{created} اعلان هشدار انقضا ایجاد شد.'))
