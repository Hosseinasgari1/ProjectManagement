(function () {
    const STORAGE_KEY = 'erp_tour_state';

    const ROLE_USERNAME_MAP = {
        ADMIN: 'admin_user',
        SECRETARIAT: 'secretariat_user',
        TECHNICAL: 'tech_user',
        ATELIER_MANAGER: 'atelier_user',
        FINANCIAL: 'finance_user',
    };

    const ROLE_LABEL_MAP = {
        ADMIN: 'ادمین',
        SECRETARIAT: 'دبیرخانه',
        TECHNICAL: 'واحد فنی',
        ATELIER_MANAGER: 'مدیر آتلیه',
        FINANCIAL: 'واحد مالی',
    };

    function defaultState() {
        return {
            isActive: false,
            currentStep: 1,
            demoEngineerId: null,
            demoAgreementId: null,
            demoReportId: null,
        };
    }

    function loadState() {
        try {
            const raw = localStorage.getItem(STORAGE_KEY);
            if (!raw) return defaultState();
            return Object.assign(defaultState(), JSON.parse(raw));
        } catch (e) {
            return defaultState();
        }
    }

    function saveState(st) {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(st));
    }

    function createSamplePdfFile(filename) {
        const pdfText = '%PDF-1.4\n1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n2 0 obj << /Type /Pages /Kids [] /Count 0 >> endobj\ntrailer << /Root 1 0 R >>\n%%EOF';
        const blob = new Blob([pdfText], { type: 'application/pdf' });
        return new File([blob], filename || 'sample_scan.pdf', { type: 'application/pdf' });
    }

    function setFileInput(inputEl, fileObj) {
        if (!inputEl) return;
        const dt = new DataTransfer();
        dt.items.add(fileObj);
        inputEl.files = dt.files;
    }

    function setInputValue(form, name, val) {
        const el = form.querySelector(`[name="${name}"]`);
        if (!el) return;
        el.value = val;
        el.dispatchEvent(new Event('change', { bubbles: true }));
    }

    function detectCreatedIds(state) {
        const path = window.location.pathname;
        const engMatch = path.match(/^\/engineers\/(\d+)\//);
        if (engMatch && state.currentStep >= 3 && state.currentStep <= 5) {
            state.demoEngineerId = parseInt(engMatch[1], 10);
            saveState(state);
        }
        const agMatch = path.match(/^\/agreements\/(\d+)\//);
        if (agMatch) {
            const agId = parseInt(agMatch[1], 10);
            if (state.currentStep >= 4) {
                state.demoAgreementId = agId;
            }
            const reviewLink = document.querySelector('a[href*="/technical/reports/"][href*="/review/"]');
            if (reviewLink) {
                const repMatch = reviewLink.getAttribute('href').match(/\/technical\/reports\/(\d+)\/review\//);
                if (repMatch) {
                    state.demoReportId = parseInt(repMatch[1], 10);
                }
            }
            saveState(state);
        }
    }

    const STEPS = [
        {
            step: 1,
            title: 'انتخاب سال مالی فعال',
            desc: 'ابتدا سال مالی ۱۴۰۵ را انتخاب کنید تا کلیه ثبت‌ها و محاسبات بیلان سنواتی روی این سال تنظیم شوند.',
            selector: '[data-tour="step-1-fiscal-select"]',
            requiredRole: null,
            getUrl: () => '/fiscal-year/select/',
            hasAutoFill: false,
        },
        {
            step: 2,
            title: 'داشبورد مدیریتی و نقشه استان اصفهان',
            desc: 'روی شهرستان «سمیرم» در نقشه SVG کلیک کنید تا همگام‌سازی خودکار با فهرست شهرستان‌ها و پروژه‌ها را ببینید.',
            selector: '[data-tour="step-2-isfahan-map"]',
            requiredRole: null,
            getUrl: () => '/',
            hasAutoFill: true,
            autoFill: () => {
                const semiromPoly = document.querySelector('[data-map-code="semirom"]');
                if (semiromPoly) semiromPoly.dispatchEvent(new MouseEvent('click', { bubbles: true }));
            },
        },
        {
            step: 3,
            title: 'تشکیل پرونده مستقل مهندس جدید',
            desc: 'در این گام یک مهندس نمونه با چند تخصص، اطلاعات بانکی و مدرک پیوست ثبت می‌کنیم تا بعداً به پروژه‌ها متصل شود.',
            selector: '[data-tour="step-3-engineer-form"]',
            requiredRole: 'ADMIN',
            getUrl: () => '/engineers/create/',
            hasAutoFill: true,
            autoFill: () => {
                const form = document.getElementById('engineer-create-form');
                if (!form) return;
                const rand = Math.floor(100 + Math.random() * 899);
                setInputValue(form, 'first_name', 'محمدجواد');
                setInputValue(form, 'last_name', 'تورانی');
                setInputValue(form, 'national_code', `1289012${rand}`);
                setInputValue(form, 'mobile', '09139998877');
                setInputValue(form, 'email', 'm.tourani@isfahan-design.ir');
                setInputValue(form, 'bank_account_number', '0109988776655');
                setInputValue(form, 'sheba_number', 'IR550170000000109988776655');
                setInputValue(form, 'doc_title', 'رزومه و پروانه اشتغال پایه یک');
                const docInput = form.querySelector('input[name="doc_file"]');
                setFileInput(docInput, createSamplePdfFile('engineer_resume.pdf'));
                const extraCheckboxes = form.querySelectorAll('input[name="extra_specialties"]');
                if (extraCheckboxes.length > 1) extraCheckboxes[1].checked = true;
            },
        },
        {
            step: 4,
            title: 'ثبت توافقنامه جدید (دبیرخانه)',
            desc: 'با نقش دبیرخانه، یک توافقنامه با تمام ۱۶ فیلد و فایل اسکن ثبت کنید تا پرونده مرکزی با کد یکتا ساخته شود.',
            selector: '[data-tour="step-4-agreement-form"]',
            requiredRole: 'SECRETARIAT',
            getUrl: () => '/agreements/create/',
            hasAutoFill: true,
            autoFill: () => {
                const form = document.getElementById('agreement-create-form');
                if (!form) return;
                const rand = Math.floor(100 + Math.random() * 899);
                setInputValue(form, 'title', 'طراحی پارک و فضای سبز ورودی سمیرم');
                setInputValue(form, 'agreement_number', `TOUR-1405-${rand}`);
                setInputValue(form, 'agreement_date', '1405/02/10');
                setInputValue(form, 'subject', 'طراحی منظر، آبنما و مبلمان شهری پارک ورودی شهر');
                setInputValue(form, 'initial_amount', '1200000000');
                setInputValue(form, 'duration', '6');
                setInputValue(form, 'duration_unit', 'MONTH');
                setInputValue(form, 'start_date', '1405/02/15');
                setInputValue(form, 'end_date', '1405/08/15');
                setInputValue(form, 'secretariat_reg_number', `دب-1405/${rand}`);
                setInputValue(form, 'secretariat_delivery_date', '1405/02/12');
                setInputValue(form, 'description', 'پرونده ساخته‌شده از طریق تور تعاملی سامانه.');
                setFileInput(form.querySelector('input[name="main_file"]'), createSamplePdfFile('agreement_scan.pdf'));
            },
        },
        {
            step: 5,
            title: 'قرارداد مهندس و سوابق همکاری خودکار',
            desc: 'مهندس جدید را با قرارداد مستقل به این پروژه متصل کنید و سپس لینک «سوابق همکاری» را در پرونده مهندس ببینید.',
            selector: '[data-tour="step-5-engineer-contract"]',
            requiredRole: 'ADMIN',
            getUrl: (st) => `/agreements/${st.demoAgreementId || 1}/?tab=engineers`,
            hasAutoFill: true,
            autoFill: () => {
                const box = document.querySelector('[data-tour="step-5-engineer-contract"] form');
                if (!box) return;
                const st = loadState();
                if (st.demoEngineerId) {
                    const engSel = box.querySelector('select[name="engineer_id"]');
                    if (engSel && engSel.querySelector(`option[value="${st.demoEngineerId}"]`)) {
                        engSel.value = String(st.demoEngineerId);
                    }
                }
                const rand = Math.floor(100 + Math.random() * 899);
                setInputValue(box, 'contract_number', `EC-TOUR-${rand}`);
                setInputValue(box, 'title', 'طراحی معماری و منظر پارک');
                setInputValue(box, 'contract_amount', '450000000');
                setInputValue(box, 'contract_date', '1405/02/20');
                setInputValue(box, 'start_date', '1405/02/20');
                setInputValue(box, 'end_date', '1405/08/10');
            },
        },
        {
            step: 6,
            title: 'ثبت الحاقیه با حفظ نسخه قبلی',
            desc: 'الحاقیه‌ای برای افزایش مبلغ و تمدید تاریخ پایان ثبت کنید؛ سیستم مبلغ و تاریخ قبلی را به عنوان اسنپ‌شات نگه می‌دارد.',
            selector: '[data-tour="step-6-addendum-form"]',
            requiredRole: 'SECRETARIAT',
            getUrl: (st) => `/agreements/${st.demoAgreementId || 1}/?tab=info`,
            hasAutoFill: true,
            autoFill: () => {
                const box = document.querySelector('[data-tour="step-6-addendum-form"] form');
                if (!box) return;
                const rand = Math.floor(10 + Math.random() * 89);
                setInputValue(box, 'addendum_number', `ADD-1405-${rand}`);
                setInputValue(box, 'addendum_date', '1405/04/01');
                setInputValue(box, 'new_total_amount', '1500000000');
                setInputValue(box, 'new_duration', '9');
                setInputValue(box, 'new_end_date', '1405/11/15');
                setInputValue(box, 'description', 'افزایش حجم خدمات طراحی به دستور کارفرما');
                setFileInput(box.querySelector('input[name="file"]'), createSamplePdfFile('addendum_scan.pdf'));
            },
        },
        {
            step: 7,
            title: 'ثبت گزارش فنی و پیشرفت (واحد فنی)',
            desc: 'در نقش واحد فنی، گزارش پیشرفت ۵۰٪ کل طرح و ۵۰٪ مهندس را ثبت کنید تا به کارتابل مدیر آتلیه ارسال شود.',
            selector: '[data-tour="step-7-tech-report"]',
            requiredRole: 'TECHNICAL',
            getUrl: (st) => `/agreements/${st.demoAgreementId || 1}/?tab=technical`,
            hasAutoFill: true,
            autoFill: () => {
                const box = document.querySelector('[data-tour="step-7-tech-report"] form');
                if (!box) return;
                setInputValue(box, 'title', 'گزارش پیشرفت ۵۰٪ مرحله اول');
                setInputValue(box, 'report_date', '1405/05/10');
                setInputValue(box, 'description', 'تکمیل نقشه‌های فاز ۱ و تحویل مدارک اولیه.');
                const chk = box.querySelector('input[name="has_progress"]');
                if (chk && !chk.checked) chk.click();
                setInputValue(box, 'project_progress_total', '50');
                box.querySelectorAll('input[name^="eng_prog_"]').forEach((inp) => {
                    inp.value = '50';
                });
            },
        },
        {
            step: 8,
            title: 'تایید گزارش توسط مدیر آتلیه',
            desc: 'به نقش «مدیر آتلیه» سوییچ کنید و روی دکمه «تایید و ثبت نهایی» کلیک کنید تا پیشرفت طرح قطعی شود.',
            selector: '[data-tour="step-8-atelier-approve"]',
            requiredRole: 'ATELIER_MANAGER',
            getUrl: (st) => st.demoReportId ? `/technical/reports/${st.demoReportId}/review/` : '/notifications/',
            hasAutoFill: false,
        },
        {
            step: 9,
            title: 'دفتر فعالیت‌ها و پیگیری‌ها',
            desc: 'یک پیگیری فنی یا مالی ثبت کنید تا سابقه تمام مکاتبات و جلسات پروژه در پرونده مرکزی نگهداری شود.',
            selector: '[data-tour="step-9-activity-log"]',
            requiredRole: 'TECHNICAL',
            getUrl: (st) => `/agreements/${st.demoAgreementId || 1}/?tab=activities`,
            hasAutoFill: true,
            autoFill: () => {
                const box = document.querySelector('[data-tour="step-9-activity-log"] form');
                if (!box) return;
                setInputValue(box, 'category', 'TECHNICAL');
                setInputValue(box, 'description', 'برگزاری جلسه هماهنگی با شهرداری و تحویل مدارک اصلاحی.');
                const chk = box.querySelector('input[name="needs_followup"]');
                if (chk) chk.checked = true;
            },
        },
        {
            step: 10,
            title: 'امور مالی و تکمیل ۱۰۰٪ پروژه',
            desc: 'در تب مالی، درخواست وجه، دریافتی شهرداری و پرداخت به مهندس را ثبت کنید؛ همچنین با ثبت پیشرفت ۱۰۰٪ وضعیت پروژه خودکار تکمیل‌شده می‌شود.',
            selector: '[data-tour="step-10-finance-tab"]',
            requiredRole: 'FINANCIAL',
            getUrl: (st) => `/agreements/${st.demoAgreementId || 1}/?tab=finance`,
            hasAutoFill: true,
            autoFill: () => {
                const tab = document.querySelector('[data-tour="step-10-finance-tab"]');
                if (!tab) return;
                const invForm = tab.querySelector('input[value="add_invoice"]')?.closest('form');
                if (invForm) {
                    setInputValue(invForm, 'invoice_number', 'INV-TOUR-01');
                    setInputValue(invForm, 'invoice_date', '1405/06/01');
                    setInputValue(invForm, 'requested_amount', '500000000');
                    setInputValue(invForm, 'description', 'صورت‌وضعیت مرحله اول');
                }
                const recForm = tab.querySelector('input[value="add_receipt"]')?.closest('form');
                if (recForm) {
                    setInputValue(recForm, 'receipt_date', '1405/06/10');
                    setInputValue(recForm, 'received_amount', '450000000');
                    setInputValue(recForm, 'reference_number', 'BNK-77120');
                }
                const payForm = tab.querySelector('input[value="add_engineer_payment"]')?.closest('form');
                if (payForm) {
                    setInputValue(payForm, 'payment_date', '1405/06/15');
                    setInputValue(payForm, 'paid_amount', '150000000');
                    setInputValue(payForm, 'reference_number', 'PAY-9910');
                }
            },
        },
        {
            step: 11,
            title: '۴ گزارش جامع، بیلان‌ها، اکسل و چاپ',
            desc: 'از منوی گزارش‌ها، صورتحساب کارفرما (با ردیف مالیات ارزش افزوده)، صورتحساب مهندس، بیلان درآمد و بیلان هزینه را ببینید.',
            selector: '[data-tour="step-11-reports-menu"]',
            requiredRole: 'FINANCIAL',
            getUrl: () => '/reports/employer-statement/',
            hasAutoFill: false,
        },
        {
            step: 12,
            title: 'هشدار انقضا و بستن/بازگشایی سال مالی (ادمین)',
            desc: 'سال مالی را ببندید تا ویرایش برای همه نقش‌ها قفل شود، سپس با نقش ادمین دوباره آن را بازگشایی کنید.',
            selector: '[data-tour="step-12-close-year"]',
            requiredRole: 'ADMIN',
            getUrl: () => '/fiscal-year/manage/',
            hasAutoFill: false,
        },
    ];

    async function switchRole(requiredRole) {
        const username = ROLE_USERNAME_MAP[requiredRole];
        if (!username) return;
        const formData = new FormData();
        formData.append('username', username);
        formData.append('next', window.location.pathname + window.location.search);
        formData.append('csrfmiddlewaretoken', window.ERP_CONTEXT.csrfToken);

        const resp = await fetch('/accounts/switch-role/', {
            method: 'POST',
            headers: { 'X-Requested-With': 'XMLHttpRequest' },
            body: formData,
        });
        if (resp.ok) {
            window.location.reload();
        }
    }

    function renderDock() {
        const st = loadState();
        const dock = document.getElementById('onboarding-dock');
        if (!dock) return;

        if (!st.isActive) {
            dock.classList.add('hidden');
            return;
        }

        detectCreatedIds(st);
        const stepObj = STEPS.find((s) => s.step === st.currentStep) || STEPS[0];
        dock.classList.remove('hidden');

        document.getElementById('dock-step-badge').textContent = `گام ${stepObj.step} از ${STEPS.length}`;
        document.getElementById('dock-step-title').textContent = stepObj.title;
        document.getElementById('dock-step-desc').textContent = stepObj.desc;

        const btnRole = document.getElementById('dock-btn-role');
        const currentRole = window.ERP_CONTEXT ? window.ERP_CONTEXT.currentUserRole : '';
        if (stepObj.requiredRole && currentRole !== stepObj.requiredRole) {
            btnRole.classList.remove('hidden');
            btnRole.textContent = `سوییچ به نقش ${ROLE_LABEL_MAP[stepObj.requiredRole]}`;
            btnRole.onclick = () => switchRole(stepObj.requiredRole);
        } else {
            btnRole.classList.add('hidden');
        }

        const btnAutoFill = document.getElementById('dock-btn-autofill');
        const targetEl = document.querySelector(stepObj.selector);
        if (stepObj.hasAutoFill && targetEl) {
            btnAutoFill.classList.remove('hidden');
            btnAutoFill.onclick = () => {
                if (typeof stepObj.autoFill === 'function') stepObj.autoFill();
            };
        } else {
            btnAutoFill.classList.add('hidden');
        }

        const btnGoto = document.getElementById('dock-btn-goto');
        const targetUrl = stepObj.getUrl(st);
        const currentUrl = window.location.pathname + window.location.search;
        if (currentUrl !== targetUrl && !targetEl) {
            btnGoto.classList.remove('hidden');
        } else {
            btnGoto.classList.toggle('hidden', currentUrl === targetUrl);
        }
        btnGoto.onclick = () => {
            window.location.href = targetUrl;
        };

        const btnNext = document.getElementById('dock-btn-next');
        btnNext.textContent = stepObj.step >= STEPS.length ? 'پایان تور ✓' : 'گام بعدی ←';
        btnNext.onclick = () => {
            if (stepObj.step >= STEPS.length) {
                st.isActive = false;
                st.currentStep = 1;
                saveState(st);
                renderDock();
                return;
            }
            st.currentStep = stepObj.step + 1;
            saveState(st);
            const nextStepObj = STEPS.find((s) => s.step === st.currentStep);
            const nextUrl = nextStepObj.getUrl(st);
            if ((window.location.pathname + window.location.search) !== nextUrl) {
                window.location.href = nextUrl;
            } else {
                renderDock();
                highlightStepElement(nextStepObj);
            }
        };

        document.getElementById('dock-btn-stop').onclick = () => {
            st.isActive = false;
            saveState(st);
            renderDock();
        };

        highlightStepElement(stepObj);
    }

    function highlightStepElement(stepObj) {
        if (!window.driver || !window.driver.js) return;
        const el = document.querySelector(stepObj.selector);
        if (!el) return;

        try {
            const driverFn = window.driver.js.driver;
            const d = driverFn({
                showProgress: false,
                allowClose: true,
                showButtons: ['close'],
                closeBtnText: 'بستن راهنما',
                popoverClass: 'driverjs-theme',
            });
            d.highlight({
                element: stepObj.selector,
                popover: {
                    title: `گام ${stepObj.step}: ${stepObj.title}`,
                    description: stepObj.desc,
                    side: 'top',
                    align: 'center',
                },
            });
        } catch (err) {
            // Ignore Driver.js highlight errors on dynamic elements
        }
    }

    window.ERPTour = {
        startOrResume: function () {
            const st = loadState();
            st.isActive = true;
            if (!st.currentStep || st.currentStep < 1 || st.currentStep > STEPS.length) {
                st.currentStep = 1;
            }
            saveState(st);
            const stepObj = STEPS.find((s) => s.step === st.currentStep) || STEPS[0];
            const targetUrl = stepObj.getUrl(st);
            if ((window.location.pathname + window.location.search) !== targetUrl && !document.querySelector(stepObj.selector)) {
                window.location.href = targetUrl;
            } else {
                renderDock();
            }
        },
        reset: function () {
            saveState(defaultState());
            renderDock();
        },
    };

    document.addEventListener('DOMContentLoaded', renderDock);
})();
