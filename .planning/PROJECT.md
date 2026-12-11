# Django IT Asset Management System (ITAMS)

## What This Is

Django IT Asset Management System (ITAMS) is a web-based IT asset, employee, and allocation tracking application built with Python 3.14, Django 5.2, MySQL 8, and Bootstrap 5. It enables organizations to manage employee directories, IT equipment inventory, asset assignments/returns, granular module-level permissions, and filtered operational reports with CSV, Excel, and PDF exports.

## Core Value

Every IT asset's lifecycle, assignment history, and user access privilege remains accurate, traceable, and strictly enforced at the backend.

## Requirements

### Validated

- ✓ Custom username-based authentication (`accounts.User`), login/logout, and Super Admin Normal User management (`apps/accounts/`) — existing
- ✓ Individual module-wise permission matrix (`MODULE_PERMISSION_CONFIG`) enforcing View dependency and Django Admin restriction (`apps/accounts/permissions.py`, `apps/accounts/middleware.py`) — existing
- ✓ Employee directory CRUD and `seed_demo_data` management command (`apps/employees/`) — existing
- ✓ `AssetCategory` and `Asset` inventory CRUD with search, status, and category filters (`apps/assets/`) — existing
- ✓ Transactional asset assignment, update, return, and delete workflows synchronizing `Asset.status` via `select_for_update()` (`apps/assignments/`) — existing
- ✓ Permission-protected Dashboard KPI summary (`config/views.py`) — existing
- ✓ Permission-aware Reports Center, Employee/Asset/Assignment filtered reports, dynamic Chart.js summaries, and formula-safe CSV/XLSX/PDF exports (`apps/reports/`) — existing

### Active

- [ ] **FIX-01**: Handle `ProtectedError` gracefully on Employee and Asset deletion with clear user feedback instead of unhandled 500 errors
- [ ] **FIX-02**: Fix sidebar active-link matching in `templates/base.html` so `/reports/*` routes do not double-highlight module links
- [ ] **FIX-03**: Align Jazzmin topmenu permission (`accounts.view_user`), review unused dependencies (`django-filter`) / `db.sqlite3`, and harden auth/RBAC edge cases
- [ ] **FIX-04**: Add consistent pagination preserving GET filters to Employee, Asset, Assignment, and User list views
- [ ] **FIX-05**: Ensure uniform `django.contrib.messages` feedback across all CRUD actions (`employees`, `assets`, `assignments`)
- [ ] **AUDIT-01**: Implement a lightweight `AuditLog` model capturing user actions across Employees, Assets, Assignments, Users, and Permissions
- [ ] **AUDIT-02**: Integrate automatic audit log recording into existing CRUD, Return, Activation, Password Reset, and Permission workflows
- [ ] **AUDIT-03**: Add a Super Administrator-only Audit Trail viewer with search/filter and Bootstrap 5 layout
- [ ] **UIUX-01**: Audit Dashboard and Reports metric accuracy and ensure consistent responsive Bootstrap 5 UI/UX and error pages (`403.html`, `404.html`)
- [ ] **TEST-01**: Populate comprehensive functional tests in `apps/employees/tests.py`, `apps/assets/tests.py`, `apps/assignments/tests.py`, and Audit Log tests
- [ ] **DOCS-01**: Finalize `README.md`, add `.env.example`, and complete portfolio presentation checks

### Out of Scope

- Rebuilding working core modules (`accounts`, `employees`, `assets`, `assignments`, `reports`) from scratch — preserve existing working code and Git history
- Custom Role database model or multi-tenant SaaS architecture — built-in Django `PermissionsMixin` + `user_permissions` meets scope without extra complexity
- Scheduled automated email reports or background Celery workers — outside basic-to-mid-level portfolio scope
- Frontend SPA rewrite (React/Vue) — server-rendered Django templates with Bootstrap 5 remain the architecture

## Context

- Existing codebase mapped in `.planning/codebase/` (`STACK.md`, `INTEGRATIONS.md`, `ARCHITECTURE.md`, `STRUCTURE.md`, `CONVENTIONS.md`, `TESTING.md`, `CONCERNS.md`) on 2026-12-11.
- Existing test suite passes all 53 tests (`apps/accounts/tests.py` and `apps/reports/tests.py`) against MySQL `test_django_itams_db`.
- Known gaps surfaced by codebase mapping: unhandled `ProtectedError` on Employee/Asset delete when assignments exist, substring sidebar active checks, lack of pagination on CRUD list pages, missing Audit Trail/Activity Logs, empty `tests.py` files in `employees`/`assets`/`assignments`, and incomplete portfolio polish in `README.md` (currently mixed Bengali/English without `.env.example` or Audit Log docs).

## Constraints

- **Tech Stack**: Python 3.14.6, Django 5.2.19, MySQL 8 (`utf8mb4`), Bootstrap 5 — keep existing stack and architecture
- **Workflow Governance**: Incremental phase-by-phase execution; explicit user approval required before executing each phase
- **Git Hygiene**: Preserve existing commit history; stage exact file paths only (never `git add .` or `.env`)
- **Simplicity**: Basic-to-mid-level complexity; avoid over-engineering

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Use interactive approval workflow (`mode: interactive`) | User explicitly required approval before executing each phase | — Pending |
| Build lightweight `AuditLog` view for Super Admin only | Matches existing User Management governance without expanding Normal User scope | — Pending |
| Keep `AUTH_PASSWORD_VALIDATORS = []` unless requested otherwise | Preserves existing project decision while noting security tradeoff in docs | — Pending |
| Prioritize bug fixes & integrity before Audit Trail and testing | Resolves known 500/UI issues first so new tests verify clean behavior | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd-complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-12-11 after initialization*
