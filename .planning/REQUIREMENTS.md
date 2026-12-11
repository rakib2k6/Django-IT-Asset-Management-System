# Requirements: Django ITAMS Finalization & Portfolio Readiness

**Defined:** 2026-12-11
**Core Value:** Every IT asset's lifecycle, assignment history, and user access privilege remains accurate, traceable, and strictly enforced at the backend.

## v1 Requirements

Requirements for the ITAMS completion, stabilization, and portfolio readiness milestone (`v1.1`). Each requirement maps to a dedicated roadmap phase.

### Integrity & Bug Fixes

- [ ] **FIX-01**: Deleting an Employee or Asset referenced by an `Assignment` catches `ProtectedError` and shows a clear Bootstrap alert instead of raising a 500 error.
- [ ] **FIX-02**: Sidebar active link highlighting uses exact/prefix URL matching so `/reports/employees/`, `/reports/assets/`, and `/reports/assignments/` highlight only `Reports`.
- [ ] **FIX-03**: Jazzmin topmenu `permissions` matches `accounts.view_user`, unused workspace artifacts (`db.sqlite3` / unused dependencies) are reviewed, and assignment/RBAC edge cases are hardened.
- [ ] **FIX-04**: Employee, Asset, Assignment, and User list views include consistent Bootstrap 5 pagination preserving active search/filter parameters.

### Audit Trail & Activity Logs

- [ ] **AUDIT-01**: System defines a lightweight `AuditLog` model storing actor (`User` / username snapshot), action type, target model, target identifier, summary description, and timestamp.
- [ ] **AUDIT-02**: Employee, Asset, Assignment (including Return), Normal User, and Permission mutations automatically record `AuditLog` entries without breaking atomic transactions.
- [ ] **AUDIT-03**: Super Administrator can view, search, and filter the Audit Trail in a dedicated Bootstrap 5 page, while Normal Users and unauthenticated requests are blocked (`403` / login redirect).

### Dashboard, Reports & UI/UX Polish

- [ ] **UIUX-01**: Dashboard KPIs (`config/views.py`) and Reports metrics (`apps/reports/services.py`) match database state identically across all statuses and charts.
- [ ] **UIUX-02**: All CRUD actions across `employees`, `assets`, and `assignments` emit consistent `django.contrib.messages` success/warning feedback rendered via Bootstrap 5 alerts.
- [ ] **UIUX-03**: Responsive layout, Bootstrap 5 form/table consistency, and friendly error pages (`403.html`, `404.html`) are verified across all modules.

### Comprehensive Functional Testing

- [ ] **TEST-01**: `apps/employees/tests.py`, `apps/assets/tests.py`, and `apps/assignments/tests.py` contain comprehensive unit, form, and view functional tests covering CRUD, filters, pagination, `ProtectedError`, and double-assignment protection.
- [ ] **TEST-02**: Automated tests verify `AuditLog` creation across modules, Audit Trail filtering, and Super Administrator-only access enforcement.
- [ ] **TEST-03**: Full test suite (`python manage.py test`), `python manage.py check`, and `python manage.py makemigrations --check --dry-run` pass cleanly.

### Documentation & Portfolio Preparation

- [ ] **DOCS-01**: `README.md` provides clear, portfolio-ready documentation covering project overview, architecture, all modules (including Audit Trail & Reports), setup, demo data, URLs, and testing commands.
- [ ] **DOCS-02**: `.env.example` template (with placeholder values only) is added and final repository/Git verification passes with zero uncommitted artifacts or leaked secrets.

## v2 Requirements

Deferred beyond this finalization milestone.

### Future Enhancements

- **AUTH-05**: Force password change on first login for newly created Normal User accounts.
- **UIUX-04**: Dedicated `AssetCategory` CRUD UI outside Django Admin.
- **NOTF-01**: Scheduled email digests or overdue assignment reminders.

## Out of Scope

| Feature | Reason |
|---------|--------|
| Rebuilding existing CRUD or Reports modules | Core modules are already complete and verified by 53 passing tests |
| Custom Role database model | Built-in Django `PermissionsMixin` + `MODULE_PERMISSION_CONFIG` already meets authorization goals |
| React/Vue SPA rewrite | Server-rendered Bootstrap 5 templates match project architecture and scope |
| Multi-tenant organization isolation | Single-organization ITAMS scope is appropriate for portfolio & internship showcase |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| FIX-01 | Phase 1 | Pending |
| FIX-02 | Phase 1 | Pending |
| FIX-03 | Phase 1 | Pending |
| FIX-04 | Phase 1 | Pending |
| AUDIT-01 | Phase 2 | Pending |
| AUDIT-02 | Phase 2 | Pending |
| AUDIT-03 | Phase 2 | Pending |
| UIUX-01 | Phase 3 | Pending |
| UIUX-02 | Phase 3 | Pending |
| UIUX-03 | Phase 3 | Pending |
| TEST-01 | Phase 4 | Pending |
| TEST-02 | Phase 4 | Pending |
| TEST-03 | Phase 4 | Pending |
| DOCS-01 | Phase 5 | Pending |
| DOCS-02 | Phase 5 | Pending |

**Coverage:**
- v1 requirements: 15 total
- Mapped to phases: 15
- Unmapped: 0 ✓

---
*Requirements defined: 2026-12-11*
*Last updated: 2026-12-11 after initial definition and roadmap mapping*
