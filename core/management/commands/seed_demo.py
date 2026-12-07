from datetime import timedelta
from decimal import Decimal
from io import BytesIO
import jdatetime
from PIL import Image, ImageDraw
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Role, User
from accounts.permissions import sync_permissions_and_default_roles
from activities.models import ActivityLog, Notification
from activities.services import check_expiring_agreements
from agreements.models import Agreement, AgreementAddendum, ProjectDocument
from core.models import County, Employer, FiscalYear, SystemSetting
from engineers.models import Engineer, EngineerContract, EngineerDocument, Specialty
from finance.models import EmployerInvoice, EmployerReceipt, EngineerPayment
from technical.models import ReportEngineerProgress, TechnicalReport


def _make_sample_pdf_bytes(title_ascii: str) -> bytes:
    content = (
        "%PDF-1.4\n"
        "1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        "2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        "3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        f"4 0 obj << /Length {44 + len(title_ascii)} >> stream\nBT /F1 14 Tf 50 760 Td ({title_ascii}) Tj ET\nendstream endobj\n"
        "5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
        "xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000241 00000 n \n0000000350 00000 n \n"
        "trailer << /Size 6 /Root 1 0 R >>\nstartxref\n420\n%%EOF"
    )
    return content.encode('latin-1', errors='ignore')


def _make_avatar_png(bg_color: tuple, initials: str) -> ContentFile:
    img = Image.new('RGB', (160, 160), bg_color)
    draw = ImageDraw.Draw(img)
    draw.ellipse((15, 15, 145, 145), outline=(255, 255, 255), width=4)
    draw.text((62, 68), initials, fill=(255, 255, 255))
    buf = BytesIO()
    img.save(buf, format='PNG')
    return ContentFile(buf.getvalue(), name=f'avatar_{initials}.png')


def seed_demo_data():
    with transaction.atomic():
        # Clear domain tables in dependency-safe order (preserving existing user IDs)
        Notification.objects.all().delete()
        ActivityLog.objects.all().delete()
        EngineerPayment.objects.all().delete()
        EmployerReceipt.objects.all().delete()
        EmployerInvoice.objects.all().delete()
        ReportEngineerProgress.objects.all().delete()
        TechnicalReport.objects.all().delete()
        EngineerContract.objects.all().delete()
        EngineerDocument.objects.all().delete()
        Engineer.objects.all().delete()
        Specialty.objects.all().delete()
        ProjectDocument.objects.all().delete()
        AgreementAddendum.objects.all().delete()
        Agreement.objects.all().delete()
        Employer.objects.all().delete()
        County.objects.all().delete()
        FiscalYear.objects.all().delete()
        SystemSetting.objects.all().delete()

        # 1. System settings & RBAC roles/permissions
        SystemSetting.objects.create(pk=1, vat_rate=Decimal('10.00'))
        sync_permissions_and_default_roles(reset_default_role_perms=True)
        role_map = {r.code: r for r in Role.objects.all()}

        # 2. Users (5 predefined roles)
        users_spec = [
            ('admin_user', 'مدیر', 'سیستم', User.Role.ADMIN, True, True),
            ('secretariat_user', 'کارشناس', 'دبیرخانه', User.Role.SECRETARIAT, False, False),
            ('tech_user', 'کارشناس', 'واحد فنی', User.Role.TECHNICAL, False, False),
            ('atelier_user', 'مدیر', 'آتلیه', User.Role.ATELIER_MANAGER, False, False),
            ('finance_user', 'کارشناس', 'واحد مالی', User.Role.FINANCIAL, False, False),
        ]
        user_map = {}
        for username, first_name, last_name, role, is_staff, is_superuser in users_spec:
            u, _ = User.objects.get_or_create(username=username)
            u.first_name = first_name
            u.last_name = last_name
            u.role = role
            u.is_staff = is_staff
            u.is_superuser = is_superuser
            u.is_active = True
            u.set_password('123456')
            u.save()
            if role in role_map:
                u.roles.set([role_map[role]])
            u.allowed_fiscal_years.clear()
            u.clear_perm_cache()
            user_map[username] = u

        # 3. Fiscal years: 1404 & 1405 (both open)
        fy_1404 = FiscalYear.objects.create(
            year=1404,
            start_date=jdatetime.date(1404, 1, 1).togregorian(),
            end_date=jdatetime.date(1404, 12, 29).togregorian(),
            is_closed=False,
        )
        fy_1405 = FiscalYear.objects.create(
            year=1405,
            start_date=jdatetime.date(1405, 1, 1).togregorian(),
            end_date=jdatetime.date(1405, 12, 29).togregorian(),
            is_closed=False,
        )

        # 4. Counties of Isfahan Province (15 counties matching SVG map_codes)
        counties_data = [
            ('اصفهان', 'isfahan'),
            ('کاشان', 'kashan'),
            ('خمینی‌شهر', 'khomeinishahr'),
            ('نجف‌آباد', 'najafabad'),
            ('فلاورجان', 'falavarjan'),
            ('شهرضا', 'shahreza'),
            ('مبارکه', 'mobarakeh'),
            ('لنجان', 'lenjan'),
            ('شاهین‌شهر و میمه', 'shahinshahr'),
            ('سمیرم', 'semirom'),
            ('گلپایگان', 'golpayegan'),
            ('نائین', 'naein'),
            ('اردستان', 'ardestan'),
            ('فریدون‌شهر', 'fereydunshahr'),
            ('آران و بیدگل', 'aran_bidgol'),
        ]
        county_map = {}
        for name, map_code in counties_data:
            county_map[name] = County.objects.create(name=name, map_code=map_code)

        # 5. Employers (5 sample municipalities)
        emp_semirom = Employer.objects.create(name='شهرداری سمیرم', county=county_map['سمیرم'])
        emp_falavarjan = Employer.objects.create(name='شهرداری فلاورجان', county=county_map['فلاورجان'])
        emp_khomeini = Employer.objects.create(name='شهرداری خمینی‌شهر', county=county_map['خمینی‌شهر'])
        emp_kashan = Employer.objects.create(name='شهرداری کاشان', county=county_map['کاشان'])
        emp_isfahan = Employer.objects.create(name='شهرداری اصفهان', county=county_map['اصفهان'])

        # 6. Specialties (5 base specialties)
        spec_arch = Specialty.objects.create(name='معماری')
        spec_urban = Specialty.objects.create(name='شهرسازی')
        spec_civil = Specialty.objects.create(name='عمران')
        spec_survey = Specialty.objects.create(name='نقشه‌برداری')
        spec_traffic = Specialty.objects.create(name='ترافیک')

        # 7. Engineers (4 sample engineers)
        eng1 = Engineer.objects.create(
            first_name='علی',
            last_name='رضایی',
            national_code='1281112233',
            mobile='09131112233',
            phone='03132221100',
            email='ali.rezaei@isfahan-design.ir',
            primary_specialty=spec_urban,
            bank_account_number='0105544332211',
            sheba_number='IR120170000000105544332211',
            photo=_make_avatar_png((30, 64, 175), 'AR'),
        )
        eng1.extra_specialties.add(spec_arch, spec_traffic)

        eng2 = Engineer.objects.create(
            first_name='مریم',
            last_name='محمدی',
            national_code='1282223344',
            mobile='09132223344',
            email='maryam.mohammadi@isfahan-design.ir',
            primary_specialty=spec_arch,
            bank_account_number='0106655443322',
            sheba_number='IR450170000000106655443322',
            photo=_make_avatar_png((15, 118, 110), 'MM'),
        )
        eng2.extra_specialties.add(spec_urban)

        eng3 = Engineer.objects.create(
            first_name='حسین',
            last_name='کریمی',
            national_code='1283334455',
            mobile='09133334455',
            email='hossein.karimi@isfahan-design.ir',
            primary_specialty=spec_civil,
            bank_account_number='0107766554433',
            sheba_number='IR780170000000107766554433',
            photo=_make_avatar_png((180, 83, 9), 'HK'),
        )

        eng4 = Engineer.objects.create(
            first_name='سارا',
            last_name='احمدی',
            national_code='1284445566',
            mobile='09134445566',
            email='sara.ahmadi@isfahan-design.ir',
            primary_specialty=spec_survey,
            bank_account_number='0108877665544',
            sheba_number='IR910170000000108877665544',
            photo=_make_avatar_png((126, 34, 206), 'SA'),
        )

        today = timezone.localdate()

        # 8. Project 1: Multi-year project (طرح هادی سمیرم) — registered in 1404, 30% in 1404, 60% in 1405
        ag1 = Agreement.objects.create(
            fiscal_year=fy_1404,
            title='طرح هادی و بهسازی معابر سمیرم',
            agreement_number='SM-1404-101',
            agreement_date=jdatetime.date(1404, 2, 10).togregorian(),
            employer=emp_semirom,
            county=county_map['سمیرم'],
            subject='تهیه و بازنگری طرح هادی و طراحی هندسی معابر شهری سمیرم',
            initial_amount=2_000_000_000,
            duration=18,
            duration_unit=Agreement.DurationUnit.MONTH,
            start_date=jdatetime.date(1404, 2, 15).togregorian(),
            end_date=jdatetime.date(1405, 8, 15).togregorian(),
            secretariat_reg_number='دب-1404/882',
            secretariat_delivery_date=jdatetime.date(1404, 2, 12).togregorian(),
            insurance_responsibility=Agreement.InsuranceResponsibility.EMPLOYER,
            main_file=ContentFile(_make_sample_pdf_bytes('Agreement SM-1404-101'), name='sm_1404_101.pdf'),
            description='پروژه چندساله جهت نمایش تفکیک پیشرفت و درآمد سال قبل و سال جاری در بیلان سازمان.',
            status=Agreement.Status.IN_PROGRESS,
        )

        ec1_eng1 = EngineerContract.objects.create(
            agreement=ag1,
            engineer=eng1,
            fiscal_year=fy_1404,
            contract_number='EC-1404-01',
            title='طراحی شهرسازی و ضوابط پهنه‌بندی',
            contract_amount=800_000_000,
            contract_date=jdatetime.date(1404, 2, 20).togregorian(),
            start_date=jdatetime.date(1404, 2, 20).togregorian(),
            end_date=jdatetime.date(1405, 8, 10).togregorian(),
            insurance_responsibility=EngineerContract.InsuranceResponsibility.CONSULTANT,
            status=EngineerContract.Status.ACTIVE,
        )
        ec1_eng4 = EngineerContract.objects.create(
            agreement=ag1,
            engineer=eng4,
            fiscal_year=fy_1404,
            contract_number='EC-1404-02',
            title='نقشه‌برداری توپوگرافی و برداشت وضع موجود',
            contract_amount=400_000_000,
            contract_date=jdatetime.date(1404, 2, 22).togregorian(),
            start_date=jdatetime.date(1404, 2, 22).togregorian(),
            end_date=jdatetime.date(1405, 6, 30).togregorian(),
            insurance_responsibility=EngineerContract.InsuranceResponsibility.CONSULTANT,
            status=EngineerContract.Status.ACTIVE,
        )

        tr1_1404 = TechnicalReport.objects.create(
            agreement=ag1,
            fiscal_year=fy_1404,
            created_by=user_map['tech_user'],
            title='گزارش پیشرفت فاز اول (مطالعات پایه و برداشت)',
            description='تکمیل برداشت میدانی و تحلیل وضع موجود شهر سمیرم.',
            report_date=jdatetime.date(1404, 10, 20).togregorian(),
            has_progress=True,
            project_progress_total=Decimal('30.00'),
            approval_status=TechnicalReport.ApprovalStatus.APPROVED,
            reviewed_by=user_map['atelier_user'],
            reviewed_at=timezone.now() - timedelta(days=90),
            review_note='مطابق برنامه زمان‌بندی تایید شد.',
        )
        ReportEngineerProgress.objects.create(
            technical_report=tr1_1404,
            engineer_contract=ec1_eng1,
            progress_total=Decimal('25.00'),
        )
        ReportEngineerProgress.objects.create(
            technical_report=tr1_1404,
            engineer_contract=ec1_eng4,
            progress_total=Decimal('40.00'),
        )

        tr1_1405 = TechnicalReport.objects.create(
            agreement=ag1,
            fiscal_year=fy_1405,
            created_by=user_map['tech_user'],
            title='گزارش پیشرفت فاز دوم (طرح پیشنهادی)',
            description='ارائه نقشه‌های پیشنهادی کاربری اراضی و شبکه معابر.',
            report_date=jdatetime.date(1405, 4, 15).togregorian(),
            has_progress=True,
            project_progress_total=Decimal('60.00'),
            approval_status=TechnicalReport.ApprovalStatus.APPROVED,
            reviewed_by=user_map['atelier_user'],
            reviewed_at=timezone.now() - timedelta(days=10),
            review_note='طرح پیشنهادی تایید نهایی شد.',
        )
        ReportEngineerProgress.objects.create(
            technical_report=tr1_1405,
            engineer_contract=ec1_eng1,
            progress_total=Decimal('55.00'),
        )
        ReportEngineerProgress.objects.create(
            technical_report=tr1_1405,
            engineer_contract=ec1_eng4,
            progress_total=Decimal('80.00'),
        )

        inv1 = EmployerInvoice.objects.create(
            agreement=ag1,
            fiscal_year=fy_1404,
            invoice_number='INV-1404-11',
            invoice_date=jdatetime.date(1404, 11, 1).togregorian(),
            requested_amount=600_000_000,
            deductions=30_000_000,
            description='صورت‌وضعیت مرحله اول بر اساس ۳۰٪ پیشرفت',
        )
        EmployerReceipt.objects.create(
            agreement=ag1,
            fiscal_year=fy_1404,
            invoice=inv1,
            received_amount=500_000_000,
            receipt_date=jdatetime.date(1404, 11, 25).togregorian(),
            deductions=25_000_000,
            reference_number='BNK-889120',
            description='واریز مرحله اول شهرداری سمیرم',
        )
        EngineerPayment.objects.create(
            engineer_contract=ec1_eng1,
            fiscal_year=fy_1404,
            paid_amount=180_000_000,
            payment_date=jdatetime.date(1404, 12, 5).togregorian(),
            deductions=18_000_000,
            reference_number='PAY-4401',
            description='پرداخت علی‌الحساب فاز اول',
        )

        # 9. Project 2: Expiring in 2 days (آسفالت فلاورجان)
        ag2 = Agreement.objects.create(
            fiscal_year=fy_1405,
            title='طراحی روسازی و آسفالت بلوار اصلی فلاورجان',
            agreement_number='FL-1405-204',
            agreement_date=today - timedelta(days=120),
            employer=emp_falavarjan,
            county=county_map['فلاورجان'],
            subject='مطالعات روسازی، طراحی لایه‌های آسفالت و جمع‌آوری آب‌های سطحی',
            initial_amount=1_500_000_000,
            duration=4,
            duration_unit=Agreement.DurationUnit.MONTH,
            start_date=today - timedelta(days=118),
            end_date=today + timedelta(days=2),
            secretariat_reg_number='دب-1405/315',
            secretariat_delivery_date=today - timedelta(days=119),
            insurance_responsibility=Agreement.InsuranceResponsibility.CONSULTANT,
            main_file=ContentFile(_make_sample_pdf_bytes('Agreement FL-1405-204'), name='fl_1405_204.pdf'),
            description='پروژه دارای تاریخ پایان ۲ روز آینده جهت تست هشدار انقضای توافقنامه.',
            status=Agreement.Status.IN_PROGRESS,
        )
        ec2_eng3 = EngineerContract.objects.create(
            agreement=ag2,
            engineer=eng3,
            fiscal_year=fy_1405,
            contract_number='EC-1405-10',
            title='طراحی سازه روسازی و تاسیسات زهکشی',
            contract_amount=650_000_000,
            contract_date=today - timedelta(days=110),
            start_date=today - timedelta(days=110),
            end_date=today + timedelta(days=2),
            insurance_responsibility=EngineerContract.InsuranceResponsibility.CONSULTANT,
            status=EngineerContract.Status.ACTIVE,
        )
        tr2_approved = TechnicalReport.objects.create(
            agreement=ag2,
            fiscal_year=fy_1405,
            created_by=user_map['tech_user'],
            title='گزارش پیشرفت بررسی ژئوتکنیک و ترافیک',
            description='تکمیل آزمایش‌های بستر و تحلیل بار محوری.',
            report_date=today - timedelta(days=20),
            has_progress=True,
            project_progress_total=Decimal('45.00'),
            approval_status=TechnicalReport.ApprovalStatus.APPROVED,
            reviewed_by=user_map['atelier_user'],
            reviewed_at=timezone.now() - timedelta(days=19),
            review_note='تایید شد.',
        )
        ReportEngineerProgress.objects.create(
            technical_report=tr2_approved,
            engineer_contract=ec2_eng3,
            progress_total=Decimal('45.00'),
        )
        # Pending report for atelier_user inbox
        tr2_pending = TechnicalReport.objects.create(
            agreement=ag2,
            fiscal_year=fy_1405,
            created_by=user_map['tech_user'],
            title='گزارش پیشرفت تکمیلی طراحی مقاطع عرضی',
            description='ارسال نقشه‌های مقاطع طولی و عرضی برای بررسی مدیر آتلیه.',
            report_date=today - timedelta(days=1),
            has_progress=True,
            project_progress_total=Decimal('65.00'),
            approval_status=TechnicalReport.ApprovalStatus.PENDING,
        )
        ReportEngineerProgress.objects.create(
            technical_report=tr2_pending,
            engineer_contract=ec2_eng3,
            progress_total=Decimal('65.00'),
        )
        Notification.objects.create(
            recipient=user_map['atelier_user'],
            agreement=ag2,
            technical_report=tr2_pending,
            notif_type=Notification.NotifType.REPORT_APPROVAL,
            title=f'گزارش جدید منتظر تایید: {ag2.title}',
            message=f'گزارش پیشرفت «{tr2_pending.title}» با پیشرفت ۶۵٪ توسط واحد فنی ثبت شده و منتظر تایید شماست.',
        )

        # 10. Project 3: 100% Completed project (جدول‌گذاری خمینی‌شهر) for VAT row
        ag3 = Agreement.objects.create(
            fiscal_year=fy_1405,
            title='طراحی جدول‌گذاری و پیاده‌روسازی میدان مرکزی خمینی‌شهر',
            agreement_number='KH-1405-309',
            agreement_date=jdatetime.date(1405, 1, 20).togregorian(),
            employer=emp_khomeini,
            county=county_map['خمینی‌شهر'],
            subject='طراحی معماری منظر، جدول‌گذاری و مبلمان شهری میدان مرکزی',
            initial_amount=1_000_000_000,
            duration=3,
            duration_unit=Agreement.DurationUnit.MONTH,
            start_date=jdatetime.date(1405, 1, 25).togregorian(),
            end_date=jdatetime.date(1405, 4, 25).togregorian(),
            secretariat_reg_number='دب-1405/112',
            secretariat_delivery_date=jdatetime.date(1405, 1, 22).togregorian(),
            insurance_responsibility=Agreement.InsuranceResponsibility.EMPLOYER,
            main_file=ContentFile(_make_sample_pdf_bytes('Agreement KH-1405-309'), name='kh_1405_309.pdf'),
            description='پروژه تکمیل‌شده ۱۰۰٪ جهت نمایش ردیف مالیات بر ارزش افزوده در صورتحساب کارفرما.',
            status=Agreement.Status.COMPLETED,
        )
        ec3_eng2 = EngineerContract.objects.create(
            agreement=ag3,
            engineer=eng2,
            fiscal_year=fy_1405,
            contract_number='EC-1405-15',
            title='طراحی معماری و منظر شهری',
            contract_amount=450_000_000,
            contract_date=jdatetime.date(1405, 1, 26).togregorian(),
            start_date=jdatetime.date(1405, 1, 26).togregorian(),
            end_date=jdatetime.date(1405, 4, 20).togregorian(),
            insurance_responsibility=EngineerContract.InsuranceResponsibility.EMPLOYER,
            status=EngineerContract.Status.FINISHED,
        )
        tr3_done = TechnicalReport.objects.create(
            agreement=ag3,
            fiscal_year=fy_1405,
            created_by=user_map['tech_user'],
            title='گزارش تحویل قطعی و ۱۰۰٪ طرح',
            description='تحویل کامل اسناد اجرایی و دفترچه محاسبات به شهرداری خمینی‌شهر.',
            report_date=jdatetime.date(1405, 4, 20).togregorian(),
            has_progress=True,
            project_progress_total=Decimal('100.00'),
            approval_status=TechnicalReport.ApprovalStatus.APPROVED,
            reviewed_by=user_map['atelier_user'],
            reviewed_at=timezone.now() - timedelta(days=5),
            review_note='تحویل قطعی تایید و پرونده تکمیل شد.',
        )
        ReportEngineerProgress.objects.create(
            technical_report=tr3_done,
            engineer_contract=ec3_eng2,
            progress_total=Decimal('100.00'),
        )
        inv3 = EmployerInvoice.objects.create(
            agreement=ag3,
            fiscal_year=fy_1405,
            invoice_number='INV-1405-33',
            invoice_date=jdatetime.date(1405, 4, 22).togregorian(),
            requested_amount=1_100_000_000,
            deductions=0,
            description='صورتحساب قطعی به همراه ۱۰٪ مالیات بر ارزش افزوده',
        )
        EmployerReceipt.objects.create(
            agreement=ag3,
            fiscal_year=fy_1405,
            invoice=inv3,
            received_amount=850_000_000,
            receipt_date=jdatetime.date(1405, 5, 10).togregorian(),
            deductions=0,
            reference_number='BNK-993012',
            description='دریافت بخش اول صورتحساب قطعی',
        )
        EngineerPayment.objects.create(
            engineer_contract=ec3_eng2,
            fiscal_year=fy_1405,
            paid_amount=350_000_000,
            payment_date=jdatetime.date(1405, 5, 15).togregorian(),
            deductions=0,
            reference_number='PAY-5102',
            description='تسویه بخش عمده حق‌الزحمه معماری',
        )

        # Sample Activity Logs
        ActivityLog.objects.create(
            agreement=ag1,
            fiscal_year=fy_1405,
            category=ActivityLog.Category.TECHNICAL,
            description='جلسه هم‌اندیشی با شورای شهر سمیرم جهت تایید ضوابط تراکم برگزار شد.',
            needs_followup=True,
            created_by=user_map['tech_user'],
        )
        ActivityLog.objects.create(
            agreement=ag3,
            fiscal_year=fy_1405,
            category=ActivityLog.Category.FINANCIAL,
            description='نامه پیگیری وصول مانده مطالبات و ارزش افزوده به امور مالی شهرداری خمینی‌شهر ارسال شد.',
            needs_followup=True,
            created_by=user_map['finance_user'],
        )

        # Sample Project Document
        ProjectDocument.objects.create(
            agreement=ag1,
            category=ProjectDocument.Category.TECHNICAL,
            title='صورتجلسه تحویل فاز اول سمیرم',
            file=ContentFile(_make_sample_pdf_bytes('Minutes Semirom Phase 1'), name='minutes_semirom.pdf'),
            uploaded_by=user_map['secretariat_user'],
        )

        # Run expiring agreements service so finance & admin get immediate alert for ag2
        check_expiring_agreements(days_ahead=2)


class Command(BaseCommand):
    help = 'ایجاد یا بازنشانی داده‌های دمو برای سامانه کنترل پروژه'

    def handle(self, *args, **options):
        seed_demo_data()
        self.stdout.write(self.style.SUCCESS('داده‌های دمو با موفقیت ایجاد/بازنشانی شدند.'))
