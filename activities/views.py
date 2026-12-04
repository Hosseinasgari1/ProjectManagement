from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from activities.models import Notification
from activities.services import check_expiring_agreements


@login_required
def notification_list(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'mark_all_read':
            Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
            messages.success(request, 'همه اعلان‌ها به عنوان خوانده‌شده علامت‌گذاری شدند.')
        elif action == 'mark_read':
            notif = get_object_or_404(Notification, pk=request.POST.get('notif_id'), recipient=request.user)
            notif.is_read = True
            notif.save()
        elif action == 'check_expiring':
            created = check_expiring_agreements(days_ahead=2)
            messages.info(request, f'بررسی توافقنامه‌های در آستانه انقضا انجام شد ({created} اعلان جدید).')
        return redirect('/notifications/')

    notifications = Notification.objects.filter(recipient=request.user).select_related(
        'agreement', 'agreement__employer', 'technical_report'
    )
    return render(request, 'activities/notifications.html', {'notifications': notifications})
