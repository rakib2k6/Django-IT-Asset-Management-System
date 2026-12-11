# Codebase Structure

**Analysis Date:** 2026-12-11

## Directory Layout

```text
django_itams/
├── apps/                       # Modular Django applications
│   ├── accounts/               # Custom User, Auth, User Management & Permissions
│   ├── employees/              # Employee CRUD & demo data seeder command
│   ├── assets/                 # Asset & AssetCategory models and CRUD
│   ├── assignments/            # Asset assignment, return & delete workflows
│   └── reports/                # Reports dashboard, filtered reports, charts & exports
├── config/                     # Django project settings, root URLs, dashboard view
├── templates/                  # Server-rendered Bootstrap 5 templates
│   ├── accounts/               # Login, no-access, user management & permission UI
│   ├── employees/              # Employee list, form & delete confirmation
│   ├── assets/                 # Asset list, form & delete confirmation
│   ├── assignments/            # Assignment list, form, return & delete confirmation
│   └── reports/                # Report center, module reports, summary charts
├── static/                     # Static assets (css/, images/, js/)
├── media/                      # Local media directory
├── manage.py                   # Django CLI entry point
├── Pipfile                     # Pipenv dependency manifest
├── Pipfile.lock                # Locked Python dependency graph
├── README.md                   # Project documentation (Bangla + English)
└── .gitignore                  # Git exclusions (.env, *.sqlite3, staticfiles/, media/)
```

## Directory Purposes

**`config/`:**
- Purpose: Project-level Django configuration, root URL routing, WSGI/ASGI setup, and main Dashboard view.
- Key files: `config/settings.py`, `config/urls.py`, `config/views.py`, `config/wsgi.py`, `config/asgi.py`.

**`apps/accounts/`:**
- Purpose: Custom username-based `User` model, login/logout, Normal User CRUD, password resets, `MODULE_PERMISSION_CONFIG` permission matrix, `@superadmin_required`, and Django Admin restriction middleware.
- Key files: `apps/accounts/models.py`, `apps/accounts/managers.py`, `apps/accounts/forms.py`, `apps/accounts/views.py`, `apps/accounts/urls.py`, `apps/accounts/permissions.py`, `apps/accounts/decorators.py`, `apps/accounts/middleware.py`, `apps/accounts/admin.py`, `apps/accounts/tests.py`.

**`apps/employees/`:**
- Purpose: Employee directory CRUD and `seed_demo_data` management command.
- Key files: `apps/employees/models.py`, `apps/employees/forms.py`, `apps/employees/views.py`, `apps/employees/urls.py`, `apps/employees/admin.py`, `apps/employees/management/commands/seed_demo_data.py`.

**`apps/assets/`:**
- Purpose: `AssetCategory` and `Asset` inventory management with search/status/category filtering.
- Key files: `apps/assets/models.py`, `apps/assets/forms.py`, `apps/assets/views.py`, `apps/assets/urls.py`, `apps/assets/admin.py`.

**`apps/assignments/`:**
- Purpose: Asset-to-employee assignment lifecycle (assign, edit, return, delete) with atomic asset status synchronization.
- Key files: `apps/assignments/models.py`, `apps/assignments/forms.py`, `apps/assignments/views.py`, `apps/assignments/urls.py`, `apps/assignments/admin.py`.

**`apps/reports/`:**
- Purpose: Reports hub, module-level filtered/paginated reports, dynamic Chart.js summary data, and CSV/XLSX/PDF export generation.
- Key files: `apps/reports/views.py`, `apps/reports/urls.py`, `apps/reports/services.py`, `apps/reports/exports.py`, `apps/reports/migrations/0001_initial.py`, `apps/reports/tests.py`.

**`templates/`:**
- Purpose: Bootstrap 5 responsive UI extending `templates/base.html`.
- Key files: `templates/base.html`, `templates/dashboard.html`, `templates/403.html`, plus module folders `templates/accounts/`, `templates/employees/`, `templates/assets/`, `templates/assignments/`, `templates/reports/`.

## Key File Locations

**Entry Points:**
- `manage.py`: CLI command runner
- `config/urls.py`: Root HTTP URL dispatcher
- `config/views.py`: Main dashboard (`"/"`)

**Configuration:**
- `config/settings.py`: Django settings, `INSTALLED_APPS`, `MIDDLEWARE`, `DATABASES`, `AUTH_USER_MODEL`, `JAZZMIN_SETTINGS`
- `Pipfile` / `Pipfile.lock`: Environment packages

**Core Logic:**
- `apps/accounts/permissions.py`: Central permission whitelist (`MODULE_PERMISSION_CONFIG`) and post-login landing resolver (`get_user_landing_url`)
- `apps/assignments/views.py`: Transactional assignment & return state machine
- `apps/reports/services.py`: Shared filtering, validation, pagination, and summary query layer
- `apps/reports/exports.py`: Formula-safe CSV, OpenPyXL XLSX, and ReportLab PDF generators

**Testing:**
- `apps/accounts/tests.py`: 34 tests covering auth, user management, permissions, backend access control, UI visibility, and unrestricted passwords
- `apps/reports/tests.py`: 19 tests covering report permissions, dashboard, filters, date validation, summary charts, and CSV/XLSX/PDF exports

## Naming Conventions

**Files:**
- Django module conventions: `models.py`, `views.py`, `urls.py`, `forms.py`, `admin.py`, `tests.py`, `apps.py`, `services.py`, `exports.py`, `decorators.py`, `middleware.py`, `permissions.py`.
- Templates: `<entity>_list.html`, `<entity>_form.html`, `<entity>_confirm_delete.html`, `<entity>_confirm_return.html`, `<entity>_confirm_deactivate.html`, `<module>_report.html`.

**Directories:**
- Lowercase plural app packages under `apps/` (`accounts`, `employees`, `assets`, `assignments`, `reports`) with `label` set to the short name in each `AppConfig`.
- Matching lowercase template subdirectories under `templates/`.

## Where to Add New Code

**New Feature:**
- Primary code: Create or extend an app under `apps/<module>/` (`models.py`, `forms.py`, `views.py`, `urls.py`, `admin.py`) and register its `AppConfig` in `config/settings.py` and URL prefix in `config/urls.py`.
- Templates: Add responsive Bootstrap 5 templates extending `templates/base.html` inside `templates/<module>/`.
- Permissions: Register any new module permissions in `MODULE_PERMISSION_CONFIG` inside `apps/accounts/permissions.py` and enforce `@login_required` + `@permission_required(..., raise_exception=True)` on every view.
- Tests: Add `TestCase` classes in `apps/<module>/tests.py`.

**New Report or Export:**
- Query/filter logic: `apps/reports/services.py`
- Export formatting: Reuse `build_export_response` in `apps/reports/exports.py`
- Routes & views: `apps/reports/urls.py` and `apps/reports/views.py`

**Utilities:**
- Shared account/permission helpers: `apps/accounts/permissions.py` or `apps/accounts/decorators.py`
- Shared report query helpers: `apps/reports/services.py`

## Special Directories

**`static/` & `staticfiles/`:**
- Purpose: Static assets source (`static/`) and collected static output (`staticfiles/`).
- Generated: `staticfiles/` is generated by `collectstatic`; `static/` holds source directories.
- Committed: `static/` tracked if populated; `staticfiles/` is gitignored.

**`media/`:**
- Purpose: Uploaded/media files storage.
- Generated: Runtime directory.
- Committed: Gitignored via `.gitignore`.

**`.planning/`:**
- Purpose: GSD project planning, codebase map, requirements, and roadmap artifacts.
- Generated: Created by `/gsd-*` workflows.
- Committed: Controlled by `commit_docs` in `.planning/config.json`.

---

*Structure analysis: 2026-12-11*
