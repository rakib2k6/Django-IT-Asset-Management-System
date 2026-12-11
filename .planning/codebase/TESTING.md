# Testing Patterns

**Analysis Date:** 2026-12-11

## Test Framework

**Runner:**
- Django built-in `TestCase` test runner (`django.test.TestCase`)
- Settings module: `config.settings` (executed via `manage.py`)

**Assertion Library:**
- Django `TestCase` assertions (`assertEqual`, `assertRedirects`, `assertContains`, `assertNotContains`, `assertTrue`, `assertFalse`, `assertIn`, `assertNotIn`) plus standard `unittest` assertions.

**Run Commands:**
```bash
pipenv run python manage.py check                          # Django system checks
pipenv run python manage.py makemigrations --check --dry-run  # Verify no unmigrated model changes
pipenv run python manage.py test -v 2                      # Run full test suite (53 tests)
pipenv run python manage.py test apps.accounts -v 2         # Run accounts & access control tests (34 tests)
pipenv run python manage.py test apps.reports -v 2          # Run reports & export tests (19 tests)
```

## Test File Organization

**Location:**
- Tests are co-located inside each app's `tests.py` file.

**Current Coverage Distribution:**
- `apps/accounts/tests.py` (1,109 lines, 34 tests) - Comprehensive coverage across 6 test classes (`AuthenticationPhaseTests`, `UserManagementPhaseTests`, `IndividualPermissionManagementPhaseTests`, `BackendAccessControlPhaseTests`, `UserInterfacePhaseTests`, `FinalIntegrationPhaseTests`).
- `apps/reports/tests.py` (693 lines, 19 tests) - Comprehensive coverage across 6 test classes (`ReportsFoundationPhaseTests`, `ReportsDashboardPhaseTests`, `EmployeeReportsPhaseTests`, `AssetReportsPhaseTests`, `AssignmentReportsPhaseTests`, `SummaryReportsChartsPhaseTests`, `ReportsExportAndIntegrationPhaseTests`).
- `apps/employees/tests.py`, `apps/assets/tests.py`, `apps/assignments/tests.py` (3 lines each) - Empty default placeholders (existing CRUD & assignment workflows are exercised via `apps/accounts/tests.py`).

## Test Structure

**Suite Organization:**
```python
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class ExamplePhaseTests(TestCase):
    def setUp(self):
        self.superadmin = User.objects.create_superuser(...)
        self.normal_user = User.objects.create_user(...)

    def test_behavior(self):
        self.client.force_login(self.normal_user)
        response = self.client.get(reverse("..."))
        self.assertEqual(response.status_code, 403)
```

**Patterns:**
- **Test Isolation:** Uses Django `TestCase` wrapping each test in a transaction against the auto-created `test_django_itams_db` MySQL database (migrated cleanly from all migrations including `reports.0001_initial`).
- **Auth Helpers:** Uses `self.client.force_login(user)` for authorized endpoint checks and `self.client.post(reverse("accounts:login"), ...)` when testing authentication, inactive accounts, and landing redirects.
- **Multi-Session Checks:** Uses `self.client_class()` to simulate simultaneous Admin + Normal User sessions (e.g., verifying permission updates or deactivation take effect on the user's next request).
- **Permission Granting:** Tests fetch `Permission.objects.get(content_type__app_label=..., codename=...)` and assign via `user.user_permissions.set(...)` or POST to `accounts:user_permissions`.

## Mocking

**Framework:** Not used (`unittest.mock` not needed in current test suite).

**What to Mock:**
- Nothing mocked currently; views, MySQL ORM queries, Django permissions, CSV parsing (`csv.reader`), OpenPyXL workbooks (`openpyxl.load_workbook`), and ReportLab PDF byte generation are tested end-to-end against real objects.

**What NOT to Mock:**
- Do not mock `user.has_perm` or permission decorators when testing access control — test real `Permission` assignments against real views.

## Fixtures and Factories

**Test Data:**
- Inline ORM creation inside `setUp()` and test methods (`User.objects.create_user`, `Employee.objects.create`, `AssetCategory.objects.create`, `Asset.objects.create`, `Assignment.objects.create`, and `Employee.objects.bulk_create` for multi-page PDF testing).
- Demo seed command exists for manual exploration: `python manage.py seed_demo_data` (`apps/employees/management/commands/seed_demo_data.py`).

**Location:**
- No external JSON/YAML fixtures or `factory_boy` factories.

## Coverage

**Requirements:** None enforced via CI or `coverage` threshold in `Pipfile`.

**Observed Test Scope:**
- All 53 tests pass against MySQL (`Ran 53 tests in 178.310s`, `OK`).
- Note: Full suite against MySQL takes ~3 minutes due to initial test database creation and migrations.

## Test Types

**Unit / Form Tests:**
- Form validation (unique username/email, unrestricted passwords, View-dependency validation on `UserPermissionsForm`, rejecting `accounts.*` permissions).

**Integration / View Tests:**
- Full HTTP request/response tests via `self.client` verifying redirects, `403` access denied, `404` superuser protection, DB mutations, HTML template button visibility (`assertContains` / `assertNotContains` with `django.utils.html.escape` for query strings), and binary CSV/XLSX/PDF export payloads.

**E2E / Browser Tests:**
- Not used (no Selenium/Playwright browser suite configured).

## Common Patterns

**Testing Permission Matrix Endpoints:**
```python
for url in protected_urls:
    self.assertEqual(self.client.get(url).status_code, 403)
```

**Testing Binary Exports:**
```python
wb = load_workbook(io.BytesIO(resp.content))
self.assertTrue(pdf_resp.content.startswith(b"%PDF-"))
```

---

*Testing analysis: 2026-12-11*
