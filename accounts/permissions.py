from functools import wraps
from django.http import JsonResponse
from django.shortcuts import render


PERMISSION_MODULES = [
    {
        'module': 'dashboard',
        'label': 'داشبورد مدیریتی',
        'perms': [
            ('dashboard.view', 'view', 'مشاهده', 'مشاهده داشبورد و نقشه استان'),
        ],
    },
    {
        'module': 'agreement',
        'label': 'توافقنامه‌ها و پروژه‌ها',
        'perms': [
            ('agreement.view', 'view', 'مشاهده', 'مشاهده فهرست و جزئیات توافقنامه‌ها'),
            ('agreement.create', 'create', 'ایجاد', 'ثبت توافقنامه جدید'),
            ('agreement.update', 'update', 'ویرایش', 'ویرایش توافقنامه'),
            ('agreement.delete', 'delete', 'حذف', 'حذف توافقنامه'),
            ('agreement.export', 'export', 'خروجی اکسل', 'دریافت خروجی اکسل توافقنامه‌ها'),
        ],
    },
    {
        'module': 'addendum',
        'label': 'الحاقیه‌های توافقنامه',
        'perms': [
            ('addendum.view', 'view', 'مشاهده', 'مشاهده الحاقیه‌ها'),
            ('addendum.create', 'create', 'ایجاد', 'ثبت الحاقیه جدید'),
            ('addendum.update', 'update', 'ویرایش', 'ویرایش الحاقیه'),
            ('addendum.delete', 'delete', 'حذف', 'حذف الحاقیه'),
        ],
    },
    {
        'module': 'project_doc',
        'label': 'آرشیو مستندات پروژه',
        'perms': [
            ('project_doc.view', 'view', 'مشاهده', 'مشاهده اسناد پرونده پروژه'),
            ('project_doc.create', 'create', 'ایجاد', 'بارگذاری سند جدید پروژه'),
            ('project_doc.delete', 'delete', 'حذف', 'حذف سند پروژه'),
        ],
    },
    {
        'module': 'engineer',
        'label': 'مهندسان و مشاوران',
        'perms': [
            ('engineer.view', 'view', 'مشاهده', 'مشاهده فهرست و پرونده مهندسان'),
            ('engineer.create', 'create', 'ایجاد', 'ثبت مهندس جدید'),
            ('engineer.update', 'update', 'ویرایش', 'ویرایش اطلاعات و وضعیت مهندس'),
            ('engineer.delete', 'delete', 'حذف', 'حذف مهندس'),
            ('engineer.export', 'export', 'خروجی اکسل', 'دریافت خروجی اکسل مهندسان'),
            ('engineer_doc.create', 'doc_create', 'بارگذاری مدرک', 'بارگذاری مدرک مهندس'),
            ('engineer_doc.delete', 'doc_delete', 'حذف مدرک', 'حذف مدرک مهندس'),
        ],
    },
    {
        'module': 'engineer_contract',
        'label': 'قراردادهای مهندسان',
        'perms': [
            ('engineer_contract.view', 'view', 'مشاهده', 'مشاهده قراردادهای مهندسان'),
            ('engineer_contract.create', 'create', 'ایجاد', 'ثبت قرارداد مهندس روی پروژه'),
            ('engineer_contract.update', 'update', 'ویرایش', 'ویرایش قرارداد مهندس'),
            ('engineer_contract.delete', 'delete', 'حذف', 'حذف قرارداد مهندس'),
        ],
    },
    {
        'module': 'technical_report',
        'label': 'گزارش‌های فنی و پیشرفت',
        'perms': [
            ('technical_report.view', 'view', 'مشاهده', 'مشاهده گزارش‌های فنی و صفحه بررسی'),
            ('technical_report.create', 'create', 'ایجاد', 'ثبت گزارش فنی / پیشرفت'),
            ('technical_report.update', 'update', 'ویرایش', 'ویرایش گزارش فنی'),
            ('technical_report.delete', 'delete', 'حذف', 'حذف گزارش فنی'),
            ('technical_report.approve', 'approve', 'تایید / رد', 'تایید یا رد گزارش پیشرفت (عملیات مدیر آتلیه)'),
        ],
    },
    {
        'module': 'invoice',
        'label': 'درخواست‌های وجه کارفرما (صورت‌وضعیت)',
        'perms': [
            ('invoice.view', 'view', 'مشاهده', 'مشاهده درخواست‌های وجه کارفرما'),
            ('invoice.create', 'create', 'ایجاد', 'ثبت درخواست وجه از کارفرما'),
            ('invoice.update', 'update', 'ویرایش', 'ویرایش درخواست وجه کارفرما'),
            ('invoice.delete', 'delete', 'حذف', 'حذف درخواست وجه کارفرما'),
        ],
    },
    {
        'module': 'receipt',
        'label': 'دریافتی‌های از کارفرما',
        'perms': [
            ('receipt.view', 'view', 'مشاهده', 'مشاهده دریافتی‌های از کارفرما'),
            ('receipt.create', 'create', 'ایجاد', 'ثبت دریافتی از کارفرما'),
            ('receipt.update', 'update', 'ویرایش', 'ویرایش دریافتی از کارفرما'),
            ('receipt.delete', 'delete', 'حذف', 'حذف دریافتی از کارفرما'),
        ],
    },
    {
        'module': 'engineer_payment',
        'label': 'پرداختی‌های به مهندسان',
        'perms': [
            ('engineer_payment.view', 'view', 'مشاهده', 'مشاهده پرداختی‌های به مهندسان'),
            ('engineer_payment.create', 'create', 'ایجاد', 'ثبت پرداختی به مهندس'),
            ('engineer_payment.update', 'update', 'ویرایش', 'ویرایش پرداختی به مهندس'),
            ('engineer_payment.delete', 'delete', 'حذف', 'حذف پرداختی به مهندس'),
        ],
    },
    {
        'module': 'activity',
        'label': 'دفتر فعالیت‌ها و پیگیری‌ها',
        'perms': [
            ('activity.view', 'view', 'مشاهده', 'مشاهده دفتر فعالیت‌ها و پیگیری‌ها'),
            ('activity.create', 'create', 'ایجاد', 'ثبت فعالیت / پیگیری جدید'),
            ('activity.update', 'update', 'ویرایش', 'ویرایش فعالیت'),
            ('activity.delete', 'delete', 'حذف', 'حذف فعالیت'),
        ],
    },
    {
        'module': 'history',
        'label': 'تاریخچه تغییرات پرونده',
        'perms': [
            ('history.view', 'view', 'مشاهده', 'مشاهده تب تاریخچه تغییرات'),
        ],
    },
    {
        'module': 'report',
        'label': 'گزارش‌های جامع و بیلان مالی',
        'perms': [
            ('report.employer_statement', 'employer_statement', 'صورتحساب کارفرما', 'مشاهده صورتحساب تجمیعی کارفرما'),
            ('report.engineer_statement', 'engineer_statement', 'صورتحساب مهندس', 'مشاهده صورتحساب جامع مهندس'),
            ('report.revenue_balance', 'revenue_balance', 'بیلان درآمد', 'مشاهده بیلان درآمد سالانه'),
            ('report.cost_balance', 'cost_balance', 'بیلان هزینه', 'مشاهده بیلان هزینه سالانه'),
            ('report.export', 'export', 'خروجی اکسل', 'دریافت خروجی اکسل گزارش‌های مالی'),
        ],
    },
    {
        'module': 'notification',
        'label': 'اعلان‌ها و هشدارهای سامانه',
        'perms': [
            ('notification.view', 'view', 'مشاهده', 'مشاهده کارتابل اعلان‌ها و علامت خوانده‌شده'),
            ('notification.check_expiring', 'check_expiring', 'بروزرسانی هشدار انقضا', 'بروزرسانی و دریافت هشدارهای انقضای توافقنامه'),
        ],
    },
    {
        'module': 'fiscal_year',
        'label': 'مدیریت سال‌های مالی',
        'perms': [
            ('fiscal_year.view', 'view', 'مشاهده', 'مشاهده وضعیت سال‌های مالی'),
            ('fiscal_year.create', 'create', 'ایجاد', 'ایجاد سال مالی جدید'),
            ('fiscal_year.close_reopen', 'close_reopen', 'بستن / بازگشایی', 'بستن و بازگشایی سال مالی'),
            ('fiscal_year.delete', 'delete', 'حذف', 'حذف سال مالی'),
        ],
    },
    {
        'module': 'setting',
        'label': 'تنظیمات پایه، کارفرمایان و تخصص‌ها',
        'perms': [
            ('setting.view', 'view', 'مشاهده', 'مشاهده صفحه تنظیمات پایه'),
            ('setting.update_vat', 'update_vat', 'ویرایش مالیات', 'تغییر نرخ مالیات بر ارزش افزوده'),
            ('employer.create', 'emp_create', 'ایجاد کارفرما', 'افزودن کارفرما / شهرداری'),
            ('employer.update', 'emp_update', 'ویرایش کارفرما', 'ویرایش کارفرما'),
            ('employer.delete', 'emp_delete', 'حذف کارفرما', 'حذف کارفرما'),
            ('specialty.create', 'spec_create', 'ایجاد تخصص', 'افزودن تخصص مهندسی'),
            ('specialty.update', 'spec_update', 'ویرایش تخصص', 'ویرایش تخصص مهندسی'),
            ('specialty.delete', 'spec_delete', 'حذف تخصص', 'حذف تخصص مهندسی'),
            ('demo.reset', 'demo_reset', 'ریست دمو', 'بازنشانی داده‌های دمو'),
        ],
    },
    {
        'module': 'rbac',
        'label': 'مدیریت کاربران و نقش‌ها',
        'perms': [
            ('user.view', 'user_view', 'مشاهده کاربران', 'مشاهده فهرست کاربران'),
            ('user.create', 'user_create', 'ایجاد کاربر', 'ایجاد کاربر جدید'),
            ('user.update', 'user_update', 'ویرایش کاربر', 'ویرایش کاربر، نقش‌ها و سال مالی مجاز'),
            ('user.delete', 'user_delete', 'حذف کاربر', 'حذف کاربر'),
            ('role.view', 'role_view', 'مشاهده نقش‌ها', 'مشاهده فهرست نقش‌ها و دسترسی‌ها'),
            ('role.create', 'role_create', 'تعریف نقش', 'تعریف نقش جدید'),
            ('role.update', 'role_update', 'ویرایش نقش', 'ویرایش نقش و تنظیم ماتریس دسترسی‌ها'),
            ('role.delete', 'role_delete', 'حذف نقش', 'حذف نقش کاربری'),
        ],
    },
]

ALL_PERMISSION_CODES = [
    perm_tuple[0]
    for mod in PERMISSION_MODULES
    for perm_tuple in mod['perms']
]

PERMISSION_LABELS = {
    perm_tuple[0]: perm_tuple[3]
    for mod in PERMISSION_MODULES
    for perm_tuple in mod['perms']
}

DEFAULT_ROLE_SPECS = [
    {
        'code': 'ADMIN',
        'name': 'ادمین',
        'description': 'دسترسی کامل به تمام بخش‌ها، تنظیمات پایه، مدیریت کاربران و نقش‌ها',
        'is_system': True,
        'is_full_access': True,
        'permissions': ALL_PERMISSION_CODES,
    },
    {
        'code': 'SECRETARIAT',
        'name': 'دبیرخانه',
        'description': 'ثبت و ویرایش توافقنامه‌ها، الحاقیه‌ها، آرشیو مستندات و کارفرمایان',
        'is_system': True,
        'is_full_access': False,
        'permissions': [
            'dashboard.view',
            'agreement.view', 'agreement.create', 'agreement.update', 'agreement.export',
            'addendum.view', 'addendum.create', 'addendum.update',
            'project_doc.view', 'project_doc.create',
            'engineer.view', 'engineer.export',
            'engineer_contract.view',
            'technical_report.view',
            'activity.view', 'activity.create',
            'history.view',
            'notification.view',
            'fiscal_year.view',
            'setting.view', 'employer.create', 'employer.update',
            'demo.reset',
        ],
    },
    {
        'code': 'TECHNICAL',
        'name': 'واحد فنی',
        'description': 'ثبت گزارش‌های فنی و پیشرفت، مستندات و پیگیری‌های فنی پروژه‌ها',
        'is_system': True,
        'is_full_access': False,
        'permissions': [
            'dashboard.view',
            'agreement.view', 'agreement.export',
            'addendum.view',
            'project_doc.view', 'project_doc.create',
            'engineer.view', 'engineer.export',
            'engineer_contract.view',
            'technical_report.view', 'technical_report.create', 'technical_report.update',
            'activity.view', 'activity.create', 'activity.update',
            'history.view',
            'notification.view',
            'fiscal_year.view',
            'demo.reset',
        ],
    },
    {
        'code': 'ATELIER_MANAGER',
        'name': 'مدیر آتلیه',
        'description': 'بررسی و تایید/رد گزارش‌های پیشرفت و مدیریت پرونده و قرارداد مهندسان',
        'is_system': True,
        'is_full_access': False,
        'permissions': [
            'dashboard.view',
            'agreement.view', 'agreement.export',
            'addendum.view',
            'project_doc.view', 'project_doc.create',
            'engineer.view', 'engineer.create', 'engineer.update', 'engineer.export',
            'engineer_doc.create', 'engineer_doc.delete',
            'engineer_contract.view', 'engineer_contract.create', 'engineer_contract.update',
            'technical_report.view', 'technical_report.create', 'technical_report.update', 'technical_report.approve',
            'activity.view', 'activity.create',
            'history.view',
            'notification.view',
            'fiscal_year.view',
            'demo.reset',
        ],
    },
    {
        'code': 'FINANCIAL',
        'name': 'واحد مالی',
        'description': 'ثبت درخواست وجه، دریافتی کارفرما، پرداختی مهندسان و گزارش‌های بیلان مالی',
        'is_system': True,
        'is_full_access': False,
        'permissions': [
            'dashboard.view',
            'agreement.view', 'agreement.export',
            'addendum.view',
            'project_doc.view',
            'engineer.view', 'engineer.export',
            'engineer_contract.view',
            'technical_report.view',
            'invoice.view', 'invoice.create', 'invoice.update', 'invoice.delete',
            'receipt.view', 'receipt.create', 'receipt.update', 'receipt.delete',
            'engineer_payment.view', 'engineer_payment.create', 'engineer_payment.update', 'engineer_payment.delete',
            'activity.view', 'activity.create',
            'history.view',
            'report.employer_statement', 'report.engineer_statement', 'report.revenue_balance', 'report.cost_balance', 'report.export',
            'notification.view', 'notification.check_expiring',
            'fiscal_year.view',
            'setting.view', 'setting.update_vat',
            'demo.reset',
        ],
    },
]


def sync_permissions_and_default_roles(reset_default_role_perms: bool = False):
    """Ensure all AppPermission rows and default Role rows exist in the DB."""
    from accounts.models import AppPermission, Role

    perm_objs = {}
    order_idx = 0
    for mod in PERMISSION_MODULES:
        for code, action, action_label, name in mod['perms']:
            order_idx += 1
            perm, _ = AppPermission.objects.update_or_create(
                code=code,
                defaults={
                    'module': mod['module'],
                    'module_label': mod['label'],
                    'action': action,
                    'action_label': action_label,
                    'name': name,
                    'sort_order': order_idx,
                },
            )
            perm_objs[code] = perm

    for spec in DEFAULT_ROLE_SPECS:
        role_obj, created = Role.objects.get_or_create(
            code=spec['code'],
            defaults={
                'name': spec['name'],
                'description': spec['description'],
                'is_system': spec['is_system'],
                'is_full_access': spec['is_full_access'],
            },
        )
        if created or reset_default_role_perms:
            if reset_default_role_perms:
                role_obj.name = spec['name']
                role_obj.description = spec['description']
                role_obj.is_system = spec['is_system']
                role_obj.is_full_access = spec['is_full_access']
                role_obj.save()
            role_obj.permissions.set([perm_objs[c] for c in spec['permissions'] if c in perm_objs])
        elif role_obj.code == 'ADMIN' and role_obj.is_full_access:
            # Keep ADMIN role's explicit permission list synced with any newly added permission codes
            missing = [perm_objs[c] for c in ALL_PERMISSION_CODES if c in perm_objs and not role_obj.permissions.filter(code=c).exists()]
            if missing:
                role_obj.permissions.add(*missing)


def permission_denied_response(request, perm_code=None, message=None):
    label = PERMISSION_LABELS.get(perm_code, '') if perm_code else ''
    err_msg = message or (
        f'شما مجوز انجام این عملیات ({label}) را ندارید.'
        if label
        else 'شما مجوز دسترسی به این بخش یا انجام این عملیات را ندارید.'
    )
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': False, 'error': err_msg, 'required_permission': perm_code}, status=403)
    return render(
        request,
        '403.html',
        {'error_message': err_msg, 'required_permission': perm_code, 'permission_label': label},
        status=403,
    )


def get_users_with_perm(perm_code: str):
    """Return active User queryset containing users who have the given permission code."""
    from django.db.models import Q
    from accounts.models import Role, User

    role_ids = list(
        Role.objects.filter(
            Q(is_full_access=True) | Q(permissions__code=perm_code)
        ).values_list('id', flat=True).distinct()
    )
    role_codes = list(Role.objects.filter(id__in=role_ids).values_list('code', flat=True))
    return (
        User.objects.filter(is_active=True)
        .filter(Q(roles__id__in=role_ids) | (Q(roles__isnull=True) & Q(role__in=role_codes)))
        .distinct()
    )


def require_perm(perm_code):
    """Decorator checking request.user.has_perm_code(perm_code) after login."""
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                from django.contrib.auth.views import redirect_to_login
                return redirect_to_login(request.get_full_path())
            if not request.user.has_perm_code(perm_code):
                return permission_denied_response(request, perm_code=perm_code)
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator
