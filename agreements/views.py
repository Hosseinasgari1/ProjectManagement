from decimal import Decimal, InvalidOperation
from io import BytesIO
import openpyxl
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.db.models.deletion import ProtectedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import get_users_with_perm, permission_denied_response, require_perm
from activities.models import ActivityLog, Notification
from agreements.models import Agreement, AgreementAddendum, ProjectDocument
from core.models import County, Employer, FiscalYear
from core.utils import normalize_digits, parse_date_input, to_jalali_str
from engineers.models import Engineer, EngineerContract
from finance.models import EmployerInvoice, EmployerReceipt, EngineerPayment
from technical.models import ReportEngineerProgress, TechnicalReport


@login_required
@require_perm('agreement.view')
def agreement_list(request):
    qs = Agreement.objects.select_related('employer', 'county', 'fiscal_year').prefetch_related('addendums')

    q = request.GET.get('q', '').strip()
    fy_id = request.GET.get('fiscal_year', '')
    county_id = request.GET.get('county', '')
    employer_id = request.GET.get('employer', '')
    status = request.GET.get('status', '')

    if q:
        qs = qs.filter(
            Q(file_code__icontains=q)
            | Q(title__icontains=q)
            | Q(agreement_number__icontains=q)
            | Q(subject__icontains=q)
            | Q(employer__name__icontains=q)
        )
    if fy_id:
        qs = qs.filter(fiscal_year_id=fy_id)
    if county_id:
        qs = qs.filter(county_id=county_id)
    if employer_id:
        qs = qs.filter(employer_id=employer_id)
    if status:
        qs = qs.filter(status=status)

    agreements = list(qs)
    for ag in agreements:
        ag.approved_progress = ag.get_approved_progress()

    if request.GET.get('export') == 'excel':
        if not request.user.has_perm_code('agreement.export'):
            return permission_denied_response(request, 'agreement.export')
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'توافقنامه‌ها'
        ws.sheet_view.rightToLeft = True
        headers = ['کد پرونده', 'سال مالی', 'نام توافقنامه', 'شماره توافقنامه', 'کارفرما', 'شهرستان', 'مبلغ موثر (ریال)', 'تاریخ پایان موثر', 'پیشرفت تاییدشده (%)', 'وضعیت']
        ws.append(headers)
        for ag in agreements:
            ws.append([
                ag.file_code,
                ag.fiscal_year.year,
                ag.title,
                ag.agreement_number,
                ag.employer.name,
                ag.county.name,
                ag.effective_amount,
                to_jalali_str(ag.effective_end_date),
                float(ag.approved_progress),
                ag.get_status_display(),
            ])
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        resp = HttpResponse(
            buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        resp['Content-Disposition'] = 'attachment; filename="agreements.xlsx"'
        return resp

    return render(request, 'agreements/list.html', {
        'agreements': agreements,
        'fiscal_years': FiscalYear.objects.all(),
        'counties': County.objects.all(),
        'employers': Employer.objects.all(),
        'filters': {
            'q': q,
            'fiscal_year': fy_id,
            'county': county_id,
            'employer': employer_id,
            'status': status,
        },
    })


@login_required
@require_perm('agreement.create')
def agreement_create(request):
    employers = Employer.objects.select_related('county').filter(is_active=True)
    counties = County.objects.all()
    active_fy = request.active_fiscal_year

    if request.method == 'POST':
        try:
            title = request.POST.get('title', '').strip()
            agreement_number = request.POST.get('agreement_number', '').strip()
            agreement_date = parse_date_input(request.POST.get('agreement_date'))
            employer = get_object_or_404(Employer, pk=request.POST.get('employer'))
            county = get_object_or_404(County, pk=request.POST.get('county'))
            subject = request.POST.get('subject', '').strip()
            initial_amount = int(normalize_digits(request.POST.get('initial_amount', '0')).replace(',', ''))
            duration = int(normalize_digits(request.POST.get('duration', '0')))
            duration_unit = request.POST.get('duration_unit', Agreement.DurationUnit.MONTH)
            start_date = parse_date_input(request.POST.get('start_date'))
            end_date = parse_date_input(request.POST.get('end_date'))
            secretariat_reg_number = request.POST.get('secretariat_reg_number', '').strip()
            secretariat_delivery_date = parse_date_input(request.POST.get('secretariat_delivery_date'))
            insurance_responsibility = request.POST.get('insurance_responsibility', Agreement.InsuranceResponsibility.EMPLOYER)
            main_file = request.FILES.get('main_file')
            description = request.POST.get('description', '').strip()

            if not all([title, agreement_number, agreement_date, subject, start_date, end_date, secretariat_reg_number, secretariat_delivery_date, main_file]):
                raise ValueError('لطفاً تمام فیلدهای اجباری و فایل اسکن توافقنامه را تکمیل کنید.')
            if initial_amount <= 0:
                raise ValueError('مبلغ کل اولیه باید بزرگتر از صفر باشد.')
            if duration <= 0:
                raise ValueError('مدت توافقنامه باید عدد مثبت باشد.')
            if end_date < start_date:
                raise ValueError('تاریخ پایان نمی‌تواند قبل از تاریخ شروع باشد.')

            ag = Agreement.objects.create(
                fiscal_year=active_fy,
                title=title,
                agreement_number=agreement_number,
                agreement_date=agreement_date,
                employer=employer,
                county=county,
                subject=subject,
                initial_amount=initial_amount,
                duration=duration,
                duration_unit=duration_unit,
                start_date=start_date,
                end_date=end_date,
                secretariat_reg_number=secretariat_reg_number,
                secretariat_delivery_date=secretariat_delivery_date,
                insurance_responsibility=insurance_responsibility,
                main_file=main_file,
                description=description,
            )
            messages.success(request, f'توافقنامه «{ag.title}» با کد پرونده {ag.file_code} ثبت شد.')
            return redirect(f'/agreements/{ag.id}/')
        except IntegrityError:
            messages.error(request, 'این شماره توافقنامه برای کارفرمای انتخاب‌شده قبلاً ثبت شده است.')
        except Exception as exc:
            messages.error(request, f'خطا در ثبت توافقنامه: {exc}')

    return render(request, 'agreements/create.html', {
        'employers': employers,
        'counties': counties,
        'active_fy': active_fy,
    })


@login_required
@require_perm('agreement.update')
def agreement_edit(request, pk):
    agreement = get_object_or_404(Agreement.objects.select_related('employer', 'county', 'fiscal_year'), pk=pk)
    employers = Employer.objects.select_related('county').all()
    counties = County.objects.all()

    if request.method == 'POST':
        try:
            title = request.POST.get('title', '').strip()
            agreement_number = request.POST.get('agreement_number', '').strip()
            agreement_date = parse_date_input(request.POST.get('agreement_date'))
            employer = get_object_or_404(Employer, pk=request.POST.get('employer'))
            county = get_object_or_404(County, pk=request.POST.get('county'))
            subject = request.POST.get('subject', '').strip()
            initial_amount = int(normalize_digits(request.POST.get('initial_amount', '0')).replace(',', ''))
            duration = int(normalize_digits(request.POST.get('duration', '0')))
            duration_unit = request.POST.get('duration_unit', Agreement.DurationUnit.MONTH)
            start_date = parse_date_input(request.POST.get('start_date'))
            end_date = parse_date_input(request.POST.get('end_date'))
            secretariat_reg_number = request.POST.get('secretariat_reg_number', '').strip()
            secretariat_delivery_date = parse_date_input(request.POST.get('secretariat_delivery_date'))
            insurance_responsibility = request.POST.get('insurance_responsibility', Agreement.InsuranceResponsibility.EMPLOYER)
            status = request.POST.get('status', agreement.status)
            main_file = request.FILES.get('main_file')
            description = request.POST.get('description', '').strip()

            if not all([title, agreement_number, agreement_date, subject, start_date, end_date, secretariat_reg_number, secretariat_delivery_date]):
                raise ValueError('لطفاً تمام فیلدهای اجباری را تکمیل کنید.')
            if initial_amount <= 0:
                raise ValueError('مبلغ کل اولیه باید بزرگتر از صفر باشد.')
            if duration <= 0:
                raise ValueError('مدت توافقنامه باید عدد مثبت باشد.')
            if end_date < start_date:
                raise ValueError('تاریخ پایان نمی‌تواند قبل از تاریخ شروع باشد.')

            agreement.title = title
            agreement.agreement_number = agreement_number
            agreement.agreement_date = agreement_date
            agreement.employer = employer
            agreement.county = county
            agreement.subject = subject
            agreement.initial_amount = initial_amount
            agreement.duration = duration
            agreement.duration_unit = duration_unit
            agreement.start_date = start_date
            agreement.end_date = end_date
            agreement.secretariat_reg_number = secretariat_reg_number
            agreement.secretariat_delivery_date = secretariat_delivery_date
            agreement.insurance_responsibility = insurance_responsibility
            if status in (Agreement.Status.IN_PROGRESS, Agreement.Status.COMPLETED):
                agreement.status = status
            if main_file:
                agreement.main_file = main_file
            agreement.description = description
            agreement.save()
            messages.success(request, f'توافقنامه «{agreement.title}» ویرایش شد.')
            return redirect(f'/agreements/{agreement.id}/')
        except ValidationError as exc:
            messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
        except IntegrityError:
            messages.error(request, 'این شماره توافقنامه برای کارفرمای انتخاب‌شده قبلاً ثبت شده است.')
        except Exception as exc:
            messages.error(request, f'خطا در ویرایش توافقنامه: {exc}')

    return render(request, 'agreements/edit.html', {
        'agreement': agreement,
        'employers': employers,
        'counties': counties,
    })


@login_required
@require_POST
@require_perm('agreement.delete')
def agreement_delete(request, pk):
    agreement = get_object_or_404(Agreement, pk=pk)
    title = agreement.title
    try:
        agreement.delete()
        messages.success(request, f'توافقنامه «{title}» حذف شد.')
        return redirect('/agreements/')
    except ValidationError as exc:
        messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
    except ProtectedError:
        messages.error(request, f'امکان حذف توافقنامه «{title}» به دلیل داشتن الحاقیه، قرارداد مهندس، گزارش فنی یا اسناد مالی وجود ندارد.')
    return redirect(f'/agreements/{agreement.id}/')


ACTION_PERM_MAP = {
    'add_addendum': 'addendum.create',
    'edit_addendum': 'addendum.update',
    'delete_addendum': 'addendum.delete',
    'add_document': 'project_doc.create',
    'delete_document': 'project_doc.delete',
    'add_engineer_contract': 'engineer_contract.create',
    'edit_engineer_contract': 'engineer_contract.update',
    'delete_engineer_contract': 'engineer_contract.delete',
    'add_technical_report': 'technical_report.create',
    'edit_technical_report': 'technical_report.update',
    'delete_technical_report': 'technical_report.delete',
    'add_invoice': 'invoice.create',
    'edit_invoice': 'invoice.update',
    'delete_invoice': 'invoice.delete',
    'add_receipt': 'receipt.create',
    'edit_receipt': 'receipt.update',
    'delete_receipt': 'receipt.delete',
    'add_engineer_payment': 'engineer_payment.create',
    'edit_engineer_payment': 'engineer_payment.update',
    'delete_engineer_payment': 'engineer_payment.delete',
    'add_activity': 'activity.create',
    'edit_activity': 'activity.update',
    'delete_activity': 'activity.delete',
}


@login_required
@require_perm('agreement.view')
def agreement_detail(request, pk):
    agreement = get_object_or_404(
        Agreement.objects.select_related('employer', 'county', 'fiscal_year'),
        pk=pk,
    )
    active_tab = request.GET.get('tab', 'info')
    active_fy = request.active_fiscal_year

    if request.method == 'POST':
        action = request.POST.get('action')
        required_perm = ACTION_PERM_MAP.get(action)
        if required_perm and not request.user.has_perm_code(required_perm):
            return permission_denied_response(request, required_perm)

        # ---- ADDENDUMS ----
        if action == 'add_addendum':
            active_tab = 'info'
            try:
                addendum_number = request.POST.get('addendum_number', '').strip()
                addendum_date = parse_date_input(request.POST.get('addendum_date'))
                new_total_amount = int(normalize_digits(request.POST.get('new_total_amount', '0')).replace(',', ''))
                new_duration = int(normalize_digits(request.POST.get('new_duration', '0')))
                new_end_date = parse_date_input(request.POST.get('new_end_date'))
                file_obj = request.FILES.get('file')
                description = request.POST.get('description', '').strip()

                if not all([addendum_number, addendum_date, new_end_date, file_obj]):
                    raise ValueError('شماره الحاقیه، تاریخ، تاریخ پایان جدید و فایل پیوست الزامی هستند.')
                if new_total_amount <= 0 or new_duration <= 0:
                    raise ValueError('مبلغ کل جدید و مدت جدید باید مثبت باشند.')

                AgreementAddendum.objects.create(
                    agreement=agreement,
                    fiscal_year=active_fy,
                    addendum_number=addendum_number,
                    addendum_date=addendum_date,
                    previous_amount=agreement.effective_amount,
                    new_total_amount=new_total_amount,
                    previous_end_date=agreement.effective_end_date,
                    new_duration=new_duration,
                    new_end_date=new_end_date,
                    file=file_obj,
                    description=description,
                )
                messages.success(request, f'الحاقیه شماره {addendum_number} با حفظ اسنپ‌شات نسخه قبلی ثبت شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=info')
            except Exception as exc:
                messages.error(request, f'خطا در ثبت الحاقیه: {exc}')

        elif action == 'edit_addendum':
            active_tab = 'info'
            try:
                ad = get_object_or_404(AgreementAddendum, pk=request.POST.get('addendum_id'), agreement=agreement)
                ad.addendum_number = request.POST.get('addendum_number', '').strip()
                ad.addendum_date = parse_date_input(request.POST.get('addendum_date'))
                ad.new_total_amount = int(normalize_digits(request.POST.get('new_total_amount', '0')).replace(',', ''))
                ad.new_duration = int(normalize_digits(request.POST.get('new_duration', '0')))
                ad.new_end_date = parse_date_input(request.POST.get('new_end_date'))
                ad.description = request.POST.get('description', '').strip()
                if request.FILES.get('file'):
                    ad.file = request.FILES.get('file')
                if not ad.addendum_number or not ad.addendum_date or not ad.new_end_date or ad.new_total_amount <= 0 or ad.new_duration <= 0:
                    raise ValueError('مقادیر الحاقیه معتبر نیستند.')
                ad.save()
                messages.success(request, f'الحاقیه شماره {ad.addendum_number} ویرایش شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=info')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except Exception as exc:
                messages.error(request, f'خطا در ویرایش الحاقیه: {exc}')

        elif action == 'delete_addendum':
            active_tab = 'info'
            try:
                ad = get_object_or_404(AgreementAddendum, pk=request.POST.get('addendum_id'), agreement=agreement)
                num = ad.addendum_number
                ad.delete()
                messages.success(request, f'الحاقیه شماره {num} حذف شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=info')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except ProtectedError:
                messages.error(request, 'امکان حذف این الحاقیه به دلیل وابستگی رکوردها وجود ندارد.')

        # ---- DOCUMENTS ----
        elif action == 'add_document':
            active_tab = 'docs'
            try:
                title = request.POST.get('title', '').strip()
                category = request.POST.get('category', ProjectDocument.Category.OTHER)
                file_obj = request.FILES.get('file')
                if not title or not file_obj:
                    raise ValueError('عنوان سند و فایل الزامی هستند.')
                ProjectDocument.objects.create(
                    agreement=agreement,
                    category=category,
                    title=title,
                    file=file_obj,
                    uploaded_by=request.user,
                )
                messages.success(request, 'سند جدید در آرشیو پرونده ثبت شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=docs')
            except Exception as exc:
                messages.error(request, f'خطا در بارگذاری سند: {exc}')

        elif action == 'delete_document':
            active_tab = 'docs'
            doc = get_object_or_404(ProjectDocument, pk=request.POST.get('doc_id'), agreement=agreement)
            title = doc.title
            doc.delete()
            messages.success(request, f'سند «{title}» حذف شد.')
            return redirect(f'/agreements/{agreement.id}/?tab=docs')

        # ---- ENGINEER CONTRACTS ----
        elif action == 'add_engineer_contract':
            active_tab = 'engineers'
            try:
                engineer = get_object_or_404(Engineer, pk=request.POST.get('engineer_id'))
                contract_number = request.POST.get('contract_number', '').strip()
                title = request.POST.get('title', '').strip()
                contract_amount = int(normalize_digits(request.POST.get('contract_amount', '0')).replace(',', ''))
                contract_date = parse_date_input(request.POST.get('contract_date'))
                start_date = parse_date_input(request.POST.get('start_date'))
                end_date = parse_date_input(request.POST.get('end_date'))
                insurance = request.POST.get('insurance_responsibility', EngineerContract.InsuranceResponsibility.CONSULTANT)

                if not all([contract_number, title, contract_date, start_date, end_date]):
                    raise ValueError('تمام فیلدهای قرارداد مهندس الزامی هستند.')
                if contract_amount <= 0:
                    raise ValueError('مبلغ قرارداد باید مثبت باشد.')
                if end_date < start_date:
                    raise ValueError('تاریخ پایان قرارداد نمی‌تواند قبل از تاریخ شروع باشد.')

                EngineerContract.objects.create(
                    agreement=agreement,
                    engineer=engineer,
                    fiscal_year=active_fy,
                    contract_number=contract_number,
                    title=title,
                    contract_amount=contract_amount,
                    contract_date=contract_date,
                    start_date=start_date,
                    end_date=end_date,
                    insurance_responsibility=insurance,
                )
                messages.success(request, f'قرارداد مهندس {engineer.full_name} با موفقیت ثبت شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=engineers')
            except Exception as exc:
                messages.error(request, f'خطا در ثبت قرارداد مهندس: {exc}')

        elif action == 'edit_engineer_contract':
            active_tab = 'engineers'
            try:
                ec = get_object_or_404(EngineerContract, pk=request.POST.get('contract_id'), agreement=agreement)
                ec.contract_number = request.POST.get('contract_number', '').strip()
                ec.title = request.POST.get('title', '').strip()
                ec.contract_amount = int(normalize_digits(request.POST.get('contract_amount', '0')).replace(',', ''))
                ec.contract_date = parse_date_input(request.POST.get('contract_date'))
                ec.start_date = parse_date_input(request.POST.get('start_date'))
                ec.end_date = parse_date_input(request.POST.get('end_date'))
                ec.insurance_responsibility = request.POST.get('insurance_responsibility', ec.insurance_responsibility)
                status = request.POST.get('status', ec.status)
                if status in (EngineerContract.Status.ACTIVE, EngineerContract.Status.FINISHED, EngineerContract.Status.TERMINATED):
                    ec.status = status
                if not all([ec.contract_number, ec.title, ec.contract_date, ec.start_date, ec.end_date]) or ec.contract_amount <= 0:
                    raise ValueError('فیلدهای قرارداد معتبر نیستند.')
                if ec.end_date < ec.start_date:
                    raise ValueError('تاریخ پایان نمی‌تواند قبل از شروع باشد.')
                ec.save()
                messages.success(request, f'قرارداد {ec.contract_number} ویرایش شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=engineers')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except Exception as exc:
                messages.error(request, f'خطا در ویرایش قرارداد: {exc}')

        elif action == 'delete_engineer_contract':
            active_tab = 'engineers'
            try:
                ec = get_object_or_404(EngineerContract, pk=request.POST.get('contract_id'), agreement=agreement)
                num = ec.contract_number
                ec.delete()
                messages.success(request, f'قرارداد {num} حذف شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=engineers')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except ProtectedError:
                messages.error(request, 'امکان حذف این قرارداد به دلیل داشتن گزارش پیشرفت یا پرداختی وجود ندارد.')

        # ---- TECHNICAL REPORTS ----
        elif action == 'add_technical_report':
            active_tab = 'technical'
            try:
                with transaction.atomic():
                    title = request.POST.get('title', '').strip()
                    description = request.POST.get('description', '').strip()
                    report_date = parse_date_input(request.POST.get('report_date'))
                    attachment = request.FILES.get('attachment')
                    has_progress = request.POST.get('has_progress') == 'on'

                    if not all([title, description, report_date]):
                        raise ValueError('عنوان، شرح گزارش و تاریخ گزارش الزامی هستند.')

                    if not has_progress:
                        TechnicalReport.objects.create(
                            agreement=agreement,
                            fiscal_year=active_fy,
                            created_by=request.user,
                            title=title,
                            description=description,
                            report_date=report_date,
                            attachment=attachment,
                            has_progress=False,
                            approval_status=TechnicalReport.ApprovalStatus.NOT_REQUIRED,
                        )
                        messages.success(request, 'گزارش فنی عادی (بدون پیشرفت) ثبت شد.')
                        return redirect(f'/agreements/{agreement.id}/?tab=technical')

                    raw_prog = normalize_digits(request.POST.get('project_progress_total', ''))
                    try:
                        project_progress = Decimal(raw_prog)
                    except (InvalidOperation, TypeError):
                        raise ValueError('لطفاً درصد پیشرفت کل طرح را به صورت عددی معتبر وارد کنید.')

                    if project_progress < 0 or project_progress > 100:
                        raise ValueError('درصد پیشرفت کل باید بین ۰ تا ۱۰۰ باشد.')

                    last_approved = agreement.get_approved_progress()
                    if project_progress < last_approved:
                        raise ValueError(
                            f'خطای قفل کاهشی (Monotonic): درصد پیشرفت جدید ({project_progress}٪) نمی‌تواند از آخرین پیشرفت تاییدشده طرح ({last_approved}٪) کمتر باشد.'
                        )

                    report = TechnicalReport.objects.create(
                        agreement=agreement,
                        fiscal_year=active_fy,
                        created_by=request.user,
                        title=title,
                        description=description,
                        report_date=report_date,
                        attachment=attachment,
                        has_progress=True,
                        project_progress_total=project_progress,
                        approval_status=TechnicalReport.ApprovalStatus.PENDING,
                    )

                    contracts = agreement.engineer_contracts.select_related('engineer').all()
                    for ec in contracts:
                        field_key = f'eng_prog_{ec.id}'
                        val_str = normalize_digits(request.POST.get(field_key, ''))
                        if val_str != '':
                            try:
                                eng_prog = Decimal(val_str)
                            except (InvalidOperation, TypeError):
                                raise ValueError(f'درصد پیشرفت نامعتبر برای {ec.engineer.full_name}.')
                            if eng_prog < 0 or eng_prog > 100:
                                raise ValueError(f'درصد پیشرفت {ec.engineer.full_name} باید بین ۰ تا ۱۰۰ باشد.')
                            last_eng = ec.get_approved_progress()
                            if eng_prog < last_eng:
                                raise ValueError(
                                    f'پیشرفت {ec.engineer.full_name} ({eng_prog}٪) نمی‌تواند از آخرین درصد تاییدشده ({last_eng}٪) کمتر باشد.'
                                )
                            ReportEngineerProgress.objects.create(
                                technical_report=report,
                                engineer_contract=ec,
                                progress_total=eng_prog,
                            )

                    # Notify all users who have technical_report.approve permission
                    approvers = get_users_with_perm('technical_report.approve')
                    for mgr in approvers:
                        Notification.objects.create(
                            recipient=mgr,
                            agreement=agreement,
                            technical_report=report,
                            notif_type=Notification.NotifType.REPORT_APPROVAL,
                            title=f'گزارش پیشرفت منتظر تایید: {agreement.title}',
                            message=f'گزارش «{report.title}» با پیشرفت {project_progress}% برای توافقنامه {agreement.file_code} ثبت و ارسال شد.',
                        )

                    messages.success(request, 'گزارش پیشرفت ثبت و جهت تایید به کارتابل تاییدکنندگان ارسال شد.')
                    return redirect(f'/agreements/{agreement.id}/?tab=technical')
            except Exception as exc:
                messages.error(request, f'{exc}')

        elif action == 'edit_technical_report':
            active_tab = 'technical'
            try:
                tr = get_object_or_404(TechnicalReport, pk=request.POST.get('report_id'), agreement=agreement)
                title = request.POST.get('title', '').strip()
                description = request.POST.get('description', '').strip()
                report_date = parse_date_input(request.POST.get('report_date'))
                if not all([title, description, report_date]):
                    raise ValueError('عنوان، شرح و تاریخ گزارش الزامی هستند.')
                tr.title = title
                tr.description = description
                tr.report_date = report_date
                if request.FILES.get('attachment'):
                    tr.attachment = request.FILES.get('attachment')
                tr.save()
                messages.success(request, f'گزارش «{tr.title}» ویرایش شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=technical')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except Exception as exc:
                messages.error(request, f'خطا در ویرایش گزارش: {exc}')

        elif action == 'delete_technical_report':
            active_tab = 'technical'
            try:
                tr = get_object_or_404(TechnicalReport, pk=request.POST.get('report_id'), agreement=agreement)
                title = tr.title
                tr.delete()
                messages.success(request, f'گزارش «{title}» حذف شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=technical')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except ProtectedError:
                messages.error(request, 'امکان حذف این گزارش به دلیل وابستگی رکوردها وجود ندارد.')

        # ---- FINANCE: INVOICES, RECEIPTS, ENGINEER PAYMENTS ----
        elif action == 'add_invoice':
            active_tab = 'finance'
            try:
                invoice_number = request.POST.get('invoice_number', '').strip()
                invoice_date = parse_date_input(request.POST.get('invoice_date'))
                requested_amount = int(normalize_digits(request.POST.get('requested_amount', '0')).replace(',', ''))
                deductions = int(normalize_digits(request.POST.get('deductions', '0') or '0').replace(',', ''))
                description = request.POST.get('description', '').strip()
                if not invoice_number or not invoice_date or requested_amount <= 0:
                    raise ValueError('شماره درخواست، تاریخ و مبلغ مثبت الزامی هستند.')
                EmployerInvoice.objects.create(
                    agreement=agreement,
                    fiscal_year=active_fy,
                    invoice_number=invoice_number,
                    invoice_date=invoice_date,
                    requested_amount=requested_amount,
                    deductions=deductions,
                    description=description,
                )
                messages.success(request, 'صورت‌وضعیت / درخواست وجه از شهرداری ثبت شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=finance')
            except Exception as exc:
                messages.error(request, f'خطا در ثبت درخواست وجه: {exc}')

        elif action == 'edit_invoice':
            active_tab = 'finance'
            try:
                inv = get_object_or_404(EmployerInvoice, pk=request.POST.get('invoice_id'), agreement=agreement)
                inv.invoice_number = request.POST.get('invoice_number', '').strip()
                inv.invoice_date = parse_date_input(request.POST.get('invoice_date'))
                inv.requested_amount = int(normalize_digits(request.POST.get('requested_amount', '0')).replace(',', ''))
                inv.deductions = int(normalize_digits(request.POST.get('deductions', '0') or '0').replace(',', ''))
                inv.description = request.POST.get('description', '').strip()
                if not inv.invoice_number or not inv.invoice_date or inv.requested_amount <= 0:
                    raise ValueError('اطلاعات درخواست وجه نامعتبر است.')
                inv.save()
                messages.success(request, f'درخواست وجه {inv.invoice_number} ویرایش شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=finance')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except Exception as exc:
                messages.error(request, f'خطا در ویرایش درخواست وجه: {exc}')

        elif action == 'delete_invoice':
            active_tab = 'finance'
            try:
                inv = get_object_or_404(EmployerInvoice, pk=request.POST.get('invoice_id'), agreement=agreement)
                num = inv.invoice_number
                inv.delete()
                messages.success(request, f'درخواست وجه {num} حذف شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=finance')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except ProtectedError:
                messages.error(request, 'امکان حذف این صورت‌وضعیت به دلیل اتصال دریافتی وجود ندارد.')

        elif action == 'add_receipt':
            active_tab = 'finance'
            try:
                invoice_id = request.POST.get('invoice_id') or None
                invoice = EmployerInvoice.objects.filter(pk=invoice_id, agreement=agreement).first() if invoice_id else None
                received_amount = int(normalize_digits(request.POST.get('received_amount', '0')).replace(',', ''))
                receipt_date = parse_date_input(request.POST.get('receipt_date'))
                deductions = int(normalize_digits(request.POST.get('deductions', '0') or '0').replace(',', ''))
                reference_number = request.POST.get('reference_number', '').strip()
                description = request.POST.get('description', '').strip()
                if not receipt_date or received_amount <= 0:
                    raise ValueError('تاریخ دریافت و مبلغ مثبت الزامی هستند.')
                EmployerReceipt.objects.create(
                    agreement=agreement,
                    fiscal_year=active_fy,
                    invoice=invoice,
                    received_amount=received_amount,
                    receipt_date=receipt_date,
                    deductions=deductions,
                    reference_number=reference_number,
                    description=description,
                )
                messages.success(request, 'دریافتی از کارفرما ثبت شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=finance')
            except Exception as exc:
                messages.error(request, f'خطا در ثبت دریافتی: {exc}')

        elif action == 'edit_receipt':
            active_tab = 'finance'
            try:
                rec = get_object_or_404(EmployerReceipt, pk=request.POST.get('receipt_id'), agreement=agreement)
                invoice_id = request.POST.get('invoice_id') or None
                rec.invoice = EmployerInvoice.objects.filter(pk=invoice_id, agreement=agreement).first() if invoice_id else None
                rec.received_amount = int(normalize_digits(request.POST.get('received_amount', '0')).replace(',', ''))
                rec.receipt_date = parse_date_input(request.POST.get('receipt_date'))
                rec.deductions = int(normalize_digits(request.POST.get('deductions', '0') or '0').replace(',', ''))
                rec.reference_number = request.POST.get('reference_number', '').strip()
                rec.description = request.POST.get('description', '').strip()
                if not rec.receipt_date or rec.received_amount <= 0:
                    raise ValueError('اطلاعات دریافتی نامعتبر است.')
                rec.save()
                messages.success(request, 'دریافتی ویرایش شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=finance')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except Exception as exc:
                messages.error(request, f'خطا در ویرایش دریافتی: {exc}')

        elif action == 'delete_receipt':
            active_tab = 'finance'
            try:
                rec = get_object_or_404(EmployerReceipt, pk=request.POST.get('receipt_id'), agreement=agreement)
                rec.delete()
                messages.success(request, 'دریافتی حذف شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=finance')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))

        elif action == 'add_engineer_payment':
            active_tab = 'finance'
            try:
                ec = get_object_or_404(EngineerContract, pk=request.POST.get('engineer_contract_id'), agreement=agreement)
                paid_amount = int(normalize_digits(request.POST.get('paid_amount', '0')).replace(',', ''))
                payment_date = parse_date_input(request.POST.get('payment_date'))
                deductions = int(normalize_digits(request.POST.get('deductions', '0') or '0').replace(',', ''))
                reference_number = request.POST.get('reference_number', '').strip()
                description = request.POST.get('description', '').strip()
                if not payment_date or paid_amount <= 0:
                    raise ValueError('تاریخ پرداخت و مبلغ مثبت الزامی هستند.')
                EngineerPayment.objects.create(
                    engineer_contract=ec,
                    fiscal_year=active_fy,
                    paid_amount=paid_amount,
                    payment_date=payment_date,
                    deductions=deductions,
                    reference_number=reference_number,
                    description=description,
                )
                messages.success(request, f'پرداخت به {ec.engineer.full_name} ثبت شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=finance')
            except Exception as exc:
                messages.error(request, f'خطا در ثبت پرداخت: {exc}')

        elif action == 'edit_engineer_payment':
            active_tab = 'finance'
            try:
                pay = get_object_or_404(EngineerPayment, pk=request.POST.get('payment_id'), engineer_contract__agreement=agreement)
                pay.paid_amount = int(normalize_digits(request.POST.get('paid_amount', '0')).replace(',', ''))
                pay.payment_date = parse_date_input(request.POST.get('payment_date'))
                pay.deductions = int(normalize_digits(request.POST.get('deductions', '0') or '0').replace(',', ''))
                pay.reference_number = request.POST.get('reference_number', '').strip()
                pay.description = request.POST.get('description', '').strip()
                if not pay.payment_date or pay.paid_amount <= 0:
                    raise ValueError('اطلاعات پرداختی نامعتبر است.')
                pay.save()
                messages.success(request, 'پرداختی به مهندس ویرایش شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=finance')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except Exception as exc:
                messages.error(request, f'خطا در ویرایش پرداختی: {exc}')

        elif action == 'delete_engineer_payment':
            active_tab = 'finance'
            try:
                pay = get_object_or_404(EngineerPayment, pk=request.POST.get('payment_id'), engineer_contract__agreement=agreement)
                pay.delete()
                messages.success(request, 'پرداختی به مهندس حذف شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=finance')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))

        # ---- ACTIVITIES ----
        elif action == 'add_activity':
            active_tab = 'activities'
            try:
                category = request.POST.get('category', ActivityLog.Category.TECHNICAL)
                description = request.POST.get('description', '').strip()
                needs_followup = request.POST.get('needs_followup') == 'on'
                if not description:
                    raise ValueError('شرح فعالیت نمی‌تواند خالی باشد.')
                ActivityLog.objects.create(
                    agreement=agreement,
                    fiscal_year=active_fy,
                    category=category,
                    description=description,
                    needs_followup=needs_followup,
                    created_by=request.user,
                )
                messages.success(request, 'فعالیت جدید در دفتر پیگیری‌ها ثبت شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=activities')
            except Exception as exc:
                messages.error(request, f'خطا در ثبت فعالیت: {exc}')

        elif action == 'edit_activity':
            active_tab = 'activities'
            try:
                act = get_object_or_404(ActivityLog, pk=request.POST.get('activity_id'), agreement=agreement)
                act.category = request.POST.get('category', act.category)
                act.description = request.POST.get('description', '').strip()
                act.needs_followup = request.POST.get('needs_followup') == 'on'
                if not act.description:
                    raise ValueError('شرح فعالیت نمی‌تواند خالی باشد.')
                act.save()
                messages.success(request, 'فعالیت ویرایش شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=activities')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))
            except Exception as exc:
                messages.error(request, f'خطا در ویرایش فعالیت: {exc}')

        elif action == 'delete_activity':
            active_tab = 'activities'
            try:
                act = get_object_or_404(ActivityLog, pk=request.POST.get('activity_id'), agreement=agreement)
                act.delete()
                messages.success(request, 'فعالیت حذف شد.')
                return redirect(f'/agreements/{agreement.id}/?tab=activities')
            except ValidationError as exc:
                messages.error(request, exc.messages[0] if hasattr(exc, 'messages') and exc.messages else str(exc))

    addendums = agreement.addendums.select_related('fiscal_year').all()
    documents = agreement.documents.select_related('uploaded_by').all()
    engineer_contracts = list(agreement.engineer_contracts.select_related('engineer', 'engineer__primary_specialty', 'fiscal_year').all())
    for ec in engineer_contracts:
        ec.approved_progress = ec.get_approved_progress()

    technical_reports = agreement.technical_reports.select_related('created_by', 'reviewed_by', 'fiscal_year').prefetch_related('engineer_progresses__engineer_contract__engineer').all()
    invoices = agreement.employer_invoices.select_related('fiscal_year').all()
    receipts = agreement.employer_receipts.select_related('fiscal_year', 'invoice').all()
    eng_payments = EngineerPayment.objects.filter(engineer_contract__agreement=agreement).select_related('engineer_contract__engineer', 'fiscal_year')
    activities = agreement.activities.select_related('created_by', 'fiscal_year').all()

    total_invoiced = invoices.aggregate(s=Sum('requested_amount'))['s'] or 0
    total_received = receipts.aggregate(s=Sum('received_amount'))['s'] or 0
    total_paid_to_eng = eng_payments.aggregate(s=Sum('paid_amount'))['s'] or 0

    history_entries = []
    for h in agreement.history.select_related('history_user').all():
        history_entries.append({
            'date': h.history_date,
            'user': h.history_user,
            'model': 'توافقنامه',
            'type': h.get_history_type_display(),
            'summary': f"کد {h.file_code} | مبلغ اولیه: {h.initial_amount:,} ریال | وضعیت: {h.status}",
        })
    for ad in addendums:
        for h in ad.history.select_related('history_user').all():
            history_entries.append({
                'date': h.history_date,
                'user': h.history_user,
                'model': 'الحاقیه',
                'type': h.get_history_type_display(),
                'summary': f"شماره {h.addendum_number} | مبلغ قبلی {h.previous_amount:,} -> جدید {h.new_total_amount:,} ریال",
            })
    for tr in technical_reports:
        for h in tr.history.select_related('history_user').all():
            history_entries.append({
                'date': h.history_date,
                'user': h.history_user,
                'model': 'گزارش فنی',
                'type': h.get_history_type_display(),
                'summary': f"{h.title} | وضعیت: {h.approval_status} | پیشرفت: {h.project_progress_total or '—'}%",
            })
    history_entries.sort(key=lambda x: x['date'], reverse=True)

    return render(request, 'agreements/detail.html', {
        'agreement': agreement,
        'active_tab': active_tab,
        'approved_progress': agreement.get_approved_progress(),
        'addendums': addendums,
        'documents': documents,
        'engineer_contracts': engineer_contracts,
        'all_engineers': Engineer.objects.filter(is_active=True).select_related('primary_specialty'),
        'technical_reports': technical_reports,
        'invoices': invoices,
        'receipts': receipts,
        'eng_payments': eng_payments,
        'total_invoiced': total_invoiced,
        'total_received': total_received,
        'total_paid_to_eng': total_paid_to_eng,
        'activities': activities,
        'history_entries': history_entries,
    })
