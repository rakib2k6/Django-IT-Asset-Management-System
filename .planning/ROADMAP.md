# Roadmap: Django ITAMS Finalization & Portfolio Readiness

## Overview

ITAMS already delivers working authentication, Normal User permission management, Employee/Asset/Assignment CRUD, Dashboard KPIs, and Reports with CSV/Excel/PDF exports (verified by 53 passing tests). This milestone stabilizes known edge cases surfaced in `.planning/codebase/CONCERNS.md`, adds a lightweight Audit Trail, polishes UI/UX consistency and feedback, expands automated functional testing across every app, and prepares repository documentation for professional portfolio and internship review.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3, 4, 5): Planned milestone work
- Decimal phases (e.g., 1.1): Urgent insertions if needed (marked with INSERTED)

- [ ] **Phase 1: Integrity, Bug Fixes & Pagination** - Fix `ProtectedError` delete crashes, sidebar active-link matching, Jazzmin/auth polish, and add CRUD list pagination.
- [ ] **Phase 2: Audit Trail / Activity Logs** - Implement `AuditLog` model, record mutations across modules, and build Super Admin Audit Trail viewer.
- [ ] **Phase 3: Dashboard, Reports & UI/UX Polish** - Verify Dashboard/Reports metric parity, unify CRUD alert feedback, and review responsive Bootstrap 5 UI & error templates.
- [ ] **Phase 4: Project-Wide Functional Testing** - Populate comprehensive functional tests in `employees`, `assets`, `assignments`, plus Audit Trail and regression checks.
- [ ] **Phase 5: Portfolio Documentation & Final Verification** - Finalize `README.md`, add `.env.example`, verify security/Git hygiene, and complete final checks.

## Phase Details

### Phase 1: Integrity, Bug Fixes & Pagination
**Goal**: Eliminate known runtime edge cases (`ProtectedError`, sidebar route matching, Jazzmin config mismatch) and add consistent pagination to all CRUD list views without breaking existing functionality.
**Depends on**: Nothing (first phase of finalization milestone)
**Requirements**: [FIX-01, FIX-02, FIX-03, FIX-04]
**Success Criteria** (what must be TRUE):
  1. Attempting to delete an Employee or Asset referenced by an Assignment displays a friendly Bootstrap warning message and redirects safely instead of raising an unhandled 500 `ProtectedError`.
  2. Navigating to `/reports/employees/`, `/reports/assets/`, or `/reports/assignments/` highlights only `Reports` in the sidebar, never duplicating active state on `Employees`, `Assets`, or `Assignments`.
  3. Employee, Asset, Assignment, and Normal User list pages paginate smoothly while preserving active search and filter query parameters.
  4. Jazzmin `topmenu_links` references `accounts.view_user` and workspace cleanup removes obsolete clutter without affecting migrations or MySQL connectivity.
**Plans**: TBD

### Phase 2: Audit Trail / Activity Logs
**Goal**: Provide a lightweight, tamper-safe Activity Log capturing key ITAMS operations and exposing a searchable Super Admin Audit Trail page.
**Depends on**: Phase 1
**Requirements**: [AUDIT-01, AUDIT-02, AUDIT-03]
**Success Criteria** (what must be TRUE):
  1. Creating, updating, or deleting Employees, Assets, Assignments (including Return), Normal Users, Passwords, and Permissions creates accurate `AuditLog` rows with actor, action, target, details, and timestamp.
  2. Super Administrator can browse, search, and filter Audit Logs in a responsive Bootstrap 5 view (`/accounts/audit-logs/` or `/audit-logs/`).
  3. Normal Users and unauthenticated requests are blocked from viewing Audit Logs (`403 Forbidden` / login redirect), and existing module workflows remain unaffected.
**Plans**: TBD

### Phase 3: Dashboard, Reports & UI/UX Polish
**Goal**: Ensure consistent user feedback, responsive Bootstrap 5 layout, clean error handling (`403`/`404`), and verified Dashboard-to-Reports numeric parity.
**Depends on**: Phase 2
**Requirements**: [UIUX-01, UIUX-02, UIUX-03]
**Success Criteria** (what must be TRUE):
  1. Dashboard KPI numbers (`config/views.py`) and Reports Summary counts (`apps/reports/services.py`) match database state identically across all statuses.
  2. Every create, update, delete, and return action across `employees`, `assets`, and `assignments` displays a clear Bootstrap 5 feedback message (`django.contrib.messages`).
  3. A clean Bootstrap 5 `404.html` page complements `403.html`, and all templates maintain consistent responsive spacing and accessible form labels across viewports.
**Plans**: TBD

### Phase 4: Project-Wide Functional Testing
**Goal**: Achieve complete automated test coverage across all ITAMS apps (`employees`, `assets`, `assignments`, `accounts`, `reports`), including new fixes and Audit Trail behavior.
**Depends on**: Phase 3
**Requirements**: [TEST-01, TEST-02, TEST-03]
**Success Criteria** (what must be TRUE):
  1. `apps/employees/tests.py`, `apps/assets/tests.py`, and `apps/assignments/tests.py` thoroughly test CRUD, search/filtering, pagination, `ProtectedError` handling, and double-assignment prevention.
  2. Audit Trail creation, filtering, and Super Admin access control pass automated tests.
  3. `python manage.py check`, `python manage.py makemigrations --check --dry-run`, and `python manage.py test -v 2` pass 100% cleanly against MySQL.
**Plans**: TBD

### Phase 5: Portfolio Documentation & Final Verification
**Goal**: Polish project documentation, environment templates, and Git repository state for professional portfolio and internship presentation.
**Depends on**: Phase 4
**Requirements**: [DOCS-01, DOCS-02]
**Success Criteria** (what must be TRUE):
  1. `README.md` presents clear project overview, architecture, permissions matrix, Audit Trail, Reports/Exports, setup steps, demo data instructions, URLs, and test commands.
  2. `.env.example` exists with safe placeholder keys only, `.env` remains untracked, and `git status` is clean on `origin/main` after final verification.
**Plans**: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Integrity, Bug Fixes & Pagination | 0/TBD | Not started | - |
| 2. Audit Trail / Activity Logs | 0/TBD | Not started | - |
| 3. Dashboard, Reports & UI/UX Polish | 0/TBD | Not started | - |
| 4. Project-Wide Functional Testing | 0/TBD | Not started | - |
| 5. Portfolio Documentation & Final Verification | 0/TBD | Not started | - |
