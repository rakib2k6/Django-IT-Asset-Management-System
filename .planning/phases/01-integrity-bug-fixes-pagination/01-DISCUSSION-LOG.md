# Phase 1: Integrity, Bug Fixes & Pagination - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-12-11
**Phase:** 1-Integrity, Bug Fixes & Pagination
**Areas discussed:** ProtectedError on Delete, CRUD List Pagination, Sidebar Matching & Cleanup

---

## ProtectedError on Delete

| Option | Description | Selected |
|--------|-------------|----------|
| Both (Recommended) | Warn & disable delete on the confirmation page AND catch ProtectedError on POST with a danger/warning alert | ✓ |
| POST redirect only | Keep confirmation page unchanged and catch ProtectedError on POST redirect with an error message | |
| You decide | Choose the cleanest UX matching existing ITAMS templates | |

| Option | Description | Selected |
|--------|-------------|----------|
| Assignment count + guidance (Recommended) | Mention Assignment count and advise returning/deleting assignments or marking Inactive/Retired instead | ✓ |
| Generic blocked message | Simply state deletion is not allowed because related assignments exist | |
| You decide | Let the agent decide | |

**User's choice:** Both — Warn & disable delete on confirmation page AND catch `ProtectedError` on POST, mentioning Assignment count and advising returning/deleting assignments or marking Inactive/Retired.
**Notes:** Prevents 500 errors even if a POST request is sent directly while giving clear pre-submit feedback on GET.

---

## CRUD List Pagination

| Option | Description | Selected |
|--------|-------------|----------|
| 15 items per page (Recommended) | Matches existing Reports pagination (`apps/reports/services.py`) | ✓ (Default on skip) |
| 10 items per page | Tighter tables for smaller screens | |
| 20 items per page | Fewer page turns for medium directories | |

| Option | Description | Selected |
|--------|-------------|----------|
| Preserve GET filters + range counts (Recommended) | Preserve active GET filters across page links and show range counts (e.g. Showing 1-15 of 30) | ✓ (Default on skip) |
| Simple Previous / Page X of Y / Next | Preserve active GET filters with simple controls matching Reports | |
| You decide | Let the agent decide | |

**User's choice:** User skipped both prompts; applied recommended defaults (`15 items per page`, preserving GET filters and showing range counts).
**Notes:** Keeps CRUD list views consistent with Reports pagination.

---

## Sidebar Matching & Cleanup

| Option | Description | Selected |
|--------|-------------|----------|
| Keep Pipfile untouched, remove stale db.sqlite3 (Recommended) | Avoid altering `Pipfile.lock` unnecessarily and delete stale untracked `db.sqlite3` if unused | ✓ (Default) |
| Keep both untouched | Only fix code/config bugs (`accounts.view_user` & sidebar matching) | |
| Remove `django-filter` and `db.sqlite3` | Prune unused dependency from `Pipfile` as well | |

| Option | Description | Selected |
|--------|-------------|----------|
| URL/prefix matching (Recommended) | Use `request.resolver_match.url_name` or path prefix matching so `/reports/*` highlights only `Reports` | ✓ |
| You decide | Use the cleanest Django template approach in `base.html` | |

**User's choice:** Keep `Pipfile` untouched, delete stale untracked `db.sqlite3` if unused, and use URL/prefix matching in `templates/base.html`.
**Notes:** Also aligns `config/settings.py` Jazzmin `topmenu_links` permission to `accounts.view_user`.

---

## the agent's Discretion

- Placement/sharing of the pagination + querystring helper across apps without over-engineering.
- Exact alert wording and range-count footer markup matching Bootstrap 5 conventions.

## Deferred Ideas

None — discussion stayed within Phase 1 scope.
