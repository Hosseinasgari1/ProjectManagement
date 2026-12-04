from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from accounts.models import User
from core.models import FiscalYear


DEMO_USERNAMES = [
    'admin_user',
    'secretariat_user',
    'tech_user',
    'atelier_user',
    'finance_user',
]


def login_view(request):
    if request.user.is_authenticated:
        return redirect('/')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            if not request.session.get('active_fiscal_year_id'):
                return redirect('/fiscal-year/select/')
            return redirect('/')
        messages.error(request, 'نام کاربری یا رمز عبور نادرست است.')

    demo_users = User.objects.filter(username__in=DEMO_USERNAMES)
    order = {u: i for i, u in enumerate(DEMO_USERNAMES)}
    demo_users = sorted(demo_users, key=lambda u: order.get(u.username, 99))
    return render(request, 'accounts/login.html', {'demo_users': demo_users})


def logout_view(request):
    logout(request)
    return redirect('/accounts/login/')


@login_required
@require_POST
def switch_role_view(request):
    username = request.POST.get('username', '').strip()
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or '/'
    target_user = User.objects.filter(username=username, is_active=True).first()
    if not target_user:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({'ok': False, 'error': 'کاربر یافت نشد.'}, status=404)
        messages.error(request, 'کاربر انتخاب‌شده یافت نشد.')
        return redirect(next_url)

    saved_fy_id = request.session.get('active_fiscal_year_id')
    login(request, target_user)

    if saved_fy_id:
        fy = FiscalYear.objects.filter(pk=saved_fy_id).first()
        if fy and target_user.can_access_fiscal_year(fy):
            request.session['active_fiscal_year_id'] = fy.id
    if not request.session.get('active_fiscal_year_id'):
        fy_1405 = FiscalYear.objects.filter(year=1405).first() or FiscalYear.objects.first()
        if fy_1405:
            request.session['active_fiscal_year_id'] = fy_1405.id

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({
            'ok': True,
            'username': target_user.username,
            'role': target_user.role,
            'role_display': target_user.get_role_display(),
        })
    messages.success(request, f'نقش شما به «{target_user.get_role_display()}» تغییر یافت.')
    return redirect(next_url)
