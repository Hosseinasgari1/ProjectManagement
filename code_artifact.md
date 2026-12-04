# AGENT_PLAN.md — سامانه یکپارچه کنترل پروژه، مدیریت قراردادها و بیلان سازمان
**سازمان هدف:** سازمان خدمات طراحی شهرداری‌های استان اصفهان  
**هدف این سند:** دستورالعمل فنی کامل برای پیاده‌سازی یک نسخه کامل، قابل اجرا و بصری با **Django** به همراه **موتور تور آموزشی تعاملی (Interactive Multi-Page Onboarding)** برای تست گام‌به‌گام تمام ۱۳ ماژول و چرخه کامل یک پروژه.

---

## ۱. استک فنی و قواعد کلیدی پیاده‌سازی (Tech Stack & Rules)

* **بک‌اند:** Python 3.11+، Django 5.x، SQLite (برای اجرای سریع و بدون نیاز به تنظیم سرور دیتابیس).
* **پکیج‌های ضروری:**
  * `django-simple-history` (ثبت خودکار تاریخچه تغییرات اطلاعات مهم).
  * `openpyxl` (تولید خروجی Excel برای لیست‌ها، صورتحساب‌ها و بیلان‌ها).
  * `jdatetime` (نمایش و تبدیل تاریخ‌های شمسی).
  * `Pillow` (پشتیبانی از آپلود تصویر مهندسان و اسناد).
* **فرانت‌اند (بدون نیاز به Node.js یا Build Step):**
  * Django Templates کاملاً فارسی و راست‌چین (`dir="rtl"`) با فونت `Vazirmatn` (از CDN).
  * Tailwind CSS (CDN) + Alpine.js (CDN) برای تعامل‌های سبک.
  * `Driver.js` (CDN) برای پیاده‌سازی موتور تور آموزشی (Onboarding).
  * چاپ و PDF فارسی: استفاده از CSS اختصاصی `@media print` روی صفحات صورتحساب و بیلان با دکمه چاپ مستقیم (بهینه برای Save as PDF مرورگر بدون شکستگی جدول یا فونت فارسی).
* **قواعد غیرقابل‌تغییر دیتابیس:**
  1. تمام مبالغ ریالی فقط با `BigIntegerField` ذخیره شوند (جلوگیری از سرریز در مبالغ چند میلیارد ریالی).
  2. درصد پیشرفت با `DecimalField(max_digits=5, decimal_places=2)` و قید `0 <= value <= 100`.
  3. تمام کلیدهای خارجی اصلی (سال مالی، کارفرما، توافقنامه، مهندس، قراردادها) باید `on_delete=models.PROTECT` باشند تا تاریخچه مالی و بیلان سنواتی هرگز به صورت آبشاری حذف نشود.
  4. روی مدل‌های `FiscalYear`، `Agreement`، `AgreementAddendum`، `EngineerContract`، `TechnicalReport`، `EmployerInvoice`، `EmployerReceipt` و `EngineerPayment` فیلد `history = HistoricalRecords()` قرار داده شود.

### تصمیم‌گیری قطعی برای ابهام‌های سند (برای جلوگیری از تناقض در کد)
1. **ورود درصد پیشرفت:** مطابق صفحات ۲۵ و ۲۶ سند، کاربر **«درصد پیشرفت کل (تجمعی)»** را وارد می‌کند و سیستم اجازه نمی‌دهد عدد جدید از آخرین درصد تاییدشده کمتر باشد.
2. **مبنای پیشرفت در بیلان هزینه:** بالای صفحه بیلان هزینه یک سوییچ (`Toggle`) قرار گیرد تا کاربر بتواند به صورت زنده مبنای محاسبه را بین **«درصد پیشرفت مستقل هر مهندس»** و **«درصد پیشرفت کل طرح»** تغییر دهد.
3. **مالیات ارزش افزوده:** نرخ پیش‌فرض `10%` (قابل تغییر در تنظیمات پایه)؛ در صورتحساب کارفرما، زیر هر طرحی که به پیشرفت `100%` رسیده باشد یک ردیف جداگانه برای مالیات بر ارزش افزوده نمایش داده می‌شود.
4. **اثر الحاقیه بر بیلان سنواتی:** مبلغ و تاریخ پایان موثر پروژه از آخرین الحاقیه خوانده می‌شود، اما درآمد/هزینه شناسایی‌شده در سال مالی بسته دست‌نخورده باقی می‌ماند و مابه‌التفاوت (تعدیل) در سال مالی جاری محاسبه می‌شود.

---

## ۲. قابلیت‌های ویژه نوار بالای صفحه (Navbar) برای دمو و تست

در هدر ثابت تمام صفحات (پس از ورود) این موارد باید وجود داشته باشند:
1. **نمایشگر سال مالی فعال** (با قابلیت کلیک برای تغییر سال فعال).
2. **دکمه برجسته `شروع تور کامل سامانه`** (`data-tour="btn-start-tour"`): راه‌اندازی یا ادامه تور ۱۲ مرحله‌ای از هر صفحه.
3. **تغییر سریع نقش (`Quick Role Switcher`)** (`data-tour="role-switcher"`): منوی کشویی برای سوییچ یک‌کلیکی بین ۵ کاربر آماده (`ادمین`، `دبیرخانه`، `واحد فنی`، `مدیر آتلیه`، `واحد مالی`) بدون نیاز به لاگ‌اوت.
4. **زنگوله اعلان‌ها (`Notifications`)** (`data-tour="nav-notifications"`): نمایش تعداد اعلان‌های خوانده‌نشده (گزارش‌های منتظر تایید مدیر آتلیه + هشدارهای ۲ روز مانده به پایان توافقنامه).
5. **دکمه `ریست دیتای دمو`**: اجرای مجدد `seed_demo` برای برگرداندن سیستم به حالت اولیه.

---

## ۳. طراحی کامل دیتابیس (۷ اپ Django و ۱۷ مدل)

### اپ ۱: `accounts` (کاربران و سطوح دسترسی)
* **`User` (اکستند از `AbstractUser`):**
  * `role`: انتخابی از `ADMIN` (ادمین)، `SECRETARIAT` (دبیرخانه)، `TECHNICAL` (واحد فنی)، `ATELIER_MANAGER` (مدیر آتلیه)، `FINANCIAL` (واحد مالی).
  * `allowed_fiscal_years`: `ManyToManyField('core.FiscalYear', blank=True)` (اگر خالی باشد و نقش `ADMIN` باشد دسترسی به همه سال‌ها دارد).

### اپ ۲: `core` (سال مالی، جغرافیا، کارفرما و تنظیمات)
* **`FiscalYear`:**
  * `year`: `PositiveIntegerField(unique=True)` (مثلاً `1404`، `1405`).
  * `start_date`, `end_date`: `DateField`.
  * `is_closed`: `BooleanField(default=False)`.
  * `closed_at`: `DateTimeField(null=True, blank=True)`.
  * `closed_by`: `ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT)`.
  * `history = HistoricalRecords()`.
* **`County` (شهرستان‌های استان اصفهان):**
  * `name`: `CharField(max_length=100, unique=True)`.
  * `map_code`: `CharField(max_length=50, unique=True)` (منطبق بر `id` نواحی نقشه SVG استان اصفهان).
* **`Employer` (کارفرمایان / شهرداری‌ها):**
  * `name`: `CharField(max_length=200)` (مثلاً شهرداری سمیرم).
  * `county`: `ForeignKey(County, on_delete=models.PROTECT)`.
  * `is_active`: `BooleanField(default=True)`.
* **`SystemSetting`:**
  * `vat_rate`: `DecimalField(max_digits=5, decimal_places=2, default=10.00)`.

### اپ ۳: `agreements` (توافقنامه‌ها، الحاقیه‌ها و آرشیو)
* **`Agreement` (پرونده مرکزی پروژه — شامل تمام ۱۶ فیلد صفحه ۱۳ سند):**
  * `file_code`: `CharField(max_length=30, unique=True)` — تولید خودکار با فرمت `PR-{year}-{seq:03d}` (مثلاً `PR-1405-001`).
  * `fiscal_year`: `ForeignKey(FiscalYear, on_delete=models.PROTECT)` — پر شدن خودکار از سال فعال کاربر.
  * `title`: `CharField(max_length=255)` (نام توافقنامه).
  * `agreement_number`: `CharField(max_length=100)` (شماره توافقنامه).
  * `agreement_date`: `DateField` (تاریخ توافقنامه).
  * `employer`: `ForeignKey(Employer, on_delete=models.PROTECT)` (نام کارفرما / شهرداری).
  * `county`: `ForeignKey(County, on_delete=models.PROTECT)` (شهرستان).
  * `subject`: `CharField(max_length=255)` (موضوع توافقنامه).
  * `initial_amount`: `BigIntegerField` (مبلغ کل اولیه به ریال — فقط عدد مثبت).
  * `duration`: `PositiveIntegerField` (مدت توافقنامه — عدد مثبت).
  * `duration_unit`: `CharField` (`DAY` / `MONTH` / `YEAR`).
  * `start_date`: `DateField` (تاریخ شروع).
  * `end_date`: `DateField` (تاریخ پایان — قید: `end_date >= start_date`).
  * `secretariat_reg_number`: `CharField(max_length=100)` (شماره ثبت دبیرخانه).
  * `secretariat_delivery_date`: `DateField` (تاریخ تحویل به دبیرخانه).
  * `insurance_responsibility`: `CharField` (`EMPLOYER` کارفرما / `CONSULTANT` مشاور).
  * `main_file`: `FileField(upload_to='agreements/main/')` (فایل اسکن‌شده اجباری PDF یا تصویر).
  * `description`: `TextField(blank=True)` (توضیحات اختیاری).
  * `status`: `CharField` — **فقط ۲ وضعیت:** `IN_PROGRESS` (در حال اجرا) و `COMPLETED` (تکمیل‌شده ۱۰۰٪).
  * **قید یکتایی:** `UniqueConstraint(fields=['agreement_number', 'employer'], name='unique_agreement_per_employer')`.
  * **متدهای کلیدی مدل:**
    * `effective_amount`: اگر الحاقیه دارد، `new_total_amount` آخرین الحاقیه؛ وگرنه `initial_amount`.
    * `effective_end_date`: اگر الحاقیه دارد، `new_end_date` آخرین الحاقیه؛ وگرنه `end_date`.
    * `get_approved_progress(fiscal_year=None)`: آخرین درصد پیشرفت تاییدشده کل پروژه (در صورت ارسال `fiscal_year`، حداکثر تا آن سال).
* **`AgreementAddendum` (الحاقیه و اصلاحیه با حفظ نسخه قبلی):**
  * `agreement`: `ForeignKey(Agreement, related_name='addendums', on_delete=models.PROTECT)`.
  * `fiscal_year`: `ForeignKey(FiscalYear, on_delete=models.PROTECT)`.
  * `addendum_number`: `CharField(max_length=100)`.
  * `addendum_date`: `DateField`.
  * `previous_amount`: `BigIntegerField` (اسنپ‌شات مبلغ قبلی برای حفظ سابقه).
  * `new_total_amount`: `BigIntegerField` (مبلغ کل جدید — عدد مثبت).
  * `previous_end_date`: `DateField` (اسنپ‌شات تاریخ پایان قبلی).
  * `new_duration`: `PositiveIntegerField`.
  * `new_end_date`: `DateField`.
  * `file`: `FileField(upload_to='agreements/addendums/')`.
  * `description`: `TextField(blank=True)`.
* **`ProjectDocument` (آرشیو مستندات پرونده فنی و مالی):**
  * `agreement`: `ForeignKey(Agreement, related_name='documents', on_delete=models.PROTECT)`.
  * `category`: `CharField` (`AGREEMENT` / `TECHNICAL` / `FINANCIAL` / `OTHER`).
  * `title`: `CharField(max_length=200)`.
  * `file`: `FileField(upload_to='agreements/docs/')`.
  * `uploaded_by`: `ForeignKey(User, on_delete=models.PROTECT)`.
  * `created_at`: `DateTimeField(auto_now_add=True)`.

### اپ ۴: `engineers` (مهندسان و قراردادهای مشاوران)
* **`Specialty`:** `name = CharField(max_length=100, unique=True)` (معماری، شهرسازی، عمران، نقشه‌برداری، ترافیک و...).
* **`Engineer` (پرونده مستقل مهندس):**
  * `first_name`, `last_name`: `CharField(max_length=100)`.
  * `national_code`: `CharField(max_length=10, unique=True)`.
  * `photo`: `ImageField(upload_to='engineers/photos/', null=True, blank=True)`.
  * `mobile`, `phone`: `CharField(max_length=20, blank=True)`.
  * `email`: `EmailField(blank=True)`.
  * `primary_specialty`: `ForeignKey(Specialty, related_name='primary_engineers', on_delete=models.PROTECT)`.
  * `extra_specialties`: `ManyToManyField(Specialty, related_name='extra_engineers', blank=True)`.
  * `bank_account_number`: `CharField(max_length=50, blank=True)`.
  * `sheba_number`: `CharField(max_length=30, blank=True)`.
  * `is_active`: `BooleanField(default=True)`.
* **`EngineerDocument` (مدارک پیوست مهندس: رزومه، کارت ملی و...):**
  * `engineer`: `ForeignKey(Engineer, related_name='documents', on_delete=models.PROTECT)`.
  * `title`: `CharField(max_length=150)`.
  * `file`: `FileField(upload_to='engineers/docs/')`.
  * `uploaded_at`: `DateTimeField(auto_now_add=True)`.
* **`EngineerContract` (قرارداد مستقل مهندس در هر پروژه):**
  * `agreement`: `ForeignKey(Agreement, related_name='engineer_contracts', on_delete=models.PROTECT)`.
  * `engineer`: `ForeignKey(Engineer, related_name='contracts', on_delete=models.PROTECT)`.
  * `fiscal_year`: `ForeignKey(FiscalYear, on_delete=models.PROTECT)`.
  * `contract_number`: `CharField(max_length=100)`.
  * `title`: `CharField(max_length=200)` (موضوع فعالیت مهندس در پروژه).
  * `contract_amount`: `BigIntegerField` (عدد مثبت).
  * `contract_date`, `start_date`, `end_date`: `DateField`.
  * `insurance_responsibility`: `CharField` (`EMPLOYER` / `CONSULTANT`).
  * `status`: `CharField` (`ACTIVE` فعال / `FINISHED` خاتمه‌یافته / `TERMINATED` فسخ‌شده).

### اپ ۵: `technical` (گزارش‌های فنی، پیشرفت و تایید مدیر آتلیه)
* **`TechnicalReport`:**
  * `agreement`: `ForeignKey(Agreement, related_name='technical_reports', on_delete=models.PROTECT)`.
  * `fiscal_year`: `ForeignKey(FiscalYear, on_delete=models.PROTECT)`.
  * `created_by`: `ForeignKey(User, related_name='created_reports', on_delete=models.PROTECT)`.
  * `title`: `CharField(max_length=255)`.
  * `description`: `TextField`.
  * `report_date`: `DateField`.
  * `attachment`: `FileField(upload_to='technical/reports/', null=True, blank=True)`.
  * `has_progress`: `BooleanField(default=False)`.
  * `project_progress_total`: `DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)`.
  * `approval_status`: `CharField` (`NOT_REQUIRED` برای گزارش عادی / `PENDING` منتظر تایید مدیر آتلیه / `APPROVED` تاییدشده / `REJECTED` تاییدنشده).
  * `reviewed_by`: `ForeignKey(User, related_name='reviewed_reports', null=True, blank=True, on_delete=models.PROTECT)`.
  * `reviewed_at`: `DateTimeField(null=True, blank=True)`.
  * `review_note`: `TextField(blank=True)`.
  * `created_at`: `DateTimeField(auto_now_add=True)`.
* **`ReportEngineerProgress`:**
  * `technical_report`: `ForeignKey(TechnicalReport, related_name='engineer_progresses', on_delete=models.CASCADE)`.
  * `engineer_contract`: `ForeignKey(EngineerContract, related_name='progress_records', on_delete=models.PROTECT)`.
  * `progress_total`: `DecimalField(max_digits=5, decimal_places=2)`.
  * **قید یکتایی:** `UniqueConstraint(fields=['technical_report', 'engineer_contract'])`.

### اپ ۶: `finance` (امور مالی کارفرما و مهندسان)
* **`EmployerInvoice` (صورت‌وضعیت / درخواست وجه از شهرداری):**
  * `agreement`: `ForeignKey(Agreement, related_name='employer_invoices', on_delete=models.PROTECT)`.
  * `fiscal_year`: `ForeignKey(FiscalYear, on_delete=models.PROTECT)`.
  * `invoice_number`: `CharField(max_length=100)`.
  * `invoice_date`: `DateField`.
  * `requested_amount`: `BigIntegerField`.
  * `deductions`: `BigIntegerField(default=0)`.
  * `description`: `TextField(blank=True)`.
* **`EmployerReceipt` (دریافتی از شهرداری):**
  * `agreement`: `ForeignKey(Agreement, related_name='employer_receipts', on_delete=models.PROTECT)`.
  * `fiscal_year`: `ForeignKey(FiscalYear, on_delete=models.PROTECT)`.
  * `invoice`: `ForeignKey(EmployerInvoice, null=True, blank=True, on_delete=models.PROTECT)`.
  * `received_amount`: `BigIntegerField`.
  * `receipt_date`: `DateField`.
  * `deductions`: `BigIntegerField(default=0)`.
  * `reference_number`: `CharField(max_length=100, blank=True)`.
  * `description`: `TextField(blank=True)`.
* **`EngineerPayment` (پرداختی به مهندس):**
  * `engineer_contract`: `ForeignKey(EngineerContract, related_name='payments', on_delete=models.PROTECT)`.
  * `fiscal_year`: `ForeignKey(FiscalYear, on_delete=models.PROTECT)`.
  * `paid_amount`: `BigIntegerField`.
  * `payment_date`: `DateField`.
  * `deductions`: `BigIntegerField(default=0)`.
  * `reference_number`: `CharField(max_length=100, blank=True)`.
  * `description`: `TextField(blank=True)`.

### اپ ۷: `activities` (دفتر پیگیری‌ها و سیستم هشدار/اعلان)
* **`ActivityLog` (دفتر ثبت فعالیت‌ها و پیگیری‌های فنی و مالی):**
  * `agreement`: `ForeignKey(Agreement, related_name='activities', on_delete=models.PROTECT)`.
  * `fiscal_year`: `ForeignKey(FiscalYear, on_delete=models.PROTECT)`.
  * `category`: `CharField` (`TECHNICAL` فنی / `FINANCIAL` مالی).
  * `description`: `TextField`.
  * `needs_followup`: `BooleanField(default=False)`.
  * `created_by`: `ForeignKey(User, on_delete=models.PROTECT)`.
  * `created_at`: `DateTimeField(auto_now_add=True)`.
* **`Notification` (پنل اعلان‌ها):**
  * `recipient`: `ForeignKey(User, related_name='notifications', on_delete=models.CASCADE)`.
  * `agreement`: `ForeignKey(Agreement, null=True, blank=True, on_delete=models.CASCADE)`.
  * `technical_report`: `ForeignKey(TechnicalReport, null=True, blank=True, on_delete=models.CASCADE)`.
  * `notif_type`: `CharField` (`REPORT_APPROVAL` تایید گزارش فنی / `AGREEMENT_EXPIRING` هشدار ۲ روز مانده به پایان توافقنامه).
  * `title`: `CharField(max_length=255)`.
  * `message`: `TextField`.
  * `is_read`: `BooleanField(default=False)`.
  * `created_at`: `DateTimeField(auto_now_add=True)`.

---

## ۴. قواعد کسب‌وکار و منطق سرویس‌ها (Business Logic)

1. **Middleware سال مالی و قفل سال بسته:**
   * اگر `active_fiscal_year_id` در `request.session` نباشد، کاربر به `/fiscal-year/select/` هدایت شود.
   * اگر سال مالی فعال `is_closed == True` باشد، تمام درخواست‌های `POST/PUT/PATCH/DELETE` برای تمام نقش‌ها (به جز مسیر بازگشایی سال توسط `ADMIN` و مسیر سوییچ نقش/سال) مسدود شده و پیام خطای «این سال مالی بسته شده و فقط قابل مشاهده است» نمایش داده شود.
2. **منطق گردش‌کار گزارش فنی و تایید مدیر آتلیه:**
   * اگر `has_progress == False`: با وضعیت `NOT_REQUIRED` ذخیره می‌شود و تاثیری روی درصد پیشرفت ندارد.
   * اگر `has_progress == True`:
     * اعتبارسنجی Monotonic: `project_progress_total` نباید کمتر از آخرین `project_progress_total` تاییدشده پروژه باشد (در صورت کمتر بودن، خطای صریح نمایش داده شود).
     * در گام بعد، مهندسان دارای قرارداد روی این پروژه به همراه تصویر و مشخصات نمایش داده می‌شوند و درصد پیشرفت هر مهندس ثبت می‌شود.
     * وضعیت گزارش `PENDING` شده و برای تمام کاربران با نقش `ATELIER_MANAGER` اعلان ایجاد می‌شود.
     * با کلیک مدیر آتلیه روی `تایید و ثبت نهایی`: وضعیت `APPROVED` می‌شود؛ اگر `project_progress_total == 100` باشد، در همان `transaction.atomic()` وضعیت `Agreement.status` خودکار به `COMPLETED` تغییر می‌کند.
     * با کلیک روی `عدم تایید`: وضعیت `REJECTED` شده و پیشرفت قطعی پروژه و مهندسان تغییر نمی‌کند.
3. **سرویس هشدار ۲ روز مانده به پایان توافقنامه:**
   * یک تابع سرویس (و Management Command `check_expiring_agreements`) که تمام توافقنامه‌هایی را که `effective_end_date` آن‌ها دقیقاً تا ۲ روز آینده است (حتی اگر `status == IN_PROGRESS` باشد و پروژه تکمیل نشده باشد) پیدا کرده و برای کاربران `FINANCIAL` و `ADMIN` اعلان یکتا با متن شامل «نام پروژه، نام شهرداری، شماره توافقنامه و تاریخ پایان موثر» ایجاد می‌کند.
4. **فرمول‌های دقیق ۴ گزارش جامع:**
   * **صورتحساب کارفرما:** با انتخاب یک `Employer`، تمام `Agreement`های آن از ابتدا تا تاریخ گزارش نمایش داده می‌شوند با ستون‌های: نام طرح، مبلغ کل موثر، درصد پیشرفت تاییدشده، مبلغ متناسب با پیشرفت، مبلغ درخواست‌شده، مبلغ دریافتی، مانده مطالبات. زیر هر طرح با پیشرفت `100%` یک ردیف مجزا برای `مالیات بر ارزش افزوده (vat_rate%)` نمایش داده شود.
   * **صورتحساب جامع مهندس:** با انتخاب یک `Engineer` (و فیلتر سال، پروژه و وضعیت پرداخت)، تمام قراردادها، موضوع فعالیت، مبلغ قرارداد، کارکرد ثبت‌شده، مبلغ قابل پرداخت، ریز پرداخت‌ها با تاریخ و مبلغ، و مانده مطالبات مهندس نمایش داده شود.
   * **بیلان درآمد (۹ ستون برای سال مالی فعال $Y$):**
     1. نام کارفرما | 2. نام طرح | 3. مبلغ کل توافقنامه (`effective_amount`) | 4. درصد پیشرفت سال‌های قبل ($P_{prev}$) | 5. درصد پیشرفت سال جاری ($P_{curr} = P_{total} - P_{prev}$) | 6. جمع کل پیشرفت ($P_{total}$) | 7. مبلغ توافقنامه متناسب با پیشرفت کل ($\text{Cumulative} = \text{Amount} \times P_{total}/100$) | 8. درآمد شناسایی‌شده سال قبل ($\text{Rev}_{prev}$) | 9. درآمد شناسایی‌شده سال جاری ($\text{Rev}_{curr} = \text{Cumulative} - \text{Rev}_{prev}$).
     * در انتها: جمع درآمد سال جاری به تفکیک هر کارفرما و جمع کل سازمان.
   * **بیلان هزینه (۱۰ ستون برای سال مالی فعال $Y$):**
     1. نام کارفرما | 2. نام طرح | 3. نام مهندس | 4. مبلغ قرارداد مهندس | 5. درصد پیشرفت سال‌های قبل | 6. درصد پیشرفت سال جاری | 7. جمع کل پیشرفت | 8. مبلغ قرارداد متناسب با پیشرفت کل | 9. هزینه شناسایی‌شده سال قبل | 10. هزینه شناسایی‌شده سال جاری ($\text{Cost}_{curr} = \text{Cumulative} - \text{Cost}_{prev}$).
     * شامل سوییچ انتخاب مبنای پیشرفت (مستقل مهندس vs کل طرح) و جمع کل به تفکیک مهندس، طرح، کارفرما و کل سازمان.

---

## ۵. ساختار صفحات و URLها

| آدرس URL | کاربرد و صفحه |
| :--- | :--- |
| `/fiscal-year/select/` | انتخاب سال مالی فعال در نشست کاربر |
| `/fiscal-year/manage/` | مدیریت، بستن و بازگشایی سال مالی (فقط ادمین) |
| `/` | داشبورد مدیریتی + ۴ کارت KPI + نقشه SVG تعاملی استان اصفهان همگام با فهرست شهرستان‌ها |
| `/agreements/` | فهرست توافقنامه‌ها (جست‌وجو، فیلتر سال/شهرستان/کارفرما/وضعیت، خروجی Excel) |
| `/agreements/create/` | فرم ۳بخشی ثبت توافقنامه جدید |
| `/agreements/<id>/` | پرونده مرکزی پروژه با تب‌های: مشخصات و الحاقیه، آرشیو مستندات، فنی و پیشرفت، مالی، مهندسان، فعالیت‌ها و تاریخچه تغییرات |
| `/engineers/` | فهرست مهندسان (جست‌وجو، فیلتر تخصص و وضعیت) |
| `/engineers/create/` و `/engineers/<id>/` | ثبت و پرونده مهندس (اطلاعات هویتی، تماس، تخصص‌ها، بانکی، مدارک و تب خودکار «سوابق همکاری») |
| `/technical/reports/<id>/review/` | صفحه بررسی و تایید/رد گزارش پیشرفت توسط مدیر آتلیه |
| `/reports/employer-statement/` | صورتحساب تجمیعی کارفرما (Excel + Print) |
| `/reports/engineer-statement/` | صورتحساب جامع مهندس (Excel + Print) |
| `/reports/revenue-balance/` | بیلان درآمد سالانه (Excel + Print) |
| `/reports/cost-balance/` | بیلان هزینه سالانه با سوییچ مبنای پیشرفت (Excel + Print) |
| `/notifications/` | پنل اعلان‌ها و هشدارهای انقضای توافقنامه |

---

## ۶. مشخصات موتور Onboarding چندصفحه‌ای (`static/js/onboarding.js`)

برای اینکه کاربر با زدن یک دکمه از اول تا آخر کل سیستم را به صورت بصری تجربه کند:

1. **مدیریت وضعیت در `localStorage`:** کلید `erp_tour_state` شامل `{ isActive, currentStep, demoEngineerId, demoAgreementId, demoReportId }`.
2. **نوار راهنمای شناور پایین صفحه (`Floating Onboarding Dock`):** هنگام فعال بودن تور نمایش داده می‌شود و شامل:
   * نشانگر پیشرفت (`گام X از ۱۲`) و عنوان گام.
   * توضیح ۲ خطی از منطق کسب‌وکار این گام.
   * دکمه `سوییچ به نقش موردنیاز` (در صورتی که نقش فعلی با نقش گام متفاوت باشد).
   * دکمه `پُر کردن خودکار فرم (Auto-Fill)` در گام‌های دارای فرم (با فایل نمونه از پیش آماده در سرور یا Blob برای فیلد فایل اجباری).
   * دکمه‌های `رفتن به صفحه این گام`، `گام بعدی` و `توقف تور`.
3. **نقشه ۱۲ گام و اتریبیوت‌های دقیق `data-tour`:**
   * **گام ۱ (انتخاب سال مالی):** `data-tour="step-1-fiscal-select"` — انتخاب سال `1405`.
   * **گام ۲ (داشبورد و نقشه اصفهان):** `data-tour="step-2-isfahan-map"` — کلیک روی شهرستان «سمیرم» روی نقشه و مشاهده همگام‌سازی با لیست شهرستان‌ها.
   * **گام ۳ (ثبت مهندس جدید):** `data-tour="step-3-engineer-form"` — ساخت مهندس نمونه با چند تخصص و مدارک.
   * **گام ۴ (ثبت توافقنامه جدید - دبیرخانه):** `data-tour="step-4-agreement-form"` — ثبت توافقنامه با تمام ۱۶ فیلد و فایل اسکن‌شده و ساخت پرونده مرکزی با کد یکتا.
   * **گام ۵ (قرارداد مهندس و سوابق خودکار):** `data-tour="step-5-engineer-contract"` — اتصال مهندس به پروژه و نمایش تب خودکار «سوابق همکاری».
   * **گام ۶ (ثبت الحاقیه با حفظ نسخه قبلی):** `data-tour="step-6-addendum-form"` — افزایش مبلغ و تمدید تاریخ پایان و مشاهده نسخه قبلی در تاریخچه.
   * **گام ۷ (ثبت گزارش فنی و پیشرفت - واحد فنی):** `data-tour="step-7-tech-report"` — ثبت پیشرفت ۵۰٪ کل پروژه و ۵۰٪ مهندس و ارسال برای مدیر آتلیه.
   * **گام ۸ (تایید مدیر آتلیه):** `data-tour="step-8-atelier-approve"` — سوییچ به نقش مدیر آتلیه، باز کردن اعلان و کلیک روی `تایید و ثبت نهایی`.
   * **گام ۹ (دفتر فعالیت‌ها و پیگیری‌ها):** `data-tour="step-9-activity-log"` — ثبت یک پیگیری فنی و یک پیگیری مالی.
   * **گام ۱۰ (امور مالی و تکمیل ۱۰۰٪ پروژه):** `data-tour="step-10-finance-tab"` — ثبت درخواست وجه، دریافتی شهرداری و پرداخت به مهندس + تست تایید پیشرفت ۱۰۰٪ و تغییر خودکار وضعیت به `تکمیل‌شده`.
   * **گام ۱۱ (۴ گزارش جامع و بیلان‌ها):** `data-tour="step-11-reports-menu"` — مشاهده صورتحساب کارفرما (با ردیف ارزش افزوده)، صورتحساب مهندس، بیلان درآمد و بیلان هزینه + تست اکسل و چاپ.
   * **گام ۱۲ (هشدار انقضا و بستن سال مالی - ادمین):** `data-tour="step-12-close-year"` — مشاهده هشدار ۲ روز مانده به پایان توافقنامه، بستن سال مالی، تست قفل شدن ویرایش با نقش مالی و بازگشایی مجدد.

---

## ۷. دیتای اولیه (`python manage.py seed_demo`)

دستور `seed_demo` باید به صورت Idempotent (قابل اجرا برای ریست دمو) این داده‌ها را بسازد:
* ۵ کاربر آماده (`admin_user`, `secretariat_user`, `tech_user`, `atelier_user`, `finance_user`) با رمز عبور `123456`.
* سال‌های مالی `1404` و `1405` (باز).
* حداقل ۱۲ شهرستان اصلی استان اصفهان با `map_code` منطبق با نقشه SVG و ۵ شهرداری نمونه (سمیرم، فلاورجان، خمینی‌شهر، کاشان، اصفهان).
* ۵ تخصص پایه و ۴ مهندس نمونه.
* ۳ پروژه نمونه:
  1. **پروژه چندساله (طرح هادی سمیرم):** ثبت‌شده در `1404` با ۳۰٪ پیشرفت تاییدشده در `1404` و ۶۰٪ پیشرفت تاییدشده در `1405` (برای نمایش واقعی تفکیک سال قبل و سال جاری در بیلان).
  2. **پروژه در آستانه انقضا (آسفالت فلاورجان):** تاریخ پایان دقیقاً **۲ روز بعد از امروز** با پیشرفت ۴۵٪ (ناتمام) جهت فعال شدن فوری هشدار انقضا برای مالی و ادمین.
  3. **پروژه تکمیل‌شده ۱۰۰٪ (جدول‌گذاری خمینی‌شهر):** برای نمایش ردیف مالیات بر ارزش افزوده در صورتحساب کارفرما.

---

## ۸. ترتیب اجرای فازبندی‌شده برای Agent

1. **فاز ۱:** ایجاد پروژه Django، تمام ۷ اپ، مدل‌ها، قیدهای دیتابیس، `Middleware` سال مالی و قفل سال بسته، و دستور `seed_demo` (تست کامل `makemigrations`, `migrate`, `seed_demo`).
2. **فاز ۲:** ساخت `base.html` (Tailwind RTL + Vazirmatn + Navbar شامل Role Switcher، زنگوله اعلان و دکمه تور)، صفحه انتخاب/مدیریت سال مالی، داشبورد و نقشه SVG تعاملی استان اصفهان.
3. **فاز ۳:** پیاده‌سازی ماژول توافقنامه‌ها، الحاقیه‌ها، آرشیو، تاریخچه تغییرات، پرونده مرکزی پروژه و ماژول مهندسان (شامل سوابق همکاری خودکار).
4. **فاز ۴:** پیاده‌سازی ماژول فنی (گزارش عادی vs پیشرفت، قفل Monotonic، کارتابل مدیر آتلیه)، دفتر فعالیت‌ها و سرویس هشدار ۲ روز مانده به پایان توافقنامه.
5. **فاز ۵:** پیاده‌سازی ماژول مالی، سرویس محاسبه ۴ گزارش جامع (صورتحساب کارفرما، صورتحساب مهندس، بیلان درآمد، بیلان هزینه)، خروجی `openpyxl` و استایل `@media print`.
6. **فاز ۶:** پیاده‌سازی کامل `static/js/onboarding.js` با `Driver.js`، `Floating Dock`، `Auto-Fill` و قرار دادن تمام اتریبیوت‌های `data-tour` در قالب‌ها، و تست نهایی اجرای سرور.