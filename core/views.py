from decimal import Decimal
import json
import jdatetime
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import permission_denied_response, require_perm
from agreements.models import Agreement
from core.management.commands.seed_demo import seed_demo_data
from core.models import County, Employer, FiscalYear, SystemSetting
from core.utils import parse_date_input
from engineers.models import Engineer, Specialty
from finance.models import EmployerReceipt, EngineerPayment
from technical.models import TechnicalReport


@login_required
def fiscal_year_select(request):
    fiscal_years = FiscalYear.objects.all().order_by('-year')
    accessible = [fy for fy in fiscal_years if request.user.can_access_fiscal_year(fy)]

    if request.method == 'POST':
        fy_id = request.POST.get('fiscal_year_id')
        fy = get_object_or_404(FiscalYear, pk=fy_id)
        if not request.user.can_access_fiscal_year(fy):
            messages.error(request, 'شما مجوز دسترسی به این سال مالی را ندارید.')
            return redirect('/fiscal-year/select/')
        request.session['active_fiscal_year_id'] = fy.id
        messages.success(request, f'سال مالی فعال روی {fy.year} تنظیم شد.')
        return redirect('/')

    return render(request, 'core/fiscal_year_select.html', {'fiscal_years': accessible})


@login_required
@require_perm('fiscal_year.view')
def fiscal_year_manage(request):
    fiscal_years = FiscalYear.objects.all().order_by('-year')

    if request.method == 'POST':
        action = request.POST.get('action')
        if action in ('close', 'reopen'):
            if not request.user.has_perm_code('fiscal_year.close_reopen'):
                return permission_denied_response(request, 'fiscal_year.close_reopen')
            fy = get_object_or_404(FiscalYear, pk=request.POST.get('fiscal_year_id'))
            if action == 'close':
                fy.is_closed = True
                fy.closed_at = timezone.now()
                fy.closed_by = request.user
                fy.save()
                messages.success(request, f'سال مالی {fy.year} بسته شد. از این پس فقط قابل مشاهده است.')
            else:
                fy.is_closed = False
                fy.save()
                messages.success(request, f'سال مالی {fy.year} مجدداً بازگشایی شد.')

        elif action == 'create':
            if not request.user.has_perm_code('fiscal_year.create'):
                return permission_denied_response(request, 'fiscal_year.create')
            try:
                year_num = int(request.POST.get('year'))
                start_raw = request.POST.get('start_date')
                end_raw = request.POST.get('end_date')
                start_dt = parse_date_input(start_raw) if start_raw else jdatetime.date(year_num, 1, 1).togregorian()
                end_dt = parse_date_input(end_raw) if end_raw else jdatetime.date(year_num, 12, 29).togregorian()
                FiscalYear.objects.create(year=year_num, start_date=start_dt, end_date=end_dt)
                messages.success(request, f'سال مالی {year_num} ایجاد شد.')
            except Exception as exc:
                messages.error(request, f'خطا در ایجاد سال مالی: {exc}')

        elif action == 'delete':
            if not request.user.has_perm_code('fiscal_year.delete'):
                return permission_denied_response(request, 'fiscal_year.delete')
            fy = get_object_or_404(FiscalYear, pk=request.POST.get('fiscal_year_id'))
            if request.active_fiscal_year and request.active_fiscal_year.id == fy.id:
                messages.error(request, 'امکان حذف سال مالی فعال فعلی وجود ندارد.')
            else:
                try:
                    yr = fy.year
                    fy.delete()
                    messages.success(request, f'سال مالی {yr} حذف شد.')
                except ProtectedError:
                    messages.error(request, 'امکان حذف این سال مالی به دلیل داشتن توافقنامه‌ها یا اسناد ثبت‌شده وجود ندارد.')

        return redirect('/fiscal-year/manage/')

    return render(request, 'core/fiscal_year_manage.html', {'fiscal_years': fiscal_years})


@login_required
@require_perm('dashboard.view')
def dashboard_view(request):
    fy = request.active_fiscal_year
    agreements_all = Agreement.objects.select_related('employer', 'county', 'fiscal_year').prefetch_related('addendums')
    fy_agreements = agreements_all.filter(fiscal_year=fy) if fy else agreements_all

    total_agreements_count = fy_agreements.count()
    in_progress_count = agreements_all.filter(status=Agreement.Status.IN_PROGRESS).count()
    completed_count = agreements_all.filter(status=Agreement.Status.COMPLETED).count()
    total_contract_value = sum(a.effective_amount for a in agreements_all)

    total_receipts = EmployerReceipt.objects.aggregate(s=Sum('received_amount'))['s'] or 0
    total_engineer_payments = EngineerPayment.objects.aggregate(s=Sum('paid_amount'))['s'] or 0
    pending_reports_count = TechnicalReport.objects.filter(
        has_progress=True,
        approval_status=TechnicalReport.ApprovalStatus.PENDING,
    ).count()

    counties = County.objects.all().order_by('name')
    county_stats = []
    county_map_dict = {}
    for county in counties:
        c_agreements = [a for a in agreements_all if a.county_id == county.id]
        c_amount = sum(a.effective_amount for a in c_agreements)
        c_active = sum(1 for a in c_agreements if a.status == Agreement.Status.IN_PROGRESS)
        c_done = sum(1 for a in c_agreements if a.status == Agreement.Status.COMPLETED)
        row = {
            'id': county.id,
            'name': county.name,
            'map_code': county.map_code,
            'total_count': len(c_agreements),
            'active_count': c_active,
            'completed_count': c_done,
            'total_amount': c_amount,
            'projects': [
                {
                    'id': a.id,
                    'file_code': a.file_code,
                    'title': a.title,
                    'employer': a.employer.name,
                    'status': a.get_status_display(),
                    'amount': a.effective_amount,
                    'progress': float(a.get_approved_progress()),
                }
                for a in c_agreements
            ],
        }
        county_stats.append(row)
        county_map_dict[county.map_code] = row

    recent_agreements = agreements_all.order_by('-id')[:5]

    return render(request, 'core/dashboard.html', {
        'total_agreements_count': total_agreements_count,
        'all_agreements_count': agreements_all.count(),
        'in_progress_count': in_progress_count,
        'completed_count': completed_count,
        'total_contract_value': total_contract_value,
        'total_receipts': total_receipts,
        'total_engineer_payments': total_engineer_payments,
        'pending_reports_count': pending_reports_count,
        'active_engineers_count': Engineer.objects.filter(is_active=True).count(),
        'county_stats': county_stats,
        'county_map_json': json.dumps(county_map_dict, ensure_ascii=False),
        'recent_agreements': recent_agreements,
    })


@login_required
@require_perm('setting.view')
def settings_view(request):
    setting = SystemSetting.get_solo()
    employers = Employer.objects.select_related('county').all()
    counties = County.objects.all()
    specialties = Specialty.objects.all()

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_vat':
            if not request.user.has_perm_code('setting.update_vat'):
                return permission_denied_response(request, 'setting.update_vat')
            try:
                vat = Decimal(request.POST.get('vat_rate', '10'))
                if vat < 0 or vat > 100:
                    raise ValueError('نرخ مالیات باید بین ۰ تا ۱۰۰ باشد.')
                setting.vat_rate = vat
                setting.save()
                messages.success(request, f'نرخ مالیات بر ارزش افزوده به {vat}% تغییر یافت.')
            except Exception as exc:
                messages.error(request, f'خطا: {exc}')

        elif action == 'add_employer':
            if not request.user.has_perm_code('employer.create'):
                return permission_denied_response(request, 'employer.create')
            name = request.POST.get('name', '').strip()
            county_id = request.POST.get('county_id')
            if name and county_id:
                county = get_object_or_404(County, pk=county_id)
                Employer.objects.create(name=name, county=county)
                messages.success(request, f'کارفرمای «{name}» ثبت شد.')
            else:
                messages.error(request, 'نام کارفرما و شهرستان الزامی است.')

        elif action == 'edit_employer':
            if not request.user.has_perm_code('employer.update'):
                return permission_denied_response(request, 'employer.update')
            emp = get_object_or_404(Employer, pk=request.POST.get('employer_id'))
            name = request.POST.get('name', '').strip()
            county_id = request.POST.get('county_id')
            is_active = request.POST.get('is_active') == 'on'
            if name and county_id:
                emp.name = name
                emp.county = get_object_or_404(County, pk=county_id)
                emp.is_active = is_active
                emp.save()
                messages.success(request, f'کارفرمای «{emp.name}» ویرایش شد.')
            else:
                messages.error(request, 'نام کارفرما و شهرستان الزامی است.')

        elif action == 'delete_employer':
            if not request.user.has_perm_code('employer.delete'):
                return permission_denied_response(request, 'employer.delete')
            emp = get_object_or_404(Employer, pk=request.POST.get('employer_id'))
            try:
                name = emp.name
                emp.delete()
                messages.success(request, f'کارفرمای «{name}» حذف شد.')
            except ProtectedError:
                messages.error(request, f'امکان حذف «{emp.name}» به دلیل داشتن توافقنامه‌های ثبت‌شده وجود ندارد.')

        elif action == 'add_specialty':
            if not request.user.has_perm_code('specialty.create'):
                return permission_denied_response(request, 'specialty.create')
            name = request.POST.get('name', '').strip()
            if name:
                if Specialty.objects.filter(name=name).exists():
                    messages.error(request, 'این تخصص قبلاً ثبت شده است.')
                else:
                    Specialty.objects.create(name=name)
                    messages.success(request, f'تخصص «{name}» ثبت شد.')
            else:
                messages.error(request, 'عنوان تخصص الزامی است.')

        elif action == 'edit_specialty':
            if not request.user.has_perm_code('specialty.update'):
                return permission_denied_response(request, 'specialty.update')
            spec = get_object_or_404(Specialty, pk=request.POST.get('specialty_id'))
            name = request.POST.get('name', '').strip()
            if name:
                if Specialty.objects.filter(name=name).exclude(pk=spec.pk).exists():
                    messages.error(request, 'تخصصی با این نام وجود دارد.')
                else:
                    spec.name = name
                    spec.save()
                    messages.success(request, f'تخصص «{spec.name}» ویرایش شد.')
            else:
                messages.error(request, 'عنوان تخصص الزامی است.')

        elif action == 'delete_specialty':
            if not request.user.has_perm_code('specialty.delete'):
                return permission_denied_response(request, 'specialty.delete')
            spec = get_object_or_404(Specialty, pk=request.POST.get('specialty_id'))
            try:
                name = spec.name
                spec.delete()
                messages.success(request, f'تخصص «{name}» حذف شد.')
            except ProtectedError:
                messages.error(request, f'امکان حذف تخصص «{spec.name}» به دلیل انتساب به مهندسان وجود ندارد.')

        return redirect('/settings/')

    return render(request, 'core/settings.html', {
        'setting': setting,
        'employers': employers,
        'counties': counties,
        'specialties': specialties,
    })


@login_required
@require_POST
@require_perm('demo.reset')
def demo_reset_view(request):
    seed_demo_data()
    fy_1405 = FiscalYear.objects.filter(year=1405).first() or FiscalYear.objects.first()
    if fy_1405:
        request.session['active_fiscal_year_id'] = fy_1405.id
    messages.success(request, 'داده‌های دمو با موفقیت به حالت اولیه بازنشانی شدند و سال مالی ۱۴۰۵ فعال شد.')
    return redirect('/')
