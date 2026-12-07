from io import BytesIO
import openpyxl
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import permission_denied_response, require_perm
from engineers.models import Engineer, EngineerContract, EngineerDocument, Specialty


@login_required
@require_perm('engineer.view')
def engineer_list(request):
    qs = Engineer.objects.select_related('primary_specialty').prefetch_related('extra_specialties', 'contracts')

    q = request.GET.get('q', '').strip()
    specialty_id = request.GET.get('specialty', '')
    is_active = request.GET.get('is_active', '')

    if q:
        qs = qs.filter(
            Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(national_code__icontains=q)
            | Q(mobile__icontains=q)
        )
    if specialty_id:
        qs = qs.filter(Q(primary_specialty_id=specialty_id) | Q(extra_specialties__id=specialty_id)).distinct()
    if is_active == '1':
        qs = qs.filter(is_active=True)
    elif is_active == '0':
        qs = qs.filter(is_active=False)

    engineers = list(qs)

    if request.GET.get('export') == 'excel':
        if not request.user.has_perm_code('engineer.export'):
            return permission_denied_response(request, 'engineer.export')
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'مهندسان'
        ws.sheet_view.rightToLeft = True
        ws.append(['نام و نام خانوادگی', 'کد ملی', 'تخصص اصلی', 'موبایل', 'ایمیل', 'شماره شبا', 'وضعیت'])
        for eng in engineers:
            ws.append([
                eng.full_name,
                eng.national_code,
                eng.primary_specialty.name,
                eng.mobile,
                eng.email,
                eng.sheba_number,
                'فعال' if eng.is_active else 'غیرفعال',
            ])
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        resp = HttpResponse(
            buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        resp['Content-Disposition'] = 'attachment; filename="engineers.xlsx"'
        return resp

    return render(request, 'engineers/list.html', {
        'engineers': engineers,
        'specialties': Specialty.objects.all(),
        'filters': {'q': q, 'specialty': specialty_id, 'is_active': is_active},
    })


@login_required
@require_perm('engineer.create')
def engineer_create(request):
    specialties = Specialty.objects.all()

    if request.method == 'POST':
        try:
            with transaction.atomic():
                first_name = request.POST.get('first_name', '').strip()
                last_name = request.POST.get('last_name', '').strip()
                national_code = request.POST.get('national_code', '').strip()
                mobile = request.POST.get('mobile', '').strip()
                phone = request.POST.get('phone', '').strip()
                email = request.POST.get('email', '').strip()
                primary_spec = get_object_or_404(Specialty, pk=request.POST.get('primary_specialty'))
                extra_spec_ids = request.POST.getlist('extra_specialties')
                bank_account = request.POST.get('bank_account_number', '').strip()
                sheba = request.POST.get('sheba_number', '').strip()
                photo = request.FILES.get('photo')

                if not all([first_name, last_name, national_code]):
                    raise ValueError('نام، نام خانوادگی و کد ملی الزامی هستند.')

                eng = Engineer.objects.create(
                    first_name=first_name,
                    last_name=last_name,
                    national_code=national_code,
                    mobile=mobile,
                    phone=phone,
                    email=email,
                    primary_specialty=primary_spec,
                    bank_account_number=bank_account,
                    sheba_number=sheba,
                    photo=photo,
                )
                if extra_spec_ids:
                    eng.extra_specialties.set(Specialty.objects.filter(pk__in=extra_spec_ids))

                doc_title = request.POST.get('doc_title', '').strip()
                doc_file = request.FILES.get('doc_file')
                if doc_file:
                    EngineerDocument.objects.create(
                        engineer=eng,
                        title=doc_title or 'مدرک پیوست',
                        file=doc_file,
                    )

                messages.success(request, f'پرونده مهندس «{eng.full_name}» با موفقیت ایجاد شد.')
                return redirect(f'/engineers/{eng.id}/')
        except IntegrityError:
            messages.error(request, 'مهندسی با این کد ملی قبلاً ثبت شده است.')
        except Exception as exc:
            messages.error(request, f'خطا در ثبت مهندس: {exc}')

    return render(request, 'engineers/create.html', {'specialties': specialties})


@login_required
@require_perm('engineer.update')
def engineer_edit(request, pk):
    engineer = get_object_or_404(
        Engineer.objects.select_related('primary_specialty').prefetch_related('extra_specialties'),
        pk=pk,
    )
    specialties = Specialty.objects.all()

    if request.method == 'POST':
        try:
            with transaction.atomic():
                first_name = request.POST.get('first_name', '').strip()
                last_name = request.POST.get('last_name', '').strip()
                national_code = request.POST.get('national_code', '').strip()
                mobile = request.POST.get('mobile', '').strip()
                phone = request.POST.get('phone', '').strip()
                email = request.POST.get('email', '').strip()
                primary_spec = get_object_or_404(Specialty, pk=request.POST.get('primary_specialty'))
                extra_spec_ids = request.POST.getlist('extra_specialties')
                bank_account = request.POST.get('bank_account_number', '').strip()
                sheba = request.POST.get('sheba_number', '').strip()
                is_active = request.POST.get('is_active') == 'on'
                photo = request.FILES.get('photo')

                if not all([first_name, last_name, national_code]):
                    raise ValueError('نام، نام خانوادگی و کد ملی الزامی هستند.')

                engineer.first_name = first_name
                engineer.last_name = last_name
                engineer.national_code = national_code
                engineer.mobile = mobile
                engineer.phone = phone
                engineer.email = email
                engineer.primary_specialty = primary_spec
                engineer.bank_account_number = bank_account
                engineer.sheba_number = sheba
                engineer.is_active = is_active
                if photo:
                    engineer.photo = photo
                engineer.save()
                engineer.extra_specialties.set(Specialty.objects.filter(pk__in=extra_spec_ids))
                messages.success(request, f'اطلاعات مهندس «{engineer.full_name}» ویرایش شد.')
                return redirect(f'/engineers/{engineer.id}/')
        except IntegrityError:
            messages.error(request, 'مهندسی با این کد ملی قبلاً ثبت شده است.')
        except Exception as exc:
            messages.error(request, f'خطا در ویرایش مهندس: {exc}')

    return render(request, 'engineers/edit.html', {
        'engineer': engineer,
        'specialties': specialties,
        'extra_spec_ids': set(engineer.extra_specialties.values_list('id', flat=True)),
    })


@login_required
@require_POST
@require_perm('engineer.delete')
def engineer_delete(request, pk):
    engineer = get_object_or_404(Engineer, pk=pk)
    name = engineer.full_name
    try:
        engineer.delete()
        messages.success(request, f'پرونده مهندس «{name}» حذف شد.')
        return redirect('/engineers/')
    except ProtectedError:
        messages.error(request, f'امکان حذف «{name}» به دلیل داشتن قرارداد یا مدرک پیوست وجود ندارد.')
    return redirect(f'/engineers/{engineer.id}/')


@login_required
@require_perm('engineer.view')
def engineer_detail(request, pk):
    engineer = get_object_or_404(
        Engineer.objects.select_related('primary_specialty').prefetch_related('extra_specialties', 'documents'),
        pk=pk,
    )
    active_tab = request.GET.get('tab', 'profile')

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add_document':
            if not request.user.has_perm_code('engineer_doc.create'):
                return permission_denied_response(request, 'engineer_doc.create')
            active_tab = 'docs'
            title = request.POST.get('title', '').strip()
            file_obj = request.FILES.get('file')
            if title and file_obj:
                EngineerDocument.objects.create(engineer=engineer, title=title, file=file_obj)
                messages.success(request, 'مدرک جدید ثبت شد.')
            else:
                messages.error(request, 'عنوان مدرک و فایل الزامی است.')
            return redirect(f'/engineers/{engineer.id}/?tab=docs')

        elif action == 'delete_document':
            if not request.user.has_perm_code('engineer_doc.delete'):
                return permission_denied_response(request, 'engineer_doc.delete')
            active_tab = 'docs'
            doc = get_object_or_404(EngineerDocument, pk=request.POST.get('doc_id'), engineer=engineer)
            title = doc.title
            doc.delete()
            messages.success(request, f'مدرک «{title}» حذف شد.')
            return redirect(f'/engineers/{engineer.id}/?tab=docs')

        elif action == 'toggle_active':
            if not request.user.has_perm_code('engineer.update'):
                return permission_denied_response(request, 'engineer.update')
            engineer.is_active = not engineer.is_active
            engineer.save()
            messages.success(request, 'وضعیت فعالیت مهندس به‌روزرسانی شد.')
            return redirect(f'/engineers/{engineer.id}/')

    contracts = list(
        EngineerContract.objects.filter(engineer=engineer)
        .select_related('agreement', 'agreement__employer', 'fiscal_year')
        .prefetch_related('payments')
    )
    for c in contracts:
        c.approved_progress = c.get_approved_progress()
        c.earned_amount = int(round(c.contract_amount * float(c.approved_progress) / 100.0))
        c.paid_total = c.payments.aggregate(s=Sum('paid_amount'))['s'] or 0
        c.remaining = c.earned_amount - c.paid_total

    return render(request, 'engineers/detail.html', {
        'engineer': engineer,
        'active_tab': active_tab,
        'contracts': contracts,
        'documents': engineer.documents.all(),
    })
