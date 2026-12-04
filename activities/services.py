from datetime import timedelta
from django.utils import timezone
from accounts.models import User
from agreements.models import Agreement
from activities.models import Notification
from core.utils import to_jalali_str


def check_expiring_agreements(days_ahead=2):
    """
    Create unique notifications for FINANCIAL and ADMIN users for all IN_PROGRESS
    agreements whose effective_end_date is within `days_ahead` days (including today..+2 days).
    """
    today = timezone.localdate()
    target_limit = today + timedelta(days=days_ahead)
    recipients = list(User.objects.filter(role__in=[User.Role.FINANCIAL, User.Role.ADMIN], is_active=True))
    if not recipients:
        return 0

    created_count = 0
    agreements = Agreement.objects.filter(status=Agreement.Status.IN_PROGRESS).select_related('employer')
    for agreement in agreements:
        eff_end = agreement.effective_end_date
        if today <= eff_end <= target_limit:
            days_left = (eff_end - today).days
            end_jalali = to_jalali_str(eff_end)
            title = f"هشدار انقضای توافقنامه: {agreement.title}"
            message = (
                f"توافقنامه «{agreement.title}» با کارفرما «{agreement.employer.name}» "
                f"(شماره توافقنامه: {agreement.agreement_number}) دارای تاریخ پایان موثر "
                f"{end_jalali} ({days_left} روز مانده به پایان) است و هنوز تکمیل نشده است."
            )
            for user in recipients:
                exists = Notification.objects.filter(
                    recipient=user,
                    agreement=agreement,
                    notif_type=Notification.NotifType.AGREEMENT_EXPIRING,
                    target_date=eff_end,
                ).exists()
                if not exists:
                    Notification.objects.create(
                        recipient=user,
                        agreement=agreement,
                        notif_type=Notification.NotifType.AGREEMENT_EXPIRING,
                        target_date=eff_end,
                        title=title,
                        message=message,
                    )
                    created_count += 1
    return created_count
