# Codebase Concerns

**Analysis Date:** 2026-12-11

## Tech Debt

**Empty App-Local Test Files:**
- Issue: `apps/employees/tests.py`, `apps/assets/tests.py`, and `apps/assignments/tests.py` contain only placeholder comments while behavioral tests live inside `apps/accounts/tests.py` and `apps/reports/tests.py`.
- Files: `apps/employees/tests.py`, `apps/assets/tests.py`, `apps/assignments/tests.py`, `apps/accounts/tests.py`
- Impact: Running `python manage.py test apps.employees` runs 0 tests, which can mislead contributors editing CRUD modules.
- Fix approach: Keep shared integration tests or add targeted unit/form tests directly inside each app's `tests.py` (e.g., `AssignmentForm.clean`, `Asset` unique serial/tag edge cases).

**Unused Dependency & Leftover SQLite File:**
- Issue: `django-filter` is listed in `Pipfile` (`Pipfile:11`) but filtering across `apps/assets/views.py`, `apps/assignments/views.py`, `apps/accounts/views.py`, and `apps/reports/services.py` uses manual `Q(...)` queries; additionally `db.sqlite3` sits in the root directory even though `config/settings.py` targets MySQL.
- Files: `Pipfile`, `config/settings.py`
- Impact: Minor contributor confusion about whether SQLite or `django-filter` is active.
- Fix approach: Remove `db.sqlite3` locally if unneeded and either adopt or prune unused packages during dependency cleanup.

**No Pagination on Core CRUD List Pages:**
- Issue: `employee_list` (`apps/employees/views.py`), `asset_list` (`apps/assets/views.py`), `assignment_list` (`apps/assignments/views.py`), and `user_list` (`apps/accounts/views.py`) load `.all()` querysets without pagination (unlike `apps/reports/`, which uses `Paginator`).
- Files: `apps/employees/views.py:10`, `apps/assets/views.py:13`, `apps/assignments/views.py:14`, `apps/accounts/views.py:48`
- Impact: Rendering performance and page height degrade once datasets grow beyond a few hundred records.
- Fix approach: Reuse a shared pagination helper similar to `paginate_queryset` in `apps/reports/services.py:21-24`.

## Known Bugs / Edge Cases

**ProtectedError on Deleting Referenced Employees or Assets:**
- Issue: `Assignment.employee` and `Assignment.asset` use `on_delete=models.PROTECT` (`apps/assignments/models.py:6-16`), but `employee_delete` (`apps/employees/views.py:64-75`) and `asset_delete` (`apps/assets/views.py:96-108`) call `.delete()` without catching `django.db.models.ProtectedError`.
- Symptoms: Deleting an `Employee` or `Asset` that has any historical `Assignment` raises an unhandled `ProtectedError` (500 in production).
- Files: `apps/employees/views.py:68`, `apps/assets/views.py:100`, `apps/assignments/models.py:8,14`
- Trigger: Confirm deletion on an employee or asset referenced by at least one `Assignment`.
- Workaround: Delete the dependent assignment(s) first or mark the employee/asset inactive/retired.

**Jazzmin Top Menu Permission Name:**
- Issue: `config/settings.py:172` specifies `"permissions": ["auth.view_user"]` in `JAZZMIN_SETTINGS["topmenu_links"]`, whereas `AUTH_USER_MODEL` is `"accounts.User"` (`accounts.view_user`).
- Files: `config/settings.py:171-174`
- Impact: Benign for Super Administrators (superusers satisfy all permissions), but inconsistent with the custom user model.

## Security Considerations

**Password Complexity Validators Disabled:**
- Risk: `AUTH_PASSWORD_VALIDATORS = []` in `config/settings.py:118` and no minimum length/complexity checks in `NormalUserCreateForm` (`apps/accounts/forms.py:142-147`) allow trivial passwords (e.g., 1-character or numeric passwords).
- Files: `config/settings.py:118`, `apps/accounts/forms.py:109-156`
- Current mitigation: Explicitly requested by project owner for internal testing/admin convenience; Django still hashes all passwords cleanly via `set_password()`.
- Recommendations: Re-enable `AUTH_PASSWORD_VALIDATORS` before any internet-facing production deployment.

**External CDN Dependencies Without Subresource Integrity (SRI):**
- Risk: Bootstrap 5, Bootstrap Icons, and Chart.js are loaded from `cdn.jsdelivr.net` without `integrity` hashes (`templates/base.html:11-16,423`, `templates/accounts/login.html:11-12`, `templates/reports/summary_report.html:243`).
- Files: `templates/base.html`, `templates/accounts/login.html`, `templates/reports/summary_report.html`
- Current mitigation: Uses version-pinned HTTPS CDN URLs (`5.3.3`, `1.11.3`, `4.4.3`).
- Recommendations: Add SRI hashes or vendor static assets locally under `static/` for offline/intranet deployments.

**Spreadsheet Formula Injection & XML Escaping:**
- Risk: User-entered strings (`notes`, `first_name`, `brand`) could inject formulas in Excel/CSV or break ReportLab XML paragraphs.
- Files: `apps/reports/exports.py:21-48,198-203`
- Current mitigation: Already mitigated via `sanitize_spreadsheet_value` (prefixes `'`) and `xml.sax.saxutils.escape`.

## Performance Bottlenecks

**Duplicate Dashboard / Report Queries & Unindexed Filter Fields:**
- Problem: `dashboard` (`config/views.py`) and `get_permitted_summary_data` (`apps/reports/services.py`) execute full-table `Count`/`Sum` aggregates and `icontains` text searches on every request without caching or search indexes.
- Files: `config/views.py:15-76`, `apps/reports/services.py:28-118`
- Cause: Acceptable for mid-sized ITAMS datasets, but `icontains` queries cannot use standard B-Tree indexes.
- Improvement path: Add database indexes on frequently filtered columns (`Asset.status`, `Employee.status`, `Employee.department`, `Assignment.return_date`, `Assignment.assigned_date`) if row counts grow large.

**PDF Export Memory Usage on Very Large Datasets:**
- Problem: `export_pdf_response` (`apps/reports/exports.py:137-269`) builds all ReportLab `Paragraph` and `Table` objects in memory before streaming.
- Files: `apps/reports/exports.py:137-269`
- Cause: `SimpleDocTemplate` requires the full table flowable upfront to paginate and style repeating headers.
- Improvement path: Enforce an upper export row limit or async background job only if tables scale to tens of thousands of rows.

## Fragile Areas

**Sidebar Active Link Highlighting:**
- Files: `templates/base.html:261,271,281,291,301,310`
- Why fragile: Uses substring checks like `{% if '/employees/' in request.path %}` which matches `/reports/employees/` too (`Employees` and `Reports` both appear active on `/reports/employees/`).
- Safe modification: Check `request.resolver_match.url_name` or `request.path.startswith('/employees/')` (not substring `in`).
- Test coverage: Not currently asserted in `apps/accounts/tests.py` or `apps/reports/tests.py`.

**Windows Path Case in `gsd-tools.cjs` `in_nested_subdir`:**
- Files: `C:\Users\mdasi\.gemini\antigravity\get-shit-done\bin\gsd-tools.cjs`
- Why fragile: `c:\Users\...` vs `C:/Users/...` casing can report `in_nested_subdir: true` at repository root on Windows.
- Safe modification: Verify `git rev-parse --show-toplevel` directly rather than running `git init` blindly.

## Scaling Limits

- **Test Database Overhead:** Each `manage.py test` run creates and migrates `test_django_itams_db` on MySQL (~2–3 minutes for 53 tests). Passing `--keepdb` speeds local development iterations, while clean runs validate full migrations.
- **Database Connections:** `CONN_MAX_AGE = 60` (`config/settings.py:110`); suitable for moderate WSGI worker concurrency.

## Dependencies at Risk

**Python 3.14.6 Bleeding-Edge Runtime:**
- Risk: `Pipfile` pins `python_version = "3.14"` (`3.14.6`). While `Django 5.2.19`, `PyMySQL 1.2.4`, `openpyxl 3.1.5`, and `reportlab 5.1.3` currently work and pass all 53 tests, newer third-party packages added later may lack prebuilt wheels for Python 3.14.
- Impact: Installing C-extension packages in future phases could require build tools or newer package versions.
- Migration plan: Verify compatibility in `pipenv` before adding new libraries.

## Test Coverage Gaps

**Direct `AssetCategory` Admin & CRUD Edge Cases:**
- What's not tested: `AssetCategoryForm` (`apps/assets/forms.py`), `ProtectedError` on deleting assigned employees/assets, and `seed_demo_data` management command (`apps/employees/management/commands/seed_demo_data.py`).
- Files: `apps/assets/forms.py`, `apps/employees/views.py`, `apps/assets/views.py`, `apps/employees/management/commands/seed_demo_data.py`
- Risk: Unhandled 500 error if a user tries to delete an assigned asset/employee.
- Priority: Medium

**Client-Side JavaScript Behavior:**
- What's not tested: Automated tests do not execute browser JS for `templates/accounts/user_permissions.html` checkbox auto-toggling or `templates/reports/summary_report.html` Chart.js rendering.
- Files: `templates/accounts/user_permissions.html`, `templates/reports/summary_report.html`
- Risk: JS regressions would not be caught by `django.test.TestCase` alone (backend validation in `UserPermissionsForm` and `chart_data` JSON structure are covered).
- Priority: Low

---

*Concerns audit: 2026-12-11*
