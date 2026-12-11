<!-- refreshed: 2026-12-11 -->
# Architecture

**Analysis Date:** 2026-12-11

## System Overview

```text
┌──────────────────────────────────────────────────────────────────────┐
│                   Browser (Bootstrap 5 + Chart.js)                   │
│   `templates/base.html`, `templates/*/*.html`, `templates/403.html`  │
└──────────────────────────────────┬───────────────────────────────────┘
                                   │ HTTP (Session + CSRF)
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│             URL Router, Middleware & Access Decorators               │
│  `config/urls.py`, `apps/accounts/middleware.py`,                    │
│  `apps/accounts/decorators.py`, `@permission_required`               │
└──────┬───────────────┬───────────────┬───────────────┬───────────────┘
       │               │               │               │
       ▼               ▼               ▼               ▼
┌────────────┐  ┌────────────┐  ┌────────────┐  ┌──────────────────────┐
│  accounts  │  │ employees  │  │   assets   │  │     assignments      │
│`apps/acc..`│  │`apps/emp..`│  │`apps/ass..`│  │ `apps/assignments/`  │
└─────┬──────┘  └─────┬──────┘  └─────┬──────┘  └──────────┬───────────┘
      │               │               │                    │
      └───────────────┴───────┬───────┴────────────────────┘
                              │ Read/Filter/Aggregate + Export
                              ▼
┌──────────────────────────────────────────────────────────────────────┐
│                 Reports Service & Export Layer                       │
│     `apps/reports/services.py`, `apps/reports/exports.py`            │
└──────────────────────────────────┬───────────────────────────────────┘
                                   │ Django ORM
                                   ▼
┌──────────────────────────────────────────────────────────────────────┐
│                    MySQL Database (utf8mb4)                          │
│         Configured in `config/settings.py` (`.env` credentials)      │
└──────────────────────────────────────────────────────────────────────┘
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

**Overall:** Modular Django MVT (Model-View-Template) monolith organized under `apps/` with a dedicated service/export layer for reporting.

**Key Characteristics:**
- Function-based views (FBVs) across all management modules (`employees`, `assets`, `assignments`, `reports`, `config/views.py`) plus one class-based `ITAMSLoginView` subclassing `auth_views.LoginView` in `apps/accounts/views.py`.
- Django built-in `PermissionsMixin` + `user_permissions` (no custom Role table); allowed Normal User permissions are centrally whitelisted in `MODULE_PERMISSION_CONFIG` in `apps/accounts/permissions.py`.
- Two-layer authorization: template visibility (`{% if perms.<app>.<codename> %}` and `{% if request.user.is_superuser %}`) paired with mandatory backend checks (`@login_required` + `@permission_required(..., raise_exception=True)` or `@superadmin_required`).
- Shared query/filter services (`apps/reports/services.py`) drive both paginated HTML reports and full-dataset CSV/Excel/PDF exports (`apps/reports/exports.py`) so screen and export outputs always match.

## Layers

**Presentation Layer (`templates/`):**
- Purpose: Responsive Bootstrap 5 UI extending `templates/base.html`.
- Location: `templates/` (`base.html`, `dashboard.html`, `403.html`, `accounts/`, `employees/`, `assets/`, `assignments/`, `reports/`).
- Depends on: Django template context processors (`auth`, `messages`, `request`), `perms` wrapper, and `django.utils.html` auto-escaping.

**Routing & Access Layer (`config/urls.py`, `apps/*/urls.py`, `apps/accounts/middleware.py`, `apps/accounts/decorators.py`):**
- Purpose: Maps HTTP requests to views, enforces authentication, checks `is_superuser` for User Management & `/admin/`, and enforces module/report permissions.
- Key ordering: `@login_required` is placed above `@permission_required(..., raise_exception=True)` so unauthenticated users redirect to `/accounts/login/` while unauthorized authenticated users receive HTTP `403` via `templates/403.html`.

**Business Logic & Forms Layer (`apps/*/views.py`, `apps/*/forms.py`, `apps/reports/services.py`, `apps/reports/exports.py`):**
- Purpose: Handles form validation, atomic database transactions (`transaction.atomic()` with `select_for_update()` in `apps/assignments/views.py`), permission dependency validation (`UserPermissionsForm` in `apps/accounts/forms.py`), report filtering, and file generation.

**Data Access Layer (`apps/*/models.py`):**
- Purpose: Defines normalized relational schema with foreign-key `PROTECT` integrity (`Asset.category`, `Assignment.employee`, `Assignment.asset`) and model-level permissions.

## Data Flow

### Primary Request Path (Protected Module / Report Action)

1. Incoming request passes through `AuthenticationMiddleware` and `AdminAccessRestrictionMiddleware` (`config/settings.py:61-62`, `apps/accounts/middleware.py:10-22`).
2. URL dispatcher (`config/urls.py`) routes to app `urls.py` and target view function.
3. `@login_required` verifies session authentication; `@permission_required(..., raise_exception=True)` or `@superadmin_required` verifies privileges (`apps/accounts/decorators.py:7-16`).
4. View delegates to `ModelForm` or `apps/reports/services.py` query builder, performs atomic DB mutations where needed (`apps/assignments/views.py:73-105`), and returns `render(...)`, `redirect(...)`, or an attachment `HttpResponse` from `apps/reports/exports.py`.

### Assignment & Asset Status Synchronization Flow

1. Creating an assignment (`assignment_create` in `apps/assignments/views.py:61-118`) locks the `Asset` row with `select_for_update()`, checks no active assignment (`return_date__isnull=True`) exists and `asset.status == "available"`, saves the `Assignment`, and updates `asset.status = "assigned"`.
2. Returning an assignment (`assignment_return` in `apps/assignments/views.py:224-267`) sets `return_date = timezone.localdate()` and restores `asset.status = "available"` if no other active assignment exists for that asset.
3. Deleting an active assignment (`assignment_delete` in `apps/assignments/views.py:270-299`) similarly restores `asset.status = "available"` inside `transaction.atomic()`.

**State Management:**
- Server-side database sessions (`django.contrib.sessions`) and Django `ModelBackend` (`get_user` rejects `is_active=False` on every request).
- Filter state for reports is statelessly encoded in GET query strings (`build_filter_querystring` in `apps/reports/services.py:10-18`).

## Key Abstractions

**Permission Matrix Registry:**
- Purpose: Single source of truth for assignable Normal User permissions (`Dashboard`, `Employees`, `Assets`, `Assignments`, `Reports`).
- Examples: `MODULE_PERMISSION_CONFIG`, `ACTION_COLUMNS`, `build_permission_matrix`, `get_user_landing_url` in `apps/accounts/permissions.py`.
- Pattern: Table-driven dictionary configuration consumed by `UserPermissionsForm` (`apps/accounts/forms.py:195-259`) and `templates/accounts/user_permissions.html`.

**Unified Report Service & Export Dispatcher:**
- Purpose: Eliminates query drift between paginated HTML views and CSV/XLSX/PDF exports.
- Examples: `get_employee_report_data`, `get_asset_report_data`, `get_assignment_report_data` in `apps/reports/services.py` and `build_export_response` in `apps/reports/exports.py`.

## Entry Points

**HTTP Entry Point:**
- Location: `config/urls.py`
- Triggers: WSGI/ASGI web requests (`config/wsgi.py`, `config/asgi.py`)
- Responsibilities: Dispatches `/`, `/admin/`, `/accounts/`, `/employees/`, `/assets/`, `/assignments/`, `/reports/`.

**CLI Entry Point:**
- Location: `manage.py`, `apps/employees/management/commands/seed_demo_data.py`
- Triggers: `python manage.py <command>`
- Responsibilities: Migrations, system checks, test runner, `createsuperuser`, and demo dataset seeding.

## Architectural Constraints

- **Database Engine:** Requires MySQL (`utf8mb4`) via `.env` credentials (`config/settings.py:92-112`); `on_delete=models.PROTECT` prevents deleting `AssetCategory`, `Employee`, or `Asset` records that still have dependent rows.
- **No Custom Role Table:** Uses Django's `auth_permission` and `accounts_user_user_permissions` M2M directly (`apps/accounts/models.py`, `apps/reports/migrations/0001_initial.py`).
- **Concurrency:** Assignment mutations rely on database row locking (`select_for_update()`) inside `transaction.atomic()` (`apps/assignments/views.py`).

## Anti-Patterns

### Mixing Report Business Logic into Views
**What happens:** Writing separate filter queries inside HTML views vs export endpoints causes exported rows to diverge from screen tables.
**Why it's wrong:** Users export different records than they filtered on screen, and bug fixes must be duplicated.
**Do this instead:** Keep all filtering, validation, and aggregations in `apps/reports/services.py` and call the exact same service function from both HTML views and export views (`apps/reports/views.py`).

### Template-Only Permission Hiding
**What happens:** Relying solely on `{% if perms... %}` in HTML templates without protecting backend routes.
**Why it's wrong:** Authenticated users can directly navigate to create/edit/delete/export URLs.
**Do this instead:** Always pair UI guards with `@login_required` + `@permission_required(..., raise_exception=True)` or `@superadmin_required` on every view (`apps/employees/views.py`, `apps/assets/views.py`, `apps/assignments/views.py`, `apps/reports/views.py`, `apps/accounts/views.py`).

## Error Handling

**Strategy:** Form-level `ValidationError` feedback on HTML forms, defensive GET filter parameter parsing (`validation_errors` banners in `apps/reports/services.py`), and HTTP `403` rendering `templates/403.html`.

**Patterns:**
- Missing objects return `404` via `get_object_or_404(...)` (including scoping Normal User lookups with `is_superuser=False` in `apps/accounts/views.py:108,133,169,192`).
- Invalid report date ranges or unrecognized filter values append user-readable warnings into `validation_errors` rather than raising unhandled exceptions (`apps/reports/services.py:219-467`).

## Cross-Cutting Concerns

**Logging:** Default Django stderr/console logging; user feedback uses `django.contrib.messages` alerts in `templates/base.html:395-408`.
**Validation:** Django `ModelForm` / `Form` validation (`apps/*/forms.py`), unique case-insensitive checks in `NormalUserFormMixin`, View-dependency enforcement in `UserPermissionsForm`, and spreadsheet formula sanitization (`sanitize_spreadsheet_value` in `apps/reports/exports.py:21-28`).
**Authentication:** Session cookie authentication enforced globally via `@login_required` and `ITAMSLoginView` (`apps/accounts/views.py:23-30`).

---

*Architecture analysis: 2026-12-11*
