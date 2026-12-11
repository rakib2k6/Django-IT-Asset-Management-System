# Technology Stack

**Analysis Date:** 2026-12-11

## Languages

**Primary:**
- Python 3.14 (`python_full_version = "3.14.6"` in `Pipfile`) - Backend models, views, forms, permissions, report services, exports, management commands, and tests across `config/` and `apps/`.

**Secondary:**
- HTML5 / Django Template Language (DTL) - Server-rendered templates in `templates/` (`base.html`, `dashboard.html`, `403.html`, and app subdirectories).
- CSS3 - Embedded styling inside `templates/base.html`, `templates/dashboard.html`, and `templates/accounts/login.html` plus Bootstrap 5 utility classes.
- JavaScript (Vanilla ES6) - Client-side checkbox dependency toggles in `templates/accounts/user_permissions.html` and Chart.js initialization in `templates/reports/summary_report.html`.
- SQL (MySQL 8.x DDL/DML via Django ORM) - Database storage configured in `config/settings.py`.

## Runtime

**Environment:**
- Python 3.14.6 inside Pipenv virtualenv (`C:\Users\mdasi\.virtualenvs\django_itams-Ru87-scs`)
- ASGI / WSGI entry points: `config/asgi.py` and `config/wsgi.py`
- Timezone & localization: `TIME_ZONE = "Asia/Dhaka"`, `USE_I18N = True`, `USE_TZ = True`, `LANGUAGE_CODE = "en-us"` in `config/settings.py`

**Package Manager:**
- Pipenv (`pipenv` 2026.11.0)
- Manifest: `Pipfile`
- Lockfile: `Pipfile.lock` (present)

## Frameworks

**Core:**
- Django `5.2.19` (`django = "==5.2.19"` in `Pipfile`) - Full-stack MVC/MVT web framework, ORM, authentication, sessions, messages, staticfiles, and admin site.
- Bootstrap `5.3.3` (CDN CSS & JS bundle loaded in `templates/base.html` and `templates/accounts/login.html`) - Responsive layout, tables, cards, modals/offcanvas sidebar, badges, and forms.
- Bootstrap Icons `1.11.3` (CDN CSS loaded in `templates/base.html` and `templates/accounts/login.html`) - UI iconography.
- Chart.js `4.4.3` (CDN UMD script loaded in `templates/reports/summary_report.html`) - Interactive doughnut and bar charts for summary reports.

**Testing:**
- Django built-in `unittest` / `django.test.TestCase` runner via `python manage.py test` - Configured in `apps/accounts/tests.py` and `apps/reports/tests.py` (with `apps/employees/tests.py`, `apps/assets/tests.py`, `apps/assignments/tests.py` currently placeholders).

**Build/Dev:**
- `manage.py` - Django CLI entry point (`DJANGO_SETTINGS_MODULE='config.settings'`).
- `django-jazzmin` `4.1.1` (`"jazzmin"` in `INSTALLED_APPS` in `config/settings.py`) - Admin panel UI theme.

## Key Dependencies

**Critical:**
- `PyMySQL` `1.2.4` (`pymysql = "*"` in `Pipfile`) - Pure-Python MySQL driver used by `django.db.backends.mysql` (note: check `config/__init__.py` or PyMySQL setup if MySQLdb compatibility is needed on fresh setups; live MySQL test DB executes via current environment).
- `python-dotenv` `1.2.4` (`python-dotenv = "*"` in `Pipfile`) - Loads `.env` variables in `config/settings.py` (`load_dotenv(BASE_DIR / '.env')`).
- `openpyxl` `3.1.5` (`openpyxl = "*"` in `Pipfile`) - Styled `.xlsx` workbook generation in `apps/reports/exports.py` and workbook assertions in `apps/reports/tests.py`.
- `reportlab` `5.1.3` (`reportlab = "*"` in `Pipfile`) - Multi-page landscape PDF generation with repeating table headers in `apps/reports/exports.py`.

**Infrastructure:**
- `django-filter` `26.2` (`django-filter = "*"` in `Pipfile`) - Listed in dependencies (current filtering in `apps/assets/views.py`, `apps/assignments/views.py`, `apps/accounts/views.py`, and `apps/reports/services.py` is implemented directly with Django ORM `Q` filters).
- `pillow` `13.0.0` (`pillow = "*"` in `Pipfile`) - Image processing library installed in environment (used optionally by Django/ReportLab).
- `asgiref` `3.13.0`, `sqlparse` `0.6.1`, `tzdata` `2026.6` - Transitive Django runtime dependencies.

## Configuration

**Environment:**
- `.env` file present at repository root (excluded from Git via `.gitignore`; never committed).
- Required environment variables read in `config/settings.py`: `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.

**Build:**
- `Pipfile` & `Pipfile.lock` - Python dependency specification.
- `STATIC_URL = 'static/'`, `STATICFILES_DIRS = [BASE_DIR / 'static']`, `STATIC_ROOT = BASE_DIR / "staticfiles"` in `config/settings.py`.
- `AUTH_USER_MODEL = "accounts.User"`, `AUTH_PASSWORD_VALIDATORS = []`, `LOGIN_URL = 'accounts:login'`, `LOGIN_REDIRECT_URL = 'dashboard'`, `LOGOUT_REDIRECT_URL = 'accounts:login'` in `config/settings.py`.

## Platform Requirements

**Development:**
- Windows (current workspace OS) with Python `3.14.6`, Pipenv, and accessible MySQL server (`utf8mb4`).
- `db.sqlite3` exists in workspace root (gitignored via `*.sqlite3`), while `config/settings.py` actively targets MySQL.

**Production:**
- WSGI (`config/wsgi.py`) or ASGI (`config/asgi.py`) Python 3.14 application server with MySQL 8.x and `collectstatic` serving `staticfiles/`.

---

*Stack analysis: 2026-12-11*
