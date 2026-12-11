# External Integrations

**Analysis Date:** 2026-12-11

## APIs & External Services

**Frontend CDNs:**
- jsDelivr CDN - Serves Bootstrap `5.3.3` CSS/JS, Bootstrap Icons `1.11.3`, and Chart.js `4.4.3` in `templates/base.html`, `templates/accounts/login.html`, and `templates/reports/summary_report.html`.
  - SDK/Client: `<link>` and `<script>` tags (no local bundler/npm pipeline).
  - Auth: None (public CDN).

**External REST/Webhook APIs:**
- Not detected — ITAMS runs self-contained within Django without external REST API clients or payment/cloud SDKs.

## Data Storage

**Databases:**
- MySQL (`django.db.backends.mysql`, `charset: utf8mb4`, `CONN_MAX_AGE: 60`) configured in `config/settings.py`.
  - Connection: `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` environment variables.
  - Client: Django ORM + `PyMySQL` `1.2.4`.
- Note: `db.sqlite3` file exists in root (gitignored) from initial/local workspace history, not active in `config/settings.py`.

**File Storage:**
- Local filesystem only (`static/` and `staticfiles/` for static assets; `media/` directory exists). No cloud object storage configured.

**Caching:**
- None (default Django local-memory / per-request DB queries).

## Authentication & Identity

**Auth Provider:**
- Custom Django Authentication (`AUTH_USER_MODEL = "accounts.User"` in `apps/accounts/models.py` extending `AbstractBaseUser` and `PermissionsMixin`).
  - Implementation: Username-based login (`USERNAME_FIELD = "username"`, `REQUIRED_FIELDS = ["email", "first_name", "last_name"]`) handled by `ITAMSLoginView` in `apps/accounts/views.py`, POST logout via `django.contrib.auth.views.LogoutView`, and Django's built-in `Permission` / `user_permissions` M2M model.
  - Admin restriction: `AdminAccessRestrictionMiddleware` (`apps/accounts/middleware.py`) and custom `admin.site.has_permission` (`apps/accounts/admin.py`) restrict `/admin/` strictly to active superusers (`is_active and is_staff and is_superuser`).

## Monitoring & Observability

**Error Tracking:**
- None (standard Django `DEBUG` / HTTP error templates such as `templates/403.html`).

**Logs:**
- Default Django console/WSGI logging (no custom `LOGGING` configuration in `config/settings.py`).

## CI/CD & Deployment

**Hosting:**
- Local development / standard Django WSGI-ASGI host (`config/wsgi.py`, `config/asgi.py`).

**CI Pipeline:**
- None detected in repository (no `.github/workflows/` directory).

## Environment Configuration

**Required env vars:**
- `SECRET_KEY` - Django cryptographic signing key
- `DEBUG` - Boolean string (`"True"` / `"False"`)
- `ALLOWED_HOSTS` - Comma-separated hostnames
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` - MySQL database credentials and endpoint

**Secrets location:**
- `.env` file at repository root (contains environment configuration; listed in `.gitignore` and never committed).

## Webhooks & Callbacks

**Incoming:**
- None

**Outgoing:**
- None

---

*Integration audit: 2026-12-11*
