# Coding Conventions

**Analysis Date:** 2026-12-11

## Naming Patterns

**Files:**
- Snake_case for all Python modules (`seed_demo_data.py`, `0001_initial.py`) and HTML templates (`employee_list.html`, `user_confirm_deactivate.html`, `assignment_report.html`).
- App configuration classes follow `<Module>Config` in `apps/<module>/apps.py` with explicit `label = "<module>"` (e.g., `AccountsConfig`, `ReportsConfig`).

**Functions & Views:**
- Snake_case for all view functions (`employee_list`, `asset_create`, `assignment_return`, `user_password_reset`, `employee_report_export`).
- Private helpers prefixed with leading underscore (`_toggle_user_status` in `apps/accounts/views.py`, `_parse_date_range` in `apps/reports/services.py`, `_format_csv_cell` in `apps/reports/exports.py`).

**URL Names:**
- `accounts` and `reports` use `app_name` namespaces (`accounts:user_list`, `reports:employee_report`, `reports:asset_export_csv`).
- `employees`, `assets`, and `assignments` use un-namespaced global URL names (`employee_list`, `asset_create`, `assignment_update`, `assignment_return`, `assignment_delete`).

**Classes & Forms:**
- PascalCase for models (`AssetCategory`, `Employee`), forms (`EmployeeForm`, `NormalUserCreateForm`, `UserPermissionsForm`), middleware (`AdminAccessRestrictionMiddleware`), and class-based views (`ITAMSLoginView`).

## Code Style

**Formatting:**
- 4-space Python indentation, PEP 8 snake_case/PascalCase conventions, double quotes predominantly used across `apps/` and `config/`.
- No external formatter (`black`/`ruff`/`flake8`) configuration file present in repository; formatting is maintained manually.

**Linting:**
- Verified via Django system check (`python manage.py check`) and migration consistency check (`python manage.py makemigrations --check --dry-run`).

## Import Organization

**Order:**
1. Python standard library imports (`csv`, `io`, `datetime`, `decimal`, `functools`, `urllib.parse`)
2. Third-party / Django imports (`django.contrib...`, `django.db...`, `django.shortcuts...`, `openpyxl...`, `reportlab...`)
3. Local app / sibling module imports (`.models`, `.forms`, `.permissions`, `.services`, `apps.<other>.models`)

**Path Imports:**
- Apps are always referenced by full package path `apps.<name>` in `config/settings.py` (`INSTALLED_APPS`), `config/urls.py`, and cross-app imports (`from apps.assets.models import Asset`).
- Relative imports (`.models`, `.forms`, `.services`) are used within the same app.

## Error Handling

**Patterns:**
- Views validate object existence using `get_object_or_404(...)` (with `is_superuser=False` enforced on Normal User management endpoints in `apps/accounts/views.py`).
- Access control decorators place `@login_required` above `@permission_required(..., raise_exception=True)` so unauthenticated requests redirect to login while unauthorized authenticated requests return HTTP `403` rendering `templates/403.html`.
- Form errors use `form.add_error(...)` or `forms.ValidationError(...)` and render inline under each field or in non-field error alert blocks (`templates/accounts/user_form.html`, `templates/assignments/assignment_form.html`).
- Report GET filters capture malformed dates, reversed date ranges, or non-integer foreign-key parameters into `validation_errors` warning banners without raising 500 errors (`apps/reports/services.py`).

## Logging

**Framework:** Standard Django runtime logging (no custom loggers or `logging.getLogger` calls in `apps/`).

**User Feedback Patterns:**
- Mutating views in `apps/accounts/views.py` emit `django.contrib.messages` notifications (`messages.success(...)`, `messages.info(...)`), displayed as dismissible Bootstrap 5 alerts in `templates/base.html:395-408`.

## Comments

**When to Comment:**
- Concise single-line comments explain non-obvious invariants or sections (e.g., locking comments in `apps/assignments/views.py`, aggregate comments in `config/views.py`).
- Docstrings are used on helper functions, forms, middleware, decorators, and report/export utilities (`apps/accounts/permissions.py`, `apps/reports/services.py`, `apps/reports/exports.py`).

## Template & UI Patterns

**Layout & Styling:**
- All authenticated pages extend `templates/base.html` and place content inside `{% block content %}` with optional `{% block extra_css %}` and `{% block extra_js %}`.
- Bootstrap 5 cards (`card border-0 shadow-sm`), responsive tables (`table-responsive`, `table table-hover align-middle`), and pill status badges (`badge rounded-pill bg-<color> bg-opacity-10 text-<color>`) are standard across list and report templates.
- POST forms include `{% csrf_token %}`; destructive or state-changing actions (`delete`, `deactivate`, `activate`, `return`, `logout`) always mutate via POST (with GET confirmation pages for CRUD/status actions).

## Security & Data Safety Patterns

- Spreadsheet exports sanitize string cells starting with `=`, `+`, `-`, `@`, `\t`, or `\r` via `sanitize_spreadsheet_value` in `apps/reports/exports.py`.
- PDF cells escape XML characters with `xml.sax.saxutils.escape` before passing text to ReportLab `Paragraph`.
- Summary report queries in `apps/reports/services.py` only compute/expose data for modules where `user.has_perm(...)` is `True`.

---

*Convention analysis: 2026-12-11*
