from accounts.models import User
from core.models import FiscalYear
from activities.models import Notification


def global_context(request):
    ctx = {
        'active_fiscal_year': getattr(request, 'active_fiscal_year', None),
        'all_fiscal_years': FiscalYear.objects.all(),
        'demo_users': [],
        'switchable_users': [],
        'user_perms': set(),
        'unread_notifications_count': 0,
        'recent_notifications': [],
    }
    if request.user.is_authenticated:
        demo_usernames = ['admin_user', 'secretariat_user', 'tech_user', 'atelier_user', 'finance_user']
        users = User.objects.filter(username__in=demo_usernames).prefetch_related('roles')
        order = {u: i for i, u in enumerate(demo_usernames)}
        ctx['demo_users'] = sorted(users, key=lambda u: order.get(u.username, 99))

        all_active = list(User.objects.filter(is_active=True).prefetch_related('roles').order_by('id'))
        all_active.sort(key=lambda u: (0 if u.username in order else 1, order.get(u.username, 999), u.id))
        ctx['switchable_users'] = all_active

        ctx['user_perms'] = request.user.get_perm_codes()

        notifs = Notification.objects.filter(recipient=request.user).select_related('agreement', 'technical_report')
        ctx['unread_notifications_count'] = notifs.filter(is_read=False).count()
        ctx['recent_notifications'] = list(notifs[:6])
    return ctx
