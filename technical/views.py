from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.permissions import permission_denied_response
from activities.models import Notification
from agreements.models import Agreement
from technical.models import TechnicalReport


@login_required
def technical_report_review(request, pk):
    if not request.user.has_any_perm_code('technical_report.view', 'technical_report.approve'):
        return permission_denied_response(request, 'technical_report.view')

    report = get_object_or_404(
        TechnicalReport.objects.select_related(
            'agreement',
            'agreement__employer',
            'fiscal_year',
            'created_by',
            'reviewed_by',
        ).prefetch_related('engineer_progresses__engineer_contract__engineer__primary_specialty'),
        pk=pk,
    )
    current_approved_progress = report.agreement.get_approved_progress()

    if request.method == 'POST':
        if not request.user.has_perm_code('technical_report.approve'):
            return permission_denied_response(request, 'technical_report.approve')

        if report.fiscal_year.is_closed:
            messages.error(request, 'این سال مالی بسته شده و فقط قابل مشاهده است.')
            return redirect(f'/technical/reports/{report.id}/review/')

        decision = request.POST.get('decision')
        review_note = request.POST.get('review_note', '').strip()

        try:
            with transaction.atomic():
                if decision == 'approve':
                    if report.has_progress and report.project_progress_total is not None:
                        latest = report.agreement.get_approved_progress()
                        if report.project_progress_total < latest:
                            raise ValueError(
                                f'امکان تایید وجود ندارد؛ درصد گزارش ({report.project_progress_total}%) از پیشرفت تاییدشده فعلی ({latest}%) کمتر است.'
                            )
                    report.approval_status = TechnicalReport.ApprovalStatus.APPROVED
                    report.reviewed_by = request.user
                    report.reviewed_at = timezone.now()
                    report.review_note = review_note
                    report.save()

                    if report.project_progress_total == Decimal('100.00'):
                        agreement = report.agreement
                        agreement.status = Agreement.Status.COMPLETED
                        agreement._allow_status_completion = True
                        try:
                            agreement.save()
                        finally:
                            agreement._allow_status_completion = False

                    Notification.objects.filter(technical_report=report).update(is_read=True)
                    messages.success(request, 'گزارش با موفقیت تایید نهایی شد و درصد پیشرفت پروژه به‌روزرسانی گردید.')

                elif decision == 'reject':
                    report.approval_status = TechnicalReport.ApprovalStatus.REJECTED
                    report.reviewed_by = request.user
                    report.reviewed_at = timezone.now()
                    report.review_note = review_note
                    report.save()
                    Notification.objects.filter(technical_report=report).update(is_read=True)
                    messages.warning(request, 'گزارش فنی رد شد و درصد پیشرفت قطعی تغییری نکرد.')
                else:
                    raise ValueError('تصمیم نامعتبر است.')
        except Exception as exc:
            messages.error(request, f'{exc}')

        return redirect(f'/technical/reports/{report.id}/review/')

    return render(request, 'technical/review.html', {
        'report': report,
        'current_approved_progress': current_approved_progress,
        'engineer_progresses': report.engineer_progresses.all(),
    })
