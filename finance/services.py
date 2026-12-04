from collections import defaultdict
from decimal import Decimal
from django.db.models import Sum
from agreements.models import Agreement
from core.models import FiscalYear, SystemSetting
from engineers.models import EngineerContract


def compute_employer_statement(employer):
    vat_rate = SystemSetting.get_solo().vat_rate
    agreements = (
        Agreement.objects.filter(employer=employer)
        .select_related('county', 'fiscal_year')
        .prefetch_related('addendums', 'employer_invoices', 'employer_receipts')
        .order_by('id')
    )
    rows = []
    totals = {
        'effective_amount': 0,
        'earned_amount': 0,
        'vat_amount': 0,
        'requested_amount': 0,
        'received_amount': 0,
        'deductions': 0,
        'balance': 0,
    }

    for ag in agreements:
        eff_amt = ag.effective_amount
        prog = ag.get_approved_progress()
        earned = int(round(Decimal(eff_amt) * prog / Decimal('100')))
        requested = ag.employer_invoices.aggregate(s=Sum('requested_amount'))['s'] or 0
        receipt_aggs = ag.employer_receipts.aggregate(
            rec=Sum('received_amount'),
            ded=Sum('deductions'),
        )
        received = receipt_aggs['rec'] or 0
        deductions = receipt_aggs['ded'] or 0
        has_vat = prog >= Decimal('100.00')
        vat_amt = int(round(Decimal(eff_amt) * vat_rate / Decimal('100'))) if has_vat else 0
        balance = (earned + vat_amt) - (received + deductions)

        rows.append({
            'agreement': ag,
            'effective_amount': eff_amt,
            'progress': prog,
            'earned_amount': earned,
            'requested_amount': requested,
            'received_amount': received,
            'deductions': deductions,
            'has_vat': has_vat,
            'vat_rate': vat_rate,
            'vat_amount': vat_amt,
            'balance': balance,
        })

        totals['effective_amount'] += eff_amt
        totals['earned_amount'] += earned
        totals['vat_amount'] += vat_amt
        totals['requested_amount'] += requested
        totals['received_amount'] += received
        totals['deductions'] += deductions
        totals['balance'] += balance

    return {'rows': rows, 'totals': totals, 'vat_rate': vat_rate}


def compute_engineer_statement(engineer, fiscal_year_id=None, agreement_id=None, payment_status=None):
    qs = (
        EngineerContract.objects.filter(engineer=engineer)
        .select_related('agreement', 'agreement__employer', 'fiscal_year')
        .prefetch_related('payments')
        .order_by('id')
    )
    if fiscal_year_id:
        qs = qs.filter(fiscal_year_id=fiscal_year_id)
    if agreement_id:
        qs = qs.filter(agreement_id=agreement_id)

    rows = []
    totals = {
        'contract_amount': 0,
        'payable_amount': 0,
        'paid_amount': 0,
        'deductions': 0,
        'balance': 0,
    }

    for ec in qs:
        prog = ec.get_approved_progress()
        payable = int(round(Decimal(ec.contract_amount) * prog / Decimal('100')))
        payments = list(ec.payments.select_related('fiscal_year').order_by('payment_date', 'id'))
        paid = sum(p.paid_amount for p in payments)
        deductions = sum(p.deductions for p in payments)
        balance = payable - paid

        if payment_status == 'unpaid' and balance <= 0:
            continue
        if payment_status == 'settled' and balance > 0:
            continue

        rows.append({
            'contract': ec,
            'progress': prog,
            'payable_amount': payable,
            'payments': payments,
            'paid_amount': paid,
            'deductions': deductions,
            'balance': balance,
        })
        totals['contract_amount'] += ec.contract_amount
        totals['payable_amount'] += payable
        totals['paid_amount'] += paid
        totals['deductions'] += deductions
        totals['balance'] += balance

    return {'rows': rows, 'totals': totals}


def compute_revenue_balance(selected_fy: FiscalYear):
    prev_fy = FiscalYear.objects.filter(year__lt=selected_fy.year).order_by('-year').first()
    agreements = (
        Agreement.objects.filter(fiscal_year__year__lte=selected_fy.year)
        .select_related('employer', 'fiscal_year')
        .prefetch_related('addendums')
        .order_by('employer__name', 'id')
    )

    rows = []
    employer_subtotals = defaultdict(lambda: {'employer': None, 'curr_rev': 0, 'prev_rev': 0, 'cum_rev': 0, 'amount': 0})
    grand_totals = {
        'amount': 0,
        'cumulative_amount': 0,
        'rev_prev': 0,
        'rev_curr': 0,
    }

    for ag in agreements:
        amount_curr = ag.get_effective_amount_up_to(selected_fy)
        amount_prev = ag.get_effective_amount_up_to(prev_fy) if (prev_fy and ag.fiscal_year.year <= prev_fy.year) else 0

        p_total = ag.get_approved_progress(fiscal_year=selected_fy)
        p_prev = ag.get_approved_progress(fiscal_year=prev_fy) if (prev_fy and ag.fiscal_year.year <= prev_fy.year) else Decimal('0.00')
        p_curr = p_total - p_prev

        cumulative = int(round(Decimal(amount_curr) * p_total / Decimal('100')))
        rev_prev = int(round(Decimal(amount_prev) * p_prev / Decimal('100'))) if prev_fy else 0
        rev_curr = cumulative - rev_prev

        rows.append({
            'employer': ag.employer,
            'agreement': ag,
            'effective_amount': amount_curr,
            'p_prev': p_prev,
            'p_curr': p_curr,
            'p_total': p_total,
            'cumulative_amount': cumulative,
            'rev_prev': rev_prev,
            'rev_curr': rev_curr,
        })

        sub = employer_subtotals[ag.employer_id]
        sub['employer'] = ag.employer
        sub['amount'] += amount_curr
        sub['cum_rev'] += cumulative
        sub['prev_rev'] += rev_prev
        sub['curr_rev'] += rev_curr

        grand_totals['amount'] += amount_curr
        grand_totals['cumulative_amount'] += cumulative
        grand_totals['rev_prev'] += rev_prev
        grand_totals['rev_curr'] += rev_curr

    return {
        'rows': rows,
        'employer_subtotals': list(employer_subtotals.values()),
        'grand_totals': grand_totals,
        'prev_fy': prev_fy,
    }


def compute_cost_balance(selected_fy: FiscalYear, basis: str = 'engineer'):
    prev_fy = FiscalYear.objects.filter(year__lt=selected_fy.year).order_by('-year').first()
    contracts = (
        EngineerContract.objects.filter(fiscal_year__year__lte=selected_fy.year)
        .select_related('agreement', 'agreement__employer', 'engineer', 'fiscal_year')
        .order_by('agreement__employer__name', 'agreement__title', 'engineer__last_name')
    )

    rows = []
    by_engineer = defaultdict(lambda: {'label': '', 'contract_amount': 0, 'cumulative': 0, 'cost_prev': 0, 'cost_curr': 0})
    by_project = defaultdict(lambda: {'label': '', 'contract_amount': 0, 'cumulative': 0, 'cost_prev': 0, 'cost_curr': 0})
    by_employer = defaultdict(lambda: {'label': '', 'contract_amount': 0, 'cumulative': 0, 'cost_prev': 0, 'cost_curr': 0})
    grand_totals = {'contract_amount': 0, 'cumulative': 0, 'cost_prev': 0, 'cost_curr': 0}

    for ec in contracts:
        if basis == 'project':
            p_total = ec.agreement.get_approved_progress(fiscal_year=selected_fy)
            p_prev = ec.agreement.get_approved_progress(fiscal_year=prev_fy) if (prev_fy and ec.fiscal_year.year <= prev_fy.year) else Decimal('0.00')
        else:
            p_total = ec.get_approved_progress(fiscal_year=selected_fy)
            p_prev = ec.get_approved_progress(fiscal_year=prev_fy) if (prev_fy and ec.fiscal_year.year <= prev_fy.year) else Decimal('0.00')

        p_curr = p_total - p_prev
        cumulative = int(round(Decimal(ec.contract_amount) * p_total / Decimal('100')))
        cost_prev = int(round(Decimal(ec.contract_amount) * p_prev / Decimal('100'))) if prev_fy else 0
        cost_curr = cumulative - cost_prev

        rows.append({
            'employer': ec.agreement.employer,
            'agreement': ec.agreement,
            'engineer': ec.engineer,
            'contract': ec,
            'contract_amount': ec.contract_amount,
            'p_prev': p_prev,
            'p_curr': p_curr,
            'p_total': p_total,
            'cumulative': cumulative,
            'cost_prev': cost_prev,
            'cost_curr': cost_curr,
        })

        for bucket, key, label in [
            (by_engineer, ec.engineer_id, ec.engineer.full_name),
            (by_project, ec.agreement_id, ec.agreement.title),
            (by_employer, ec.agreement.employer_id, ec.agreement.employer.name),
        ]:
            b = bucket[key]
            b['label'] = label
            b['contract_amount'] += ec.contract_amount
            b['cumulative'] += cumulative
            b['cost_prev'] += cost_prev
            b['cost_curr'] += cost_curr

        grand_totals['contract_amount'] += ec.contract_amount
        grand_totals['cumulative'] += cumulative
        grand_totals['cost_prev'] += cost_prev
        grand_totals['cost_curr'] += cost_curr

    return {
        'rows': rows,
        'by_engineer': list(by_engineer.values()),
        'by_project': list(by_project.values()),
        'by_employer': list(by_employer.values()),
        'grand_totals': grand_totals,
        'prev_fy': prev_fy,
        'basis': basis,
    }
