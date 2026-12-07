from datetime import date
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase

from accounts.models import AppPermission, Role, User
from accounts.permissions import ALL_PERMISSION_CODES
from activities.models import ActivityLog
from agreements.models import Agreement, AgreementAddendum, ProjectDocument
from core.management.commands.seed_demo import seed_demo_data
from core.models import County, Employer, FiscalYear, SystemSetting
from engineers.models import Engineer, Specialty
from finance.models import EmployerInvoice, EmployerReceipt, EngineerPayment
from technical.models import TechnicalReport


class FlexibleRBACTest(TestCase):
    def setUp(self):
        seed_demo_data()
        self.client = Client()
        self.fy_1405 = FiscalYear.objects.get(year=1405)

    def _login_user(self, user_or_username, fy_year=1405):
        user = (
            User.objects.get(username=user_or_username)
            if isinstance(user_or_username, str)
            else user_or_username
        )
        self.client.force_login(user)
        fy = FiscalYear.objects.get(year=fy_year)
        session = self.client.session
        session['active_fiscal_year_id'] = fy.id
        session.save()

    def test_permissions_and_default_roles_seeded(self):
        self.assertEqual(AppPermission.objects.count(), len(ALL_PERMISSION_CODES))
        for code in ('ADMIN', 'SECRETARIAT', 'TECHNICAL', 'ATELIER_MANAGER', 'FINANCIAL'):
            self.assertTrue(Role.objects.filter(code=code, is_system=True).exists())

    def test_role_crud_and_user_assignment(self):
        self._login_user('admin_user')

        # 1. Create a custom role with ONLY view + create on agreements & view on dashboard
        resp = self.client.post('/accounts/roles/create/', {
            'name': 'کارشناس ثبت محدود',
            'code': 'LIMITED_CREATOR',
            'description': 'فقط مشاهده و ایجاد توافقنامه',
            'permissions': ['dashboard.view', 'agreement.view', 'agreement.create'],
        })
        self.assertEqual(resp.status_code, 302)
        custom_role = Role.objects.get(code='LIMITED_CREATOR')
        self.assertFalse(custom_role.is_system)
        self.assertFalse(custom_role.is_full_access)
        self.assertEqual(
            set(custom_role.permissions.values_list('code', flat=True)),
            {'dashboard.view', 'agreement.view', 'agreement.create'},
        )

        # 2. Create a user and assign the custom role
        resp = self.client.post('/accounts/users/create/', {
            'username': 'custom_u1',
            'first_name': 'زهرا',
            'last_name': 'باقری',
            'password': 'secret123',
            'is_active': 'on',
            'roles': [str(custom_role.id)],
        })
        self.assertEqual(resp.status_code, 302)
        u1 = User.objects.get(username='custom_u1')
        self.assertEqual(list(u1.roles.all()), [custom_role])
        self.assertEqual(u1.role, 'LIMITED_CREATOR')

        # 3. Attempting to delete role while assigned to u1 is blocked
        resp = self.client.post(f'/accounts/roles/{custom_role.id}/delete/')
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Role.objects.filter(pk=custom_role.pk).exists())

        # 4. System roles cannot be deleted
        sec_role = Role.objects.get(code='SECRETARIAT')
        self.client.post(f'/accounts/roles/{sec_role.id}/delete/')
        self.assertTrue(Role.objects.filter(pk=sec_role.pk).exists())

        # 5. Edit user to assign a second role -> union of permissions
        role2 = Role.objects.create(code='ONLY_ENG_DEL', name='حذف مهندس')
        role2.permissions.add(AppPermission.objects.get(code='engineer.delete'))
        resp = self.client.post(f'/accounts/users/{u1.id}/edit/', {
            'username': 'custom_u1',
            'first_name': 'زهرا',
            'last_name': 'باقری',
            'is_active': 'on',
            'roles': [str(custom_role.id), str(role2.id)],
        })
        self.assertEqual(resp.status_code, 302)
        u1.refresh_from_db()
        u1.clear_perm_cache()
        self.assertTrue(u1.has_perm_code('agreement.create'))
        self.assertTrue(u1.has_perm_code('engineer.delete'))
        self.assertFalse(u1.has_perm_code('agreement.delete'))

        # 6. Reassign u1 to single role2 and delete custom_role
        self.client.post(f'/accounts/users/{u1.id}/edit/', {
            'username': 'custom_u1',
            'is_active': 'on',
            'roles': [str(role2.id)],
        })
        self.client.post(f'/accounts/roles/{custom_role.id}/delete/')
        self.assertFalse(Role.objects.filter(pk=custom_role.pk).exists())

    def test_granular_crud_enforcement_agreements_and_submodules(self):
        # Role with view + create ONLY (NO update, NO delete, NO export)
        role_no_ud = Role.objects.create(code='VIEW_CREATE_ONLY', name='فقط مشاهده و ایجاد')
        role_no_ud.permissions.set(AppPermission.objects.filter(code__in=[
            'dashboard.view',
            'agreement.view',
            'agreement.create',
            'addendum.view',
            'addendum.create',
            'activity.view',
            'activity.create',
            'invoice.view',
            'invoice.create',
            'technical_report.view',
            'technical_report.create',
        ]))
        user_vc = User.objects.create_user(username='vc_user', password='123', role='VIEW_CREATE_ONLY')
        user_vc.roles.add(role_no_ud)

        ag = Agreement.objects.filter(fiscal_year=self.fy_1405).first()
        act = ActivityLog.objects.filter(agreement=ag).first()
        if not act:
            act = ActivityLog.objects.create(
                agreement=ag, fiscal_year=self.fy_1405, category='TECHNICAL',
                description='نمونه', created_by=User.objects.get(username='admin_user'),
            )

        self._login_user(user_vc)

        # Allowed: view list, view create, export denied
        self.assertEqual(self.client.get('/agreements/').status_code, 200)
        self.assertEqual(self.client.get('/agreements/create/').status_code, 200)
        self.assertEqual(self.client.get('/agreements/?export=excel').status_code, 403)

        # Denied: edit / delete agreement -> 403
        self.assertEqual(self.client.get(f'/agreements/{ag.id}/edit/').status_code, 403)
        self.assertEqual(self.client.post(f'/agreements/{ag.id}/delete/').status_code, 403)
        self.assertTrue(Agreement.objects.filter(pk=ag.pk).exists())

        # Denied: edit / delete activity -> 403, allowed: create activity -> 302
        self.assertEqual(self.client.post(f'/agreements/{ag.id}/?tab=activities', {
            'action': 'edit_activity',
            'activity_id': act.id,
            'category': 'TECHNICAL',
            'description': 'تغییر غیرمجاز',
        }).status_code, 403)
        self.assertEqual(self.client.post(f'/agreements/{ag.id}/?tab=activities', {
            'action': 'delete_activity',
            'activity_id': act.id,
        }).status_code, 403)
        self.assertTrue(ActivityLog.objects.filter(pk=act.pk).exists())

        resp = self.client.post(f'/agreements/{ag.id}/?tab=activities', {
            'action': 'add_activity',
            'category': 'TECHNICAL',
            'description': 'ایجاد مجاز',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(ActivityLog.objects.filter(description='ایجاد مجاز').exists())

        # Denied: accessing RBAC, settings, reports, fiscal_year manage -> 403
        self.assertEqual(self.client.get('/accounts/roles/').status_code, 403)
        self.assertEqual(self.client.get('/accounts/users/').status_code, 403)
        self.assertEqual(self.client.get('/settings/').status_code, 403)
        self.assertEqual(self.client.get('/fiscal-year/manage/').status_code, 403)
        self.assertEqual(self.client.get('/reports/employer-statement/').status_code, 403)

        # UI check: list page shows "+ ثبت توافقنامه جدید" but does NOT show "حذف" or "ویرایش" or "خروجی Excel"
        list_html = self.client.get('/agreements/').content.decode('utf-8')
        self.assertIn('+ ثبت توافقنامه جدید', list_html)
        self.assertNotIn('خروجی Excel', list_html)
        self.assertNotIn(f'/agreements/{ag.id}/edit/', list_html)
        self.assertNotIn(f'/agreements/{ag.id}/delete/', list_html)

    def test_agreement_and_engineer_full_update_delete_when_permitted(self):
        self._login_user('admin_user')

        # Create standalone agreement with no children and edit + delete it
        emp = Employer.objects.first()
        county = County.objects.first()
        ag = Agreement.objects.create(
            fiscal_year=self.fy_1405,
            title='توافقنامه موقت تست',
            agreement_number='TMP-1405-999',
            agreement_date=date(2026, 5, 1),
            employer=emp,
            county=county,
            subject='موضوع تست',
            initial_amount=100_000_000,
            duration=3,
            duration_unit='MONTH',
            start_date=date(2026, 5, 1),
            end_date=date(2026, 8, 1),
            secretariat_reg_number='دب-999',
            secretariat_delivery_date=date(2026, 5, 1),
            main_file=SimpleUploadedFile('t.pdf', b'%PDF-1.4\n%%EOF', content_type='application/pdf'),
        )
        resp = self.client.post(f'/agreements/{ag.id}/edit/', {
            'title': 'توافقنامه ویرایش‌شده',
            'agreement_number': 'TMP-1405-999',
            'agreement_date': '1405/02/11',
            'employer': emp.id,
            'county': county.id,
            'subject': 'موضوع جدید',
            'initial_amount': '150000000',
            'duration': '4',
            'duration_unit': 'MONTH',
            'start_date': '1405/02/11',
            'end_date': '1405/06/11',
            'secretariat_reg_number': 'دب-999',
            'secretariat_delivery_date': '1405/02/11',
            'insurance_responsibility': 'EMPLOYER',
            'status': 'IN_PROGRESS',
        })
        self.assertEqual(resp.status_code, 302)
        ag.refresh_from_db()
        self.assertEqual(ag.title, 'توافقنامه ویرایش‌شده')

        resp = self.client.post(f'/agreements/{ag.id}/delete/')
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Agreement.objects.filter(pk=ag.pk).exists())

        # Create standalone engineer, edit and delete
        spec = Specialty.objects.first()
        eng = Engineer.objects.create(
            first_name='تست',
            last_name='مهندس',
            national_code='9998887776',
            primary_specialty=spec,
        )
        resp = self.client.post(f'/engineers/{eng.id}/edit/', {
            'first_name': 'تست ویرایش',
            'last_name': 'مهندس',
            'national_code': '9998887776',
            'primary_specialty': spec.id,
            'is_active': 'on',
        })
        self.assertEqual(resp.status_code, 302)
        eng.refresh_from_db()
        self.assertEqual(eng.first_name, 'تست ویرایش')

        resp = self.client.post(f'/engineers/{eng.id}/delete/')
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Engineer.objects.filter(pk=eng.pk).exists())

    def test_custom_role_can_approve_technical_report(self):
        approver_role = Role.objects.create(code='CUSTOM_APPROVER', name='ناظر تاییدکننده')
        approver_role.permissions.set(AppPermission.objects.filter(code__in=[
            'technical_report.view',
            'technical_report.approve',
        ]))
        approver = User.objects.create_user(username='custom_approver', password='123', role='CUSTOM_APPROVER')
        approver.roles.add(approver_role)

        # Tech user without approve permission must get 403
        pending_rep = TechnicalReport.objects.filter(approval_status=TechnicalReport.ApprovalStatus.PENDING).first()
        self._login_user('tech_user')
        self.assertEqual(
            self.client.post(f'/technical/reports/{pending_rep.id}/review/', {'decision': 'approve'}).status_code,
            403,
        )

        # Custom approver role WITH technical_report.approve must succeed
        self._login_user(approver)
        resp = self.client.post(f'/technical/reports/{pending_rep.id}/review/', {
            'decision': 'approve',
            'review_note': 'تایید با نقش سفارشی',
        })
        self.assertEqual(resp.status_code, 302)
        pending_rep.refresh_from_db()
        self.assertEqual(pending_rep.approval_status, TechnicalReport.ApprovalStatus.APPROVED)

    def test_settings_vat_employer_specialty_and_fiscal_year_permissions(self):
        role_vat_only = Role.objects.create(code='VAT_ONLY', name='فقط تغییر مالیات')
        role_vat_only.permissions.set(AppPermission.objects.filter(code__in=[
            'setting.view',
            'setting.update_vat',
        ]))
        u = User.objects.create_user(username='vat_user', password='123', role='VAT_ONLY')
        u.roles.add(role_vat_only)
        self._login_user(u)

        # Can update VAT
        resp = self.client.post('/settings/', {'action': 'update_vat', 'vat_rate': '12.50'})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(str(SystemSetting.get_solo().vat_rate), '12.50')

        # Cannot create employer or specialty -> 403
        self.assertEqual(self.client.post('/settings/', {
            'action': 'add_employer',
            'name': 'شهرداری غیرمجاز',
            'county_id': County.objects.first().id,
        }).status_code, 403)
        self.assertEqual(self.client.post('/settings/', {
            'action': 'add_specialty',
            'name': 'تخصص غیرمجاز',
        }).status_code, 403)

    def test_finance_submodule_delete_permissions(self):
        # Role can view + create invoice, CANNOT delete invoice
        r = Role.objects.create(code='FIN_NO_DEL', name='مالی بدون حذف')
        r.permissions.set(AppPermission.objects.filter(code__in=[
            'agreement.view',
            'invoice.view',
            'invoice.create',
            'invoice.update',
        ]))
        u = User.objects.create_user(username='fin_nodel', password='123', role='FIN_NO_DEL')
        u.roles.add(r)
        self._login_user(u)

        ag = Agreement.objects.filter(fiscal_year=self.fy_1405).first()
        inv = EmployerInvoice.objects.create(
            agreement=ag, fiscal_year=self.fy_1405,
            invoice_number='INV-TEST-1', invoice_date=date(2026, 6, 1),
            requested_amount=50_000_000,
        )
        # Update works
        resp = self.client.post(f'/agreements/{ag.id}/?tab=finance', {
            'action': 'edit_invoice',
            'invoice_id': inv.id,
            'invoice_number': 'INV-TEST-1-EDITED',
            'invoice_date': '1405/03/11',
            'requested_amount': '60000000',
            'deductions': '0',
        })
        self.assertEqual(resp.status_code, 302)
        inv.refresh_from_db()
        self.assertEqual(inv.invoice_number, 'INV-TEST-1-EDITED')

        # Delete returns 403
        resp = self.client.post(f'/agreements/{ag.id}/?tab=finance', {
            'action': 'delete_invoice',
            'invoice_id': inv.id,
        })
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(EmployerInvoice.objects.filter(pk=inv.pk).exists())
