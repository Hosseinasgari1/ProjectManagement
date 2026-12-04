from datetime import timedelta
from decimal import Decimal
from io import BytesIO
import openpyxl
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.utils import timezone

from accounts.models import User
from activities.models import Notification
from activities.services import check_expiring_agreements
from agreements.models import Agreement, AgreementAddendum
from core.management.commands.seed_demo import seed_demo_data
from core.models import County, Employer, FiscalYear
from engineers.models import Engineer, EngineerContract
from finance.models import EngineerPayment
from finance.services import compute_cost_balance, compute_employer_statement, compute_revenue_balance
from technical.models import ReportEngineerProgress, TechnicalReport


class MiniERPIntegrationTest(TestCase):
    def setUp(self):
        seed_demo_data()
        self.client = Client()
        self.admin = User.objects.get(username='admin_user')
        self.fy_1405 = FiscalYear.objects.get(year=1405)

    def _login_and_select_fy(self, username='admin_user', fy_year=1405):
        self.client.force_login(User.objects.get(username=username))
        fy = FiscalYear.objects.get(year=fy_year)
        session = self.client.session
        session['active_fiscal_year_id'] = fy.id
        session.save()

    def test_all_main_routes_load(self):
        self._login_and_select_fy('admin_user', 1405)
        routes = [
            '/',
            '/fiscal-year/select/',
            '/fiscal-year/manage/',
            '/settings/',
            '/agreements/',
            '/agreements/create/',
            f'/agreements/{Agreement.objects.first().id}/',
            '/engineers/',
            '/engineers/create/',
            f'/engineers/{Engineer.objects.first().id}/',
            f'/technical/reports/{TechnicalReport.objects.first().id}/review/',
            '/reports/employer-statement/',
            '/reports/engineer-statement/',
            '/reports/revenue-balance/',
            '/reports/cost-balance/',
            '/reports/cost-balance/?basis=project',
            '/notifications/',
        ]
        for url in routes:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Failed GET {url}: got {resp.status_code}")

    def test_excel_exports(self):
        self._login_and_select_fy('finance_user', 1405)
        for url in [
            '/agreements/?export=excel',
            '/engineers/?export=excel',
            '/reports/employer-statement/?export=excel',
            '/reports/engineer-statement/?export=excel',
            '/reports/revenue-balance/?export=excel',
            '/reports/cost-balance/?export=excel',
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Excel export failed on {url}")
            self.assertIn('spreadsheetml', resp['Content-Type'])

    def test_revenue_and_cost_balance_multi_year_split(self):
        rev = compute_revenue_balance(self.fy_1405)
        semirom_row = next(r for r in rev['rows'] if 'سمیرم' in r['agreement'].title)
        self.assertEqual(semirom_row['p_prev'], Decimal('30.00'))
        self.assertEqual(semirom_row['p_total'], Decimal('60.00'))
        self.assertEqual(semirom_row['p_curr'], Decimal('30.00'))
        self.assertEqual(semirom_row['rev_prev'], 600_000_000)
        self.assertEqual(semirom_row['rev_curr'], 600_000_000)

        cost_eng = compute_cost_balance(self.fy_1405, basis='engineer')
        cost_proj = compute_cost_balance(self.fy_1405, basis='project')
        self.assertNotEqual(
            cost_eng['grand_totals']['cost_curr'],
            cost_proj['grand_totals']['cost_curr'],
        )

    def test_employer_statement_vat_on_completed(self):
        emp_kh = Employer.objects.get(name='شهرداری خمینی‌شهر')
        stmt = compute_employer_statement(emp_kh)
        self.assertEqual(len(stmt['rows']), 1)
        row = stmt['rows'][0]
        self.assertTrue(row['has_vat'])
        self.assertEqual(row['vat_amount'], 100_000_000)

    def test_monotonic_progress_and_100_percent_completion(self):
        ag = Agreement.objects.filter(status=Agreement.Status.IN_PROGRESS).first()
        self._login_and_select_fy('tech_user', 1405)
        # Attempt regression below 60% / 45%
        resp = self.client.post(f'/agreements/{ag.id}/?tab=technical', {
            'action': 'add_technical_report',
            'title': 'کاهشی نامعتبر',
            'description': 'تست قفل',
            'report_date': '1405/05/01',
            'has_progress': 'on',
            'project_progress_total': '10',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(TechnicalReport.objects.filter(title='کاهشی نامعتبر').exists())

        # Valid 100% submission and atelier approval
        resp = self.client.post(f'/agreements/{ag.id}/?tab=technical', {
            'action': 'add_technical_report',
            'title': 'تکمیل نهایی ۱۰۰٪',
            'description': 'تحویل کامل',
            'report_date': '1405/06/01',
            'has_progress': 'on',
            'project_progress_total': '100',
        })
        self.assertEqual(resp.status_code, 302)
        report = TechnicalReport.objects.get(title='تکمیل نهایی ۱۰۰٪')
        self.assertEqual(report.approval_status, TechnicalReport.ApprovalStatus.PENDING)

        self._login_and_select_fy('atelier_user', 1405)
        resp = self.client.post(f'/technical/reports/{report.id}/review/', {
            'decision': 'approve',
            'review_note': 'تایید نهایی ۱۰۰ درصد',
        })
        self.assertEqual(resp.status_code, 302)
        ag.refresh_from_db()
        self.assertEqual(ag.status, Agreement.Status.COMPLETED)

    def test_closed_fiscal_year_blocks_writes(self):
        self._login_and_select_fy('admin_user', 1405)
        self.client.post('/fiscal-year/manage/', {
            'action': 'close',
            'fiscal_year_id': self.fy_1405.id,
        })
        self.fy_1405.refresh_from_db()
        self.assertTrue(self.fy_1405.is_closed)

        self._login_and_select_fy('finance_user', 1405)
        ag = Agreement.objects.first()
        resp = self.client.post(f'/agreements/{ag.id}/?tab=activities', {
            'action': 'add_activity',
            'category': 'FINANCIAL',
            'description': 'تلاش در سال بسته',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(ag.activities.filter(description='تلاش در سال بسته').exists())

        # Admin reopens
        self._login_and_select_fy('admin_user', 1405)
        self.client.post('/fiscal-year/manage/', {
            'action': 'reopen',
            'fiscal_year_id': self.fy_1405.id,
        })
        self.fy_1405.refresh_from_db()
        self.assertFalse(self.fy_1405.is_closed)

    def test_expiring_agreement_notification_idempotent(self):
        # Already seeded once; calling again should create 0 duplicates
        created = check_expiring_agreements(days_ahead=2)
        self.assertEqual(created, 0)
        self.assertTrue(
            Notification.objects.filter(
                recipient__username='finance_user',
                notif_type=Notification.NotifType.AGREEMENT_EXPIRING,
            ).exists()
        )

    def test_closed_year_object_protection_and_cross_year_child_creation(self):
        fy_1404 = FiscalYear.objects.get(year=1404)
        self._login_and_select_fy('admin_user', 1404)
        self.client.post('/fiscal-year/manage/', {
            'action': 'close',
            'fiscal_year_id': fy_1404.id,
        })
        fy_1404.refresh_from_db()
        self.assertTrue(fy_1404.is_closed)

        # Switch active session fiscal year to open 1405
        self._login_and_select_fy('tech_user', 1405)
        ag_1404 = Agreement.objects.filter(fiscal_year=fy_1404).first()
        tr_1404 = TechnicalReport.objects.filter(fiscal_year=fy_1404).first()

        # Modifying or deleting existing 1404 records must be blocked even while 1405 is active
        ag_1404.title = 'تغییر غیرمجاز'
        with self.assertRaises(ValidationError):
            ag_1404.save()
        with self.assertRaises(ValidationError):
            ag_1404.delete()
        with self.assertRaises(ValidationError):
            tr_1404.delete()

        # View-level approval of a 1404 report must also be blocked while 1405 is active
        self._login_and_select_fy('atelier_user', 1405)
        self.client.post(f'/technical/reports/{tr_1404.id}/review/', {
            'decision': 'reject',
            'review_note': 'تلاش تغییر گزارش سال بسته',
        })
        tr_1404.refresh_from_db()
        self.assertEqual(tr_1404.approval_status, TechnicalReport.ApprovalStatus.APPROVED)

        # Creating NEW child records in open 1405 for the 1404 Agreement must succeed
        self._login_and_select_fy('secretariat_user', 1405)
        resp = self.client.post(f'/agreements/{ag_1404.id}/?tab=info', {
            'action': 'add_addendum',
            'addendum_number': 'ADD-1405-CROSS',
            'addendum_date': '1405/05/01',
            'new_total_amount': '2200000000',
            'new_duration': '24',
            'new_end_date': '1405/12/20',
            'file': SimpleUploadedFile('add.pdf', b'%PDF-1.4\n%%EOF', content_type='application/pdf'),
        })
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(AgreementAddendum.objects.filter(addendum_number='ADD-1405-CROSS', fiscal_year=self.fy_1405).exists())

        self._login_and_select_fy('tech_user', 1405)
        resp = self.client.post(f'/agreements/{ag_1404.id}/?tab=technical', {
            'action': 'add_technical_report',
            'title': 'تکمیل ۱۰۰٪ در سال ۱۴۰۵',
            'description': 'تحویل نهایی پروژه ۱۴۰۰/۱۴۰۴ در ۱۴۰۵',
            'report_date': '1405/07/01',
            'has_progress': 'on',
            'project_progress_total': '100',
        })
        self.assertEqual(resp.status_code, 302)
        new_rep = TechnicalReport.objects.get(title='تکمیل ۱۰۰٪ در سال ۱۴۰۵')

        # Approving 100% report in 1405 still flips 1404 Agreement status to COMPLETED
        self._login_and_select_fy('atelier_user', 1405)
        self.client.post(f'/technical/reports/{new_rep.id}/review/', {'decision': 'approve'})
        ag_1404.refresh_from_db()
        self.assertEqual(ag_1404.status, Agreement.Status.COMPLETED)

    def test_addendum_realert_after_extension(self):
        ag2 = Agreement.objects.get(agreement_number='FL-1405-204')
        today = timezone.localdate()
        orig_end = ag2.effective_end_date
        self.assertEqual(
            Notification.objects.filter(
                agreement=ag2,
                notif_type=Notification.NotifType.AGREEMENT_EXPIRING,
                target_date=orig_end,
            ).count(),
            2,  # admin_user + finance_user
        )

        # Extend via Addendum to +30 days -> no new alerts
        AgreementAddendum.objects.create(
            agreement=ag2,
            fiscal_year=self.fy_1405,
            addendum_number='ADD-EXT-1',
            addendum_date=today,
            previous_amount=ag2.effective_amount,
            new_total_amount=ag2.effective_amount,
            previous_end_date=orig_end,
            new_duration=6,
            new_end_date=today + timedelta(days=30),
            file=SimpleUploadedFile('ext1.pdf', b'%PDF-1.4\n%%EOF', content_type='application/pdf'),
        )
        self.assertEqual(check_expiring_agreements(days_ahead=2), 0)

        # New Addendum sets effective_end_date to +1 day -> must fire new alerts for new target_date
        new_expiring_end = today + timedelta(days=1)
        AgreementAddendum.objects.create(
            agreement=ag2,
            fiscal_year=self.fy_1405,
            addendum_number='ADD-EXT-2',
            addendum_date=today,
            previous_amount=ag2.effective_amount,
            new_total_amount=ag2.effective_amount,
            previous_end_date=today + timedelta(days=30),
            new_duration=5,
            new_end_date=new_expiring_end,
            file=SimpleUploadedFile('ext2.pdf', b'%PDF-1.4\n%%EOF', content_type='application/pdf'),
        )
        created = check_expiring_agreements(days_ahead=2)
        self.assertEqual(created, 2)
        self.assertEqual(
            Notification.objects.filter(
                agreement=ag2,
                notif_type=Notification.NotifType.AGREEMENT_EXPIRING,
                target_date=new_expiring_end,
            ).count(),
            2,
        )
        # Re-running does not duplicate for new_expiring_end
        self.assertEqual(check_expiring_agreements(days_ahead=2), 0)

    def test_employer_statement_deductions_in_balance_and_excel(self):
        emp_semirom = Employer.objects.get(name='شهرداری سمیرم')
        stmt = compute_employer_statement(emp_semirom)
        row = stmt['rows'][0]
        # effective_amount=2,000,000,000, progress=60% => earned=1,200,000,000
        # received=500,000,000, deductions=25,000,000 => balance = 1,200,000,000 - 525,000,000 = 675,000,000
        self.assertEqual(row['earned_amount'], 1_200_000_000)
        self.assertEqual(row['received_amount'], 500_000_000)
        self.assertEqual(row['deductions'], 25_000_000)
        self.assertEqual(row['balance'], 675_000_000)
        self.assertEqual(stmt['totals']['deductions'], 25_000_000)
        self.assertEqual(stmt['totals']['balance'], 675_000_000)

        self._login_and_select_fy('finance_user', 1405)
        html_resp = self.client.get(f'/reports/employer-statement/?employer={emp_semirom.id}')
        self.assertContains(html_resp, 'کسورات دریافتی')
        self.assertContains(html_resp, '25,000,000')

        xlsx_resp = self.client.get(f'/reports/employer-statement/?employer={emp_semirom.id}&export=excel')
        wb = openpyxl.load_workbook(BytesIO(xlsx_resp.content))
        ws = wb.active
        headers = [cell.value for cell in ws[1]]
        self.assertIn('کسورات دریافتی', headers)
        data_row = [cell.value for cell in ws[2]]
        self.assertEqual(data_row[headers.index('کسورات دریافتی')], 25_000_000)
        self.assertEqual(data_row[headers.index('مانده مطالبات')], 675_000_000)

    def test_progress_ordering_cross_year(self):
        fy_1404 = FiscalYear.objects.get(year=1404)
        ag = Agreement.objects.get(agreement_number='SM-1404-101')
        ec = ag.engineer_contracts.get(contract_number='EC-1404-01')
        tech = User.objects.get(username='tech_user')
        atelier = User.objects.get(username='atelier_user')
        today = timezone.localdate()

        # Deliberately create a 1404 report with a LATER report_date than a 1405 report
        rep_1404_late_date = TechnicalReport.objects.create(
            agreement=ag,
            fiscal_year=fy_1404,
            created_by=tech,
            title='گزارش ۱۴۰۴ با تاریخ متاخر',
            description='تست ترتیب سال مالی',
            report_date=today + timedelta(days=200),
            has_progress=True,
            project_progress_total=Decimal('35.00'),
            approval_status=TechnicalReport.ApprovalStatus.APPROVED,
            reviewed_by=atelier,
            reviewed_at=timezone.now(),
        )
        ReportEngineerProgress.objects.create(
            technical_report=rep_1404_late_date,
            engineer_contract=ec,
            progress_total=Decimal('33.00'),
        )

        # Latest approved in 1405 (60% project, 55% engineer) must still outrank 1404 (35% / 33%)
        self.assertEqual(ag.get_approved_progress(), Decimal('60.00'))
        self.assertEqual(ec.get_approved_progress(), Decimal('55.00'))
        self.assertEqual(ag.get_approved_progress(fiscal_year=fy_1404), Decimal('35.00'))
        self.assertEqual(ec.get_approved_progress(fiscal_year=fy_1404), Decimal('33.00'))
