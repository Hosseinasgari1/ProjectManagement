from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect
from core.models import FiscalYear


class FiscalYearMiddleware:
    EXEMPT_PREFIXES = (
        '/accounts/',
        '/admin/',
        '/static/',
        '/media/',
        '/fiscal-year/select/',
        '/demo/reset/',
    )

    CLOSED_YEAR_WRITE_EXEMPT_PREFIXES = (
        '/fiscal-year/select/',
        '/fiscal-year/manage/',
        '/accounts/switch-role/',
        '/accounts/roles/',
        '/accounts/users/',
        '/accounts/logout/',
        '/accounts/login/',
        '/demo/reset/',
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.active_fiscal_year = None
        path = request.path

        if request.user.is_authenticated:
            fy_id = request.session.get('active_fiscal_year_id')
            if fy_id:
                fy = FiscalYear.objects.filter(pk=fy_id).first()
                if fy and request.user.can_access_fiscal_year(fy):
                    request.active_fiscal_year = fy
                else:
                    request.session.pop('active_fiscal_year_id', None)

            if not request.active_fiscal_year and not any(path.startswith(p) for p in self.EXEMPT_PREFIXES):
                return redirect('/fiscal-year/select/')

            if (
                request.active_fiscal_year
                and request.active_fiscal_year.is_closed
                and request.method in ('POST', 'PUT', 'PATCH', 'DELETE')
                and not any(path.startswith(p) for p in self.CLOSED_YEAR_WRITE_EXEMPT_PREFIXES)
            ):
                error_msg = 'این سال مالی بسته شده و فقط قابل مشاهده است.'
                if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                    return JsonResponse({'error': error_msg}, status=403)
                messages.error(request, error_msg)
                referer = request.META.get('HTTP_REFERER')
                return redirect(referer or '/')

        return self.get_response(request)
