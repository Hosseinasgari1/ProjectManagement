import json
import re
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import AppPermission, Role, User
from accounts.permissions import (
    ALL_PERMISSION_CODES,
    PERMISSION_MODULES,
    require_perm,
    sync_permissions_and_default_roles,
)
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

    demo_users = User.objects.filter(username__in=DEMO_USERNAMES).prefetch_related('roles')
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
    messages.success(request, f'کاربر فعال به «{target_user.get_full_name_or_username()} ({target_user.get_role_display()})» تغییر یافت.')
    return redirect(next_url)


def _generate_role_code(raw_code: str) -> str:
    cleaned = re.sub(r'[^A-Za-z0-9_]+', '_', (raw_code or '').strip().upper()).strip('_')
    if not cleaned:
        base = 'ROLE'
        idx = 1
        while Role.objects.filter(code=f'{base}_{idx}').exists():
            idx += 1
        return f'{base}_{idx}'
    return cleaned[:50]


@login_required
@require_perm('role.view')
def role_list_view(request):
    sync_permissions_and_default_roles(reset_default_role_perms=False)
    roles = (
        Role.objects.annotate(
            users_count=Count('users', distinct=True),
            perms_count=Count('permissions', distinct=True),
        )
        .order_by('-is_system', 'id')
    )
    return render(request, 'accounts/role_list.html', {
        'roles': roles,
        'total_permissions_count': len(ALL_PERMISSION_CODES),
    })


def _render_role_form(request, role_obj=None):
    sync_permissions_and_default_roles(reset_default_role_perms=False)
    all_roles = list(Role.objects.prefetch_related('permissions').order_by('-is_system', 'id'))
    role_perms_map = {
        str(r.id): {
            'is_full_access': r.is_full_access,
            'codes': list(r.get_perm_codes()),
        }
        for r in all_roles
    }

    selected_codes = set()
    if role_obj is not None:
        selected_codes = role_obj.get_perm_codes()
    else:
        copy_from_id = request.GET.get('copy_from')
        if copy_from_id:
            src = Role.objects.filter(pk=copy_from_id).prefetch_related('permissions').first()
            if src:
                selected_codes = src.get_perm_codes()

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        raw_code = request.POST.get('code', '').strip()
        description = request.POST.get('description', '').strip()
        is_full_access = request.POST.get('is_full_access') == 'on'
        posted_codes = set(request.POST.getlist('permissions'))

        try:
            if not name:
                raise ValueError('عنوان نقش الزامی است.')

            dup_name_qs = Role.objects.filter(name=name)
            if role_obj:
                dup_name_qs = dup_name_qs.exclude(pk=role_obj.pk)
            if dup_name_qs.exists():
                raise ValueError('نقشی با این عنوان قبلاً ثبت شده است.')

            if role_obj is None:
                code = _generate_role_code(raw_code)
                if Role.objects.filter(code=code).exists():
                    raise ValueError('کد یکتای نقش تکراری است؛ کد دیگری انتخاب کنید.')
                role_obj = Role.objects.create(
                    code=code,
                    name=name,
                    description=description,
                    is_system=False,
                    is_full_access=is_full_access,
                )
                msg = f'نقش «{role_obj.name}» با موفقیت ایجاد شد.'
            else:
                if not role_obj.is_system and raw_code:
                    new_code = _generate_role_code(raw_code)
                    if Role.objects.filter(code=new_code).exclude(pk=role_obj.pk).exists():
                        raise ValueError('کد یکتای نقش تکراری است.')
                    role_obj.code = new_code
                role_obj.name = name
                role_obj.description = description
                role_obj.is_full_access = is_full_access
                role_obj.save()
                msg = f'تنظیمات و دسترسی‌های نقش «{role_obj.name}» ذخیره شد.'

            if is_full_access:
                role_obj.permissions.set(AppPermission.objects.all())
            else:
                role_obj.permissions.set(AppPermission.objects.filter(code__in=posted_codes))

            # Sync primary role code on users if code changed
            for u in role_obj.users.all():
                u.sync_primary_role()

            messages.success(request, msg)
            return redirect('/accounts/roles/')
        except Exception as exc:
            messages.error(request, f'خطا: {exc}')
            selected_codes = posted_codes

    return render(request, 'accounts/role_form.html', {
        'role_obj': role_obj,
        'permission_modules': PERMISSION_MODULES,
        'selected_codes': selected_codes,
        'all_roles': all_roles,
        'role_perms_json': json.dumps(role_perms_map, ensure_ascii=False),
        'read_only_codes_json': json.dumps(
            [c for c in ALL_PERMISSION_CODES if c.endswith('.view') or c.startswith('report.') and c != 'report.export'],
            ensure_ascii=False,
        ),
    })


@login_required
@require_perm('role.create')
def role_create_view(request):
    return _render_role_form(request, role_obj=None)


@login_required
@require_perm('role.update')
def role_edit_view(request, pk):
    role_obj = get_object_or_404(Role, pk=pk)
    return _render_role_form(request, role_obj=role_obj)


@login_required
@require_POST
@require_perm('role.delete')
def role_delete_view(request, pk):
    role_obj = get_object_or_404(Role, pk=pk)
    if role_obj.is_system:
        messages.error(request, 'نقش‌های پیش‌فرض سیستمی قابل حذف نیستند؛ می‌توانید دسترسی‌های آن‌ها را ویرایش کنید.')
        return redirect('/accounts/roles/')
    if role_obj.users.exists():
        messages.error(request, f'این نقش به {role_obj.users.count()} کاربر اختصاص داده شده است. ابتدا نقش کاربران را تغییر دهید.')
        return redirect('/accounts/roles/')
    name = role_obj.name
    role_obj.delete()
    messages.success(request, f'نقش «{name}» حذف شد.')
    return redirect('/accounts/roles/')


@login_required
@require_perm('user.view')
def user_list_view(request):
    users = (
        User.objects.prefetch_related('roles', 'allowed_fiscal_years')
        .order_by('id')
    )
    roles = Role.objects.all()
    return render(request, 'accounts/user_list.html', {
        'users': users,
        'roles': roles,
    })


def _render_user_form(request, user_obj=None):
    sync_permissions_and_default_roles(reset_default_role_perms=False)
    roles = list(Role.objects.prefetch_related('permissions').order_by('-is_system', 'id'))
    fiscal_years = FiscalYear.objects.all().order_by('-year')

    selected_role_ids = set(user_obj.roles.values_list('id', flat=True)) if user_obj else set()
    selected_fy_ids = set(user_obj.allowed_fiscal_years.values_list('id', flat=True)) if user_obj else set()

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        is_active = request.POST.get('is_active') == 'on'
        is_superuser = (
            request.POST.get('is_superuser') == 'on'
            if request.user.is_superuser
            else (user_obj.is_superuser if user_obj else False)
        )
        role_ids = [int(x) for x in request.POST.getlist('roles') if x.isdigit()]
        fy_ids = [int(x) for x in request.POST.getlist('allowed_fiscal_years') if x.isdigit()]

        selected_role_ids = set(role_ids)
        selected_fy_ids = set(fy_ids)

        try:
            if not username:
                raise ValueError('نام کاربری الزامی است.')
            dup_qs = User.objects.filter(username=username)
            if user_obj:
                dup_qs = dup_qs.exclude(pk=user_obj.pk)
            if dup_qs.exists():
                raise ValueError('این نام کاربری قبلاً ثبت شده است.')

            if user_obj is None and not password:
                raise ValueError('برای کاربر جدید وارد کردن رمز عبور الزامی است.')
            if not role_ids:
                raise ValueError('حداقل یک نقش کاربری برای کاربر انتخاب کنید.')

            chosen_roles = list(Role.objects.filter(pk__in=role_ids).order_by('id'))
            if not chosen_roles:
                raise ValueError('نقش انتخاب‌شده معتبر نیست.')

            if user_obj is None:
                user_obj = User(
                    username=username,
                    first_name=first_name,
                    last_name=last_name,
                    email=email,
                    is_active=is_active,
                    is_superuser=is_superuser,
                    is_staff=is_superuser,
                    role=chosen_roles[0].code,
                )
                user_obj.set_password(password)
                user_obj.save()
                msg = f'کاربر «{user_obj.get_full_name_or_username()}» ایجاد شد.'
            else:
                if user_obj.pk == request.user.pk and not is_active:
                    raise ValueError('نمی‌توانید حساب کاربری فعال خودتان را غیرفعال کنید.')
                user_obj.username = username
                user_obj.first_name = first_name
                user_obj.last_name = last_name
                user_obj.email = email
                user_obj.is_active = is_active
                user_obj.is_superuser = is_superuser
                if is_superuser:
                    user_obj.is_staff = True
                if password:
                    user_obj.set_password(password)
                user_obj.role = chosen_roles[0].code
                user_obj.save()
                msg = f'اطلاعات و نقش‌های کاربر «{user_obj.get_full_name_or_username()}» به‌روزرسانی شد.'

            user_obj.roles.set(chosen_roles)
            user_obj.sync_primary_role()
            user_obj.allowed_fiscal_years.set(FiscalYear.objects.filter(pk__in=fy_ids))
            user_obj.clear_perm_cache()

            messages.success(request, msg)
            return redirect('/accounts/users/')
        except Exception as exc:
            messages.error(request, f'خطا: {exc}')

    return render(request, 'accounts/user_form.html', {
        'user_obj': user_obj,
        'roles': roles,
        'fiscal_years': fiscal_years,
        'selected_role_ids': selected_role_ids,
        'selected_fy_ids': selected_fy_ids,
    })


@login_required
@require_perm('user.create')
def user_create_view(request):
    return _render_user_form(request, user_obj=None)


@login_required
@require_perm('user.update')
def user_edit_view(request, pk):
    user_obj = get_object_or_404(User, pk=pk)
    return _render_user_form(request, user_obj=user_obj)


@login_required
@require_POST
@require_perm('user.update')
def user_toggle_active_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target.pk == request.user.pk:
        messages.error(request, 'نمی‌توانید حساب خودتان را غیرفعال کنید.')
        return redirect('/accounts/users/')
    target.is_active = not target.is_active
    target.save(update_fields=['is_active'])
    state = 'فعال' if target.is_active else 'غیرفعال'
    messages.success(request, f'وضعیت کاربر «{target.get_full_name_or_username()}» به {state} تغییر یافت.')
    return redirect('/accounts/users/')


@login_required
@require_POST
@require_perm('user.delete')
def user_delete_view(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target.pk == request.user.pk:
        messages.error(request, 'نمی‌توانید حساب کاربری خودتان را حذف کنید.')
        return redirect('/accounts/users/')
    name = target.get_full_name_or_username()
    try:
        target.delete()
        messages.success(request, f'کاربر «{name}» حذف شد.')
    except ProtectedError:
        messages.error(request, f'کاربر «{name}» دارای سوابق ثبت‌شده در سامانه است و قابل حذف نیست؛ می‌توانید آن را غیرفعال کنید.')
    return redirect('/accounts/users/')
