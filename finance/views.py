from io import BytesIO
import openpyxl
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render

from accounts.permissions import permission_denied_response, require_perm
from agreements.models import Agreement
from core.models import Employer, FiscalYear
from engineers.models import Engineer
from finance.services import (
    compute_cost_balance,
    compute_employer_statement,
    compute_engineer_statement,
    compute_revenue_balance,
)


def _excel_response(filename: str, sheet_title: str, headers: list, data_rows: list):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]
    ws.sheet_view.rightToLeft = True
    ws.append(headers)
    for row in data_rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    resp = HttpResponse(
        buf.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    resp['Content-Disposition'] = f'attachment; filename="{filename}"'
    return resp


@login_required
@require_perm('report.employer_statement')
def employer_statement_view(request):
    employers = Employer.objects.select_related('county').all()
    employer_id = request.GET.get('employer')
    selected_employer = (
        employers.filter(pk=employer_id).first()
        if employer_id
        else employers.filter(agreements__isnull=False).distinct().first() or employers.first()
    )

    report = compute_employer_statement(selected_employer) if selected_employer else None

    if request.GET.get('export') == 'excel' and report:
        if not request.user.has_perm_code('report.export'):
            return permission_denied_response(request, 'report.export')
        headers = ['نام طرح', 'مبلغ کل موثر (ریال)', 'پیشرفت تاییدشده (%)', 'مبلغ متناسب با پیشرفت', 'مبلغ درخواست‌شده', 'مبلغ دریافتی', 'کسورات دریافتی', 'مانده مطالبات']
        excel_rows = []
        for r in report['rows']:
            excel_rows.append([
                r['agreement'].title,
                r['effective_amount'],
                float(r['progress']),
                r['earned_amount'],
                r['requested_amount'],
                r['received_amount'],
                r['deductions'],
                r['balance'],
            ])
            if r['has_vat']:
                excel_rows.append([
                    f"مالیات بر ارزش افزوده ({r['vat_rate']}%) - {r['agreement'].title}",
                    '',
                    '',
                    r['vat_amount'],
                    '',
                    '',
                    '',
                    r['vat_amount'],
                ])
        t = report['totals']
        excel_rows.append(['جمع کل', t['effective_amount'], '', t['earned_amount'] + t['vat_amount'], t['requested_amount'], t['received_amount'], t['deductions'], t['balance']])
        return _excel_response('employer_statement.xlsx', 'صورتحساب کارفرما', headers, excel_rows)

    return render(request, 'finance/employer_statement.html', {
        'employers': employers,
        'selected_employer': selected_employer,
        'report': report,
    })


@login_required
@require_perm('report.engineer_statement')
def engineer_statement_view(request):
    engineers = Engineer.objects.select_related('primary_specialty').all()
    engineer_id = request.GET.get('engineer')
    selected_engineer = engineers.filter(pk=engineer_id).first() if engineer_id else engineers.first()
    fiscal_year_id = request.GET.get('fiscal_year', '')
    agreement_id = request.GET.get('agreement', '')
    payment_status = request.GET.get('payment_status', '')

    report = (
        compute_engineer_statement(
            selected_engineer,
            fiscal_year_id=fiscal_year_id or None,
            agreement_id=agreement_id or None,
            payment_status=payment_status or None,
        )
        if selected_engineer
        else None
    )

    if request.GET.get('export') == 'excel' and report:
        if not request.user.has_perm_code('report.export'):
            return permission_denied_response(request, 'report.export')
        headers = ['شماره قرارداد', 'نام طرح', 'موضوع فعالیت', 'مبلغ قرارداد (ریال)', 'پیشرفت (%)', 'مبلغ قابل پرداخت', 'مبلغ پرداخت‌شده', 'کسورات', 'مانده مطالبات']
        excel_rows = []
        for r in report['rows']:
            excel_rows.append([
                r['contract'].contract_number,
                r['contract'].agreement.title,
                r['contract'].title,
                r['contract'].contract_amount,
                float(r['progress']),
                r['payable_amount'],
                r['paid_amount'],
                r['deductions'],
                r['balance'],
            ])
        t = report['totals']
        excel_rows.append(['جمع کل', '', '', t['contract_amount'], '', t['payable_amount'], t['paid_amount'], t['deductions'], t['balance']])
        return _excel_response('engineer_statement.xlsx', 'صورتحساب مهندس', headers, excel_rows)

    return render(request, 'finance/engineer_statement.html', {
        'engineers': engineers,
        'selected_engineer': selected_engineer,
        'fiscal_years': FiscalYear.objects.all(),
        'agreements': Agreement.objects.all(),
        'filters': {
            'fiscal_year': fiscal_year_id,
            'agreement': agreement_id,
            'payment_status': payment_status,
        },
        'report': report,
    })


@login_required
@require_perm('report.revenue_balance')
def revenue_balance_view(request):
    fiscal_years = FiscalYear.objects.all().order_by('-year')
    fy_id = request.GET.get('fiscal_year')
    selected_fy = fiscal_years.filter(pk=fy_id).first() if fy_id else request.active_fiscal_year
    report = compute_revenue_balance(selected_fy) if selected_fy else None

    if request.GET.get('export') == 'excel' and report:
        if not request.user.has_perm_code('report.export'):
            return permission_denied_response(request, 'report.export')
        headers = [
            'نام کارفرما',
            'نام طرح',
            'مبلغ کل توافقنامه (ریال)',
            'پیشرفت سال‌های قبل (%)',
            'پیشرفت سال جاری (%)',
            'جمع کل پیشرفت (%)',
            'مبلغ متناسب با پیشرفت کل',
            'درآمد شناسایی‌شده سال قبل',
            'درآمد شناسایی‌شده سال جاری',
        ]
        excel_rows = []
        for r in report['rows']:
            excel_rows.append([
                r['employer'].name,
                r['agreement'].title,
                r['effective_amount'],
                float(r['p_prev']),
                float(r['p_curr']),
                float(r['p_total']),
                r['cumulative_amount'],
                r['rev_prev'],
                r['rev_curr'],
            ])
        g = report['grand_totals']
        excel_rows.append(['جمع کل سازمان', '', g['amount'], '', '', '', g['cumulative_amount'], g['rev_prev'], g['rev_curr']])
        return _excel_response('revenue_balance.xlsx', f'بیلان درآمد {selected_fy.year}', headers, excel_rows)

    return render(request, 'finance/revenue_balance.html', {
        'fiscal_years': fiscal_years,
        'selected_fy': selected_fy,
        'report': report,
    })


@login_required
@require_perm('report.cost_balance')
def cost_balance_view(request):
    fiscal_years = FiscalYear.objects.all().order_by('-year')
    fy_id = request.GET.get('fiscal_year')
    selected_fy = fiscal_years.filter(pk=fy_id).first() if fy_id else request.active_fiscal_year
    basis = request.GET.get('basis', 'engineer')
    if basis not in ('engineer', 'project'):
        basis = 'engineer'

    report = compute_cost_balance(selected_fy, basis=basis) if selected_fy else None

    if request.GET.get('export') == 'excel' and report:
        if not request.user.has_perm_code('report.export'):
            return permission_denied_response(request, 'report.export')
        headers = [
            'نام کارفرما',
            'نام طرح',
            'نام مهندس',
            'مبلغ قرارداد مهندس (ریال)',
            'پیشرفت سال‌های قبل (%)',
            'پیشرفت سال جاری (%)',
            'جمع کل پیشرفت (%)',
            'مبلغ متناسب با پیشرفت کل',
            'هزینه شناسایی‌شده سال قبل',
            'هزینه شناسایی‌شده سال جاری',
        ]
        excel_rows = []
        for r in report['rows']:
            excel_rows.append([
                r['employer'].name,
                r['agreement'].title,
                r['engineer'].full_name,
                r['contract_amount'],
                float(r['p_prev']),
                float(r['p_curr']),
                float(r['p_total']),
                r['cumulative'],
                r['cost_prev'],
                r['cost_curr'],
            ])
        g = report['grand_totals']
        excel_rows.append(['جمع کل سازمان', '', '', g['contract_amount'], '', '', '', g['cumulative'], g['cost_prev'], g['cost_curr']])
        return _excel_response('cost_balance.xlsx', f'بیلان هزینه {selected_fy.year}', headers, excel_rows)

    return render(request, 'finance/cost_balance.html', {
        'fiscal_years': fiscal_years,
        'selected_fy': selected_fy,
        'basis': basis,
        'report': report,
    })
