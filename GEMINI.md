<!-- GSD:project-start source:PROJECT.md -->
## Project

**Django IT Asset Management System (ITAMS)**

Django IT Asset Management System (ITAMS) is a web-based IT asset, employee, and allocation tracking application built with Python 3.14, Django 5.2, MySQL 8, and Bootstrap 5. It enables organizations to manage employee directories, IT equipment inventory, asset assignments/returns, granular module-level permissions, and filtered operational reports with CSV, Excel, and PDF exports.

**Core Value:** Every IT asset's lifecycle, assignment history, and user access privilege remains accurate, traceable, and strictly enforced at the backend.

### Constraints

- **Tech Stack**: Python 3.14.6, Django 5.2.19, MySQL 8 (`utf8mb4`), Bootstrap 5 — keep existing stack and architecture
- **Workflow Governance**: Incremental phase-by-phase execution; explicit user approval required before executing each phase
- **Git Hygiene**: Preserve existing commit history; stage exact file paths only (never `git add .` or `.env`)
- **Simplicity**: Basic-to-mid-level complexity; avoid over-engineering
<!-- GSD:project-end -->

<!-- GSD:stack-start source:codebase/STACK.md -->
## Technology Stack

## Languages
- Python 3.14 (`python_full_version = "3.14.6"` in `Pipfile`) - Backend models, views, forms, permissions, report services, exports, management commands, and tests across `config/` and `apps/`.
- HTML5 / Django Template Language (DTL) - Server-rendered templates in `templates/` (`base.html`, `dashboard.html`, `403.html`, and app subdirectories).
- CSS3 - Embedded styling inside `templates/base.html`, `templates/dashboard.html`, and `templates/accounts/login.html` plus Bootstrap 5 utility classes.
- JavaScript (Vanilla ES6) - Client-side checkbox dependency toggles in `templates/accounts/user_permissions.html` and Chart.js initialization in `templates/reports/summary_report.html`.
- SQL (MySQL 8.x DDL/DML via Django ORM) - Database storage configured in `config/settings.py`.
## Runtime
- Python 3.14.6 inside Pipenv virtualenv (`C:\Users\mdasi\.virtualenvs\django_itams-Ru87-scs`)
- ASGI / WSGI entry points: `config/asgi.py` and `config/wsgi.py`
- Timezone & localization: `TIME_ZONE = "Asia/Dhaka"`, `USE_I18N = True`, `USE_TZ = True`, `LANGUAGE_CODE = "en-us"` in `config/settings.py`
- Pipenv (`pipenv` 2026.11.0)
- Manifest: `Pipfile`
- Lockfile: `Pipfile.lock` (present)
## Frameworks
- Django `5.2.19` (`django = "==5.2.19"` in `Pipfile`) - Full-stack MVC/MVT web framework, ORM, authentication, sessions, messages, staticfiles, and admin site.
- Bootstrap `5.3.3` (CDN CSS & JS bundle loaded in `templates/base.html` and `templates/accounts/login.html`) - Responsive layout, tables, cards, modals/offcanvas sidebar, badges, and forms.
- Bootstrap Icons `1.11.3` (CDN CSS loaded in `templates/base.html` and `templates/accounts/login.html`) - UI iconography.
- Chart.js `4.4.3` (CDN UMD script loaded in `templates/reports/summary_report.html`) - Interactive doughnut and bar charts for summary reports.
- Django built-in `unittest` / `django.test.TestCase` runner via `python manage.py test` - Configured in `apps/accounts/tests.py` and `apps/reports/tests.py` (with `apps/employees/tests.py`, `apps/assets/tests.py`, `apps/assignments/tests.py` currently placeholders).
- `manage.py` - Django CLI entry point (`DJANGO_SETTINGS_MODULE='config.settings'`).
- `django-jazzmin` `4.1.1` (`"jazzmin"` in `INSTALLED_APPS` in `config/settings.py`) - Admin panel UI theme.
## Key Dependencies
- `PyMySQL` `1.2.4` (`pymysql = "*"` in `Pipfile`) - Pure-Python MySQL driver used by `django.db.backends.mysql` (note: check `config/__init__.py` or PyMySQL setup if MySQLdb compatibility is needed on fresh setups; live MySQL test DB executes via current environment).
- `python-dotenv` `1.2.4` (`python-dotenv = "*"` in `Pipfile`) - Loads `.env` variables in `config/settings.py` (`load_dotenv(BASE_DIR / '.env')`).
- `openpyxl` `3.1.5` (`openpyxl = "*"` in `Pipfile`) - Styled `.xlsx` workbook generation in `apps/reports/exports.py` and workbook assertions in `apps/reports/tests.py`.
- `reportlab` `5.1.3` (`reportlab = "*"` in `Pipfile`) - Multi-page landscape PDF generation with repeating table headers in `apps/reports/exports.py`.
- `django-filter` `26.2` (`django-filter = "*"` in `Pipfile`) - Listed in dependencies (current filtering in `apps/assets/views.py`, `apps/assignments/views.py`, `apps/accounts/views.py`, and `apps/reports/services.py` is implemented directly with Django ORM `Q` filters).
- `pillow` `13.0.0` (`pillow = "*"` in `Pipfile`) - Image processing library installed in environment (used optionally by Django/ReportLab).
- `asgiref` `3.13.0`, `sqlparse` `0.6.1`, `tzdata` `2026.6` - Transitive Django runtime dependencies.
## Configuration
- `.env` file present at repository root (excluded from Git via `.gitignore`; never committed).
- Required environment variables read in `config/settings.py`: `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`.
- `Pipfile` & `Pipfile.lock` - Python dependency specification.
- `STATIC_URL = 'static/'`, `STATICFILES_DIRS = [BASE_DIR / 'static']`, `STATIC_ROOT = BASE_DIR / "staticfiles"` in `config/settings.py`.
- `AUTH_USER_MODEL = "accounts.User"`, `AUTH_PASSWORD_VALIDATORS = []`, `LOGIN_URL = 'accounts:login'`, `LOGIN_REDIRECT_URL = 'dashboard'`, `LOGOUT_REDIRECT_URL = 'accounts:login'` in `config/settings.py`.
## Platform Requirements
- Windows (current workspace OS) with Python `3.14.6`, Pipenv, and accessible MySQL server (`utf8mb4`).
- `db.sqlite3` exists in workspace root (gitignored via `*.sqlite3`), while `config/settings.py` actively targets MySQL.
- WSGI (`config/wsgi.py`) or ASGI (`config/asgi.py`) Python 3.14 application server with MySQL 8.x and `collectstatic` serving `staticfiles/`.
<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->
## Conventions

## Naming Patterns
- Snake_case for all Python modules (`seed_demo_data.py`, `0001_initial.py`) and HTML templates (`employee_list.html`, `user_confirm_deactivate.html`, `assignment_report.html`).
- App configuration classes follow `<Module>Config` in `apps/<module>/apps.py` with explicit `label = "<module>"` (e.g., `AccountsConfig`, `ReportsConfig`).
- Snake_case for all view functions (`employee_list`, `asset_create`, `assignment_return`, `user_password_reset`, `employee_report_export`).
- Private helpers prefixed with leading underscore (`_toggle_user_status` in `apps/accounts/views.py`, `_parse_date_range` in `apps/reports/services.py`, `_format_csv_cell` in `apps/reports/exports.py`).
- `accounts` and `reports` use `app_name` namespaces (`accounts:user_list`, `reports:employee_report`, `reports:asset_export_csv`).
- `employees`, `assets`, and `assignments` use un-namespaced global URL names (`employee_list`, `asset_create`, `assignment_update`, `assignment_return`, `assignment_delete`).
- PascalCase for models (`AssetCategory`, `Employee`), forms (`EmployeeForm`, `NormalUserCreateForm`, `UserPermissionsForm`), middleware (`AdminAccessRestrictionMiddleware`), and class-based views (`ITAMSLoginView`).
## Code Style
- 4-space Python indentation, PEP 8 snake_case/PascalCase conventions, double quotes predominantly used across `apps/` and `config/`.
- No external formatter (`black`/`ruff`/`flake8`) configuration file present in repository; formatting is maintained manually.
- Verified via Django system check (`python manage.py check`) and migration consistency check (`python manage.py makemigrations --check --dry-run`).
## Import Organization
- Apps are always referenced by full package path `apps.<name>` in `config/settings.py` (`INSTALLED_APPS`), `config/urls.py`, and cross-app imports (`from apps.assets.models import Asset`).
- Relative imports (`.models`, `.forms`, `.services`) are used within the same app.
## Error Handling
- Views validate object existence using `get_object_or_404(...)` (with `is_superuser=False` enforced on Normal User management endpoints in `apps/accounts/views.py`).
- Access control decorators place `@login_required` above `@permission_required(..., raise_exception=True)` so unauthenticated requests redirect to login while unauthorized authenticated requests return HTTP `403` rendering `templates/403.html`.
- Form errors use `form.add_error(...)` or `forms.ValidationError(...)` and render inline under each field or in non-field error alert blocks (`templates/accounts/user_form.html`, `templates/assignments/assignment_form.html`).
- Report GET filters capture malformed dates, reversed date ranges, or non-integer foreign-key parameters into `validation_errors` warning banners without raising 500 errors (`apps/reports/services.py`).
## Logging
- Mutating views in `apps/accounts/views.py` emit `django.contrib.messages` notifications (`messages.success(...)`, `messages.info(...)`), displayed as dismissible Bootstrap 5 alerts in `templates/base.html:395-408`.
## Comments
- Concise single-line comments explain non-obvious invariants or sections (e.g., locking comments in `apps/assignments/views.py`, aggregate comments in `config/views.py`).
- Docstrings are used on helper functions, forms, middleware, decorators, and report/export utilities (`apps/accounts/permissions.py`, `apps/reports/services.py`, `apps/reports/exports.py`).
## Template & UI Patterns
- All authenticated pages extend `templates/base.html` and place content inside `{% block content %}` with optional `{% block extra_css %}` and `{% block extra_js %}`.
- Bootstrap 5 cards (`card border-0 shadow-sm`), responsive tables (`table-responsive`, `table table-hover align-middle`), and pill status badges (`badge rounded-pill bg-<color> bg-opacity-10 text-<color>`) are standard across list and report templates.
- POST forms include `{% csrf_token %}`; destructive or state-changing actions (`delete`, `deactivate`, `activate`, `return`, `logout`) always mutate via POST (with GET confirmation pages for CRUD/status actions).
## Security & Data Safety Patterns
- Spreadsheet exports sanitize string cells starting with `=`, `+`, `-`, `@`, `\t`, or `\r` via `sanitize_spreadsheet_value` in `apps/reports/exports.py`.
- PDF cells escape XML characters with `xml.sax.saxutils.escape` before passing text to ReportLab `Paragraph`.
- Summary report queries in `apps/reports/services.py` only compute/expose data for modules where `user.has_perm(...)` is `True`.
<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->
## Architecture

## System Overview
```text
```
## Component Responsibilities
| Component | Responsibility | File |
|-----------|----------------|------|
| Project Configuration | Settings, MySQL config, middleware, Jazzmin admin, auth redirects | `config/settings.py` |
| Root URLs & Dashboard | Top-level routing and aggregate KPI dashboard view | `config/urls.py`, `config/views.py` |
| Accounts & Custom Auth | Custom `User` model, login/logout, Normal User CRUD, password reset, individual permission matrix, Django Admin guard | `apps/accounts/models.py`, `apps/accounts/views.py`, `apps/accounts/forms.py`, `apps/accounts/permissions.py`, `apps/accounts/middleware.py`, `apps/accounts/decorators.py` |
| Employee Management | Employee directory CRUD (`employee_list`, `employee_create`, `employee_update`, `employee_delete`) and demo data seeder | `apps/employees/models.py`, `apps/employees/views.py`, `apps/employees/forms.py`, `apps/employees/management/commands/seed_demo_data.py` |
| Asset Management | `AssetCategory` and `Asset` models, searchable/filterable inventory CRUD | `apps/assets/models.py`, `apps/assets/views.py`, `apps/assets/forms.py` |
| Assignment Management | Asset allocation, atomic status synchronization, update, return workflow, and delete | `apps/assignments/models.py`, `apps/assignments/views.py`, `apps/assignments/forms.py` |
| Reports & Exports | Permission-filtered reports dashboard, employee/asset/assignment reports, summary charts, CSV/XLSX/PDF exports | `apps/reports/views.py`, `apps/reports/services.py`, `apps/reports/exports.py`, `apps/reports/urls.py` |
## Pattern Overview
- Function-based views (FBVs) across all management modules (`employees`, `assets`, `assignments`, `reports`, `config/views.py`) plus one class-based `ITAMSLoginView` subclassing `auth_views.LoginView` in `apps/accounts/views.py`.
- Django built-in `PermissionsMixin` + `user_permissions` (no custom Role table); allowed Normal User permissions are centrally whitelisted in `MODULE_PERMISSION_CONFIG` in `apps/accounts/permissions.py`.
- Two-layer authorization: template visibility (`{% if perms.<app>.<codename> %}` and `{% if request.user.is_superuser %}`) paired with mandatory backend checks (`@login_required` + `@permission_required(..., raise_exception=True)` or `@superadmin_required`).
- Shared query/filter services (`apps/reports/services.py`) drive both paginated HTML reports and full-dataset CSV/Excel/PDF exports (`apps/reports/exports.py`) so screen and export outputs always match.
## Layers
- Purpose: Responsive Bootstrap 5 UI extending `templates/base.html`.
- Location: `templates/` (`base.html`, `dashboard.html`, `403.html`, `accounts/`, `employees/`, `assets/`, `assignments/`, `reports/`).
- Depends on: Django template context processors (`auth`, `messages`, `request`), `perms` wrapper, and `django.utils.html` auto-escaping.
- Purpose: Maps HTTP requests to views, enforces authentication, checks `is_superuser` for User Management & `/admin/`, and enforces module/report permissions.
- Key ordering: `@login_required` is placed above `@permission_required(..., raise_exception=True)` so unauthenticated users redirect to `/accounts/login/` while unauthorized authenticated users receive HTTP `403` via `templates/403.html`.
- Purpose: Handles form validation, atomic database transactions (`transaction.atomic()` with `select_for_update()` in `apps/assignments/views.py`), permission dependency validation (`UserPermissionsForm` in `apps/accounts/forms.py`), report filtering, and file generation.
- Purpose: Defines normalized relational schema with foreign-key `PROTECT` integrity (`Asset.category`, `Assignment.employee`, `Assignment.asset`) and model-level permissions.
## Data Flow
### Primary Request Path (Protected Module / Report Action)
### Assignment & Asset Status Synchronization Flow
- Server-side database sessions (`django.contrib.sessions`) and Django `ModelBackend` (`get_user` rejects `is_active=False` on every request).
- Filter state for reports is statelessly encoded in GET query strings (`build_filter_querystring` in `apps/reports/services.py:10-18`).
## Key Abstractions
- Purpose: Single source of truth for assignable Normal User permissions (`Dashboard`, `Employees`, `Assets`, `Assignments`, `Reports`).
- Examples: `MODULE_PERMISSION_CONFIG`, `ACTION_COLUMNS`, `build_permission_matrix`, `get_user_landing_url` in `apps/accounts/permissions.py`.
- Pattern: Table-driven dictionary configuration consumed by `UserPermissionsForm` (`apps/accounts/forms.py:195-259`) and `templates/accounts/user_permissions.html`.
- Purpose: Eliminates query drift between paginated HTML views and CSV/XLSX/PDF exports.
- Examples: `get_employee_report_data`, `get_asset_report_data`, `get_assignment_report_data` in `apps/reports/services.py` and `build_export_response` in `apps/reports/exports.py`.
## Entry Points
- Location: `config/urls.py`
- Triggers: WSGI/ASGI web requests (`config/wsgi.py`, `config/asgi.py`)
- Responsibilities: Dispatches `/`, `/admin/`, `/accounts/`, `/employees/`, `/assets/`, `/assignments/`, `/reports/`.
- Location: `manage.py`, `apps/employees/management/commands/seed_demo_data.py`
- Triggers: `python manage.py <command>`
- Responsibilities: Migrations, system checks, test runner, `createsuperuser`, and demo dataset seeding.
## Architectural Constraints
- **Database Engine:** Requires MySQL (`utf8mb4`) via `.env` credentials (`config/settings.py:92-112`); `on_delete=models.PROTECT` prevents deleting `AssetCategory`, `Employee`, or `Asset` records that still have dependent rows.
- **No Custom Role Table:** Uses Django's `auth_permission` and `accounts_user_user_permissions` M2M directly (`apps/accounts/models.py`, `apps/reports/migrations/0001_initial.py`).
- **Concurrency:** Assignment mutations rely on database row locking (`select_for_update()`) inside `transaction.atomic()` (`apps/assignments/views.py`).
## Anti-Patterns
### Mixing Report Business Logic into Views
### Template-Only Permission Hiding
## Error Handling
- Missing objects return `404` via `get_object_or_404(...)` (including scoping Normal User lookups with `is_superuser=False` in `apps/accounts/views.py:108,133,169,192`).
- Invalid report date ranges or unrecognized filter values append user-readable warnings into `validation_errors` rather than raising unhandled exceptions (`apps/reports/services.py:219-467`).
## Cross-Cutting Concerns
<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->
## Project Skills

No project skills found. Add skills to any of: `.claude/skills/`, `.agents/skills/`, `.cursor/skills/`, `.github/skills/`, or `.codex/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

<!-- GSD:workflow-start source:GSD defaults -->
## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:
- `/gsd-quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd-debug` for investigation and bug fixing
- `/gsd-execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->



<!-- GSD:profile-start -->
## Developer Profile

> Profile not yet configured. Run `/gsd-profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` -- do not edit manually.
<!-- GSD:profile-end -->
