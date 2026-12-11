# Phase 1: Integrity, Bug Fixes & Pagination - Context

**Gathered:** 2026-12-11
**Status:** Ready for planning

<domain>
## Phase Boundary

Eliminate known runtime edge cases (`ProtectedError` crashes on Employee/Asset deletion, duplicate sidebar active-link highlighting under `/reports/*`, Jazzmin topmenu permission mismatch, and stale `db.sqlite3` cleanup) and add consistent pagination preserving active search/filter parameters across Employee, Asset, Assignment, and Normal User list views.

</domain>

<decisions>
## Implementation Decisions

### ProtectedError on Delete (FIX-01)
- **D-01:** Handle dependent Assignment records in BOTH places:
  1. On the delete confirmation GET pages (`templates/employees/employee_confirm_delete.html`, `templates/assets/asset_confirm_delete.html`), show a clear warning alert stating how many `Assignment` records reference the item, advise returning/deleting assignments or marking the Employee Inactive / Asset Retired instead, and disable/hide the confirm delete button when blocked.
  2. On the POST delete handlers (`apps/employees/views.py:employee_delete`, `apps/assets/views.py:asset_delete`), catch `django.db.models.ProtectedError`, emit a helpful `messages.error(...)` / `messages.warning(...)` citing the blocking `Assignment` count and guidance, and redirect safely back to the list page instead of raising a 500 error.

### CRUD List Pagination (FIX-04)
- **D-02:** Paginate `employee_list` (`apps/employees/views.py`), `asset_list` (`apps/assets/views.py`), `assignment_list` (`apps/assignments/views.py`), and `user_list` (`apps/accounts/views.py`) at **15 items per page** (matching `apps/reports/services.py:paginate_queryset`).
- **D-03:** Preserve active GET search and filter query parameters across page links (omitting `page`), and display range counts (`Showing X–Y of Z`) alongside Bootstrap 5 pagination controls (`Previous / Page X of Y / Next`).

### Sidebar Matching & Workspace Cleanup (FIX-02 & FIX-03)
- **D-04:** Update `templates/base.html` sidebar active-link checks to use exact/prefix URL or `request.resolver_match` matching so `/reports/employees/`, `/reports/assets/`, and `/reports/assignments/` highlight only `Reports` (never highlighting `Employees`, `Assets`, or `Assignments` simultaneously).
- **D-05:** Update `JAZZMIN_SETTINGS["topmenu_links"]` in `config/settings.py` from `auth.view_user` to `accounts.view_user` to match `AUTH_USER_MODEL = "accounts.User"`.
- **D-06:** Keep `Pipfile` and `Pipfile.lock` untouched (`django-filter` remains as-is to avoid unnecessary lockfile churn); remove stale untracked `db.sqlite3` from repository root since `config/settings.py` actively uses MySQL.

### the agent's Discretion
- Exact shared helper placement for pagination/querystring preservation (e.g., lightweight shared template/paginator utility or reusing `Paginator` + `urlencode` consistently across apps without over-engineering).
- Exact wording and Bootstrap 5 alert styling for `ProtectedError` warnings and range count footers, provided they match existing ITAMS card/table conventions.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Planning & Requirements
- `.planning/PROJECT.md` — Project goals, constraints, and validated baseline
- `.planning/REQUIREMENTS.md` — `FIX-01`, `FIX-02`, `FIX-03`, `FIX-04` specifications
- `.planning/ROADMAP.md` — Phase 1 scope, dependencies, and success criteria

### Codebase Maps & Known Concerns
- `.planning/codebase/CONCERNS.md` — `ProtectedError` bug details, sidebar active-link fragility, Jazzmin permission mismatch, and pagination gap
- `.planning/codebase/CONVENTIONS.md` — Django MVT, FBV, Bootstrap 5, and `django.contrib.messages` conventions
- `.planning/codebase/STRUCTURE.md` — App and template file locations

### Existing Source Files in Scope
- `apps/employees/views.py`, `templates/employees/employee_confirm_delete.html`, `templates/employees/employee_list.html`
- `apps/assets/views.py`, `templates/assets/asset_confirm_delete.html`, `templates/assets/asset_list.html`
- `apps/assignments/views.py`, `templates/assignments/assignment_list.html`
- `apps/accounts/views.py`, `templates/accounts/user_list.html`
- `templates/base.html`, `config/settings.py`

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `apps/reports/services.py` (`build_filter_querystring`, `paginate_queryset`): Existing clean pattern for `Paginator` + GET filter query-string preservation at 15 items per page.
- `templates/base.html` (`messages` alert block at lines 395–408): Already renders `messages.error` as `alert-danger` and `messages.warning` as `alert-warning`.

### Established Patterns
- Function-based views using `get_object_or_404`, `@login_required`, `@permission_required(..., raise_exception=True)`, and `@superadmin_required`.
- Separate GET confirmation templates for destructive actions (`employee_confirm_delete.html`, `asset_confirm_delete.html`) that mutate only on POST.

### Integration Points
- `Assignment.employee` and `Assignment.asset` use `on_delete=models.PROTECT` (`apps/assignments/models.py`), making `employee.assignments` and `asset.assignments` reverse managers directly inspectable before delete.

</code_context>

<specifics>
## Specific Ideas

- Protected delete messages should explicitly report the number of linked `Assignment` records and suggest returning/deleting those assignments or setting the Employee to `Inactive` / Asset to `Retired`.
- Pagination controls and range counts (`Showing X–Y of Z`) should match existing Bootstrap 5 card footers.

</specifics>

<deferred>
## Deferred Ideas

None — discussion stayed within Phase 1 scope (`FIX-01`..`FIX-04`).

</deferred>

---

*Phase: 01-integrity-bug-fixes-pagination*
*Context gathered: 2026-12-11*
