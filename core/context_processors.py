from accounts.models import User
from core.models import FiscalYear
from activities.models import Notification


def global_context(request):
    ctx = {
        'active_fiscal_year': getattr(request, 'active_fiscal_year', None),
        'all_fiscal_years': FiscalYear.objects.all(),
        'demo_users': [],
        'unread_notifications_count': 0,
        'recent_notifications': [],
    }
    if request.user.is_authenticated:
        demo_usernames = ['admin_user', 'secretariat_user', 'tech_user', 'atelier_user', 'finance_user']
        users = User.objects.filter(username__in=demo_usernames)
        order = {u: i for i, u in enumerate(demo_usernames)}
        ctx['demo_users'] = sorted(users, key=lambda u: order.get(u.username, 99))

        notifs = Notification.objects.filter(recipient=request.user).select_related('agreement', 'technical_report')
        ctx['unread_notifications_count'] = notifs.filter(is_read=False).count()
        ctx['recent_notifications'] = list(notifs[:6])
    return ctx
