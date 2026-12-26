# VeriNest Backend

VeriNest's backend is a Django application that exposes a JSON API for rental listings, listing submissions, inspection requests, listing reports, and staff review. It is scoped to property listings in Ilorin, Kwara State.

## Contents

- [Technology and layout](#technology-and-layout)
- [Local setup](#local-setup)
- [Configuration](#configuration)
- [API conventions](#api-conventions)
- [Public API](#public-api)
- [Staff API](#staff-api)
- [Data model and review workflow](#data-model-and-review-workflow)
- [Management and administration](#management-and-administration)
- [Media handling](#media-handling)
- [Deployment notes](#deployment-notes)

## Technology and layout

- Python and Django 5.2
- SQLite by default
- Django sessions and staff permissions for administrator endpoints
- Local disk storage for uploaded listing images

The Python dependencies are listed in [`requirements.txt`](requirements.txt). The backend source is under `backend/`:

```text
backend/
├── config/                  # Django settings, root URL configuration, WSGI entry point
├── listings/
│   ├── management/commands/ # Custom Django management commands
│   ├── migrations/          # Database schema migrations
│   ├── admin.py             # Django admin registrations
│   ├── models.py            # Listings, images, requests, reports, status history
│   ├── urls.py              # API route table
│   └── views.py             # Validation, permissions, and JSON responses
├── manage.py
└── db.sqlite3               # Default local database, created by migrations
```

The Django project mounts the API at `/api/` and Django's built-in administration at `/django-admin/`.

## Local setup

From the repository root, create and activate a virtual environment, then install the Python dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create the database schema and a staff account:

```bash
cd backend
python manage.py migrate
python manage.py createsuperuser
```

Optionally create illustrative demo listings:

```bash
python manage.py seed_demo
```

Demo records are explicitly marked as demonstrations. Their sample descriptions state that they are not real homes or verified properties.

Start Django from the `backend/` directory:

```bash
python manage.py runserver
```

The local API is then available at `http://127.0.0.1:8000/api/`. The Django administration site is at `http://127.0.0.1:8000/django-admin/`.

Useful Django commands, run from `backend/`:

```bash
python manage.py check
python manage.py showmigrations
python manage.py migrate
```

## Configuration

Settings are read from environment variables in `backend/config/settings.py`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | `dev-only-change-me-before-deployment` | Django signing and session secret. Set a private, random value outside local development. |
| `DJANGO_DEBUG` | `True` | Enables Django debug mode only when the value, case-insensitively, is exactly `true`. Use `False` in deployment. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated hostnames accepted by Django. |
| `DJANGO_DATABASE_PATH` | `backend/db.sqlite3` | SQLite database file path. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated trusted origins, including scheme, for CSRF-protected browser requests. |

Example local environment setup:

```bash
export DJANGO_SECRET_KEY='replace-with-a-local-secret'
export DJANGO_DEBUG=True
export DJANGO_ALLOWED_HOSTS='localhost,127.0.0.1'
```

No `.env` loader is configured. Export variables in the shell or provide them through the process manager.

## API conventions

- API paths begin with `/api/`.
- Public listing data is returned as JSON. Rent and fee amounts are serialized as decimal strings; IDs are UUID strings.
- JSON request bodies use `Content-Type: application/json`, except listing submissions, which use `multipart/form-data` for image uploads.
- State-changing requests use `POST` and require a valid Django CSRF token. Call `GET /api/csrf/` first to obtain the `csrftoken` cookie and `csrfToken` response value. Send the token in the `X-CSRFToken` header. Keep the session and CSRF cookies with requests.
- Staff endpoints require a signed-in, active Django user with `is_staff=True`. Public endpoints do not require an account.
- Validation errors use this shape:

  ```json
  {
    "error": "A human-readable explanation.",
    "fields": {
      "field_name": "A field-specific explanation."
    }
  }
  ```

  The `fields` member is omitted when the error is not tied to a field.

## Public API

### `GET /api/csrf/`

Sets or refreshes the CSRF cookie and returns a token for subsequent state-changing requests.

```json
{ "csrfToken": "..." }
```

### `GET /api/listings/`

Returns approved, available listings only. The result is capped at 100 records; this endpoint does not paginate.

| Query parameter | Meaning |
| --- | --- |
| `q` | Case-insensitive search across title, area, address, and description. |
| `area` | Case-insensitive area match. |
| `type` | Exact property type: `apartment`, `self_contained`, `duplex`, or `house`. |
| `period` | `year` or `month`. Invalid values return a validation error. |
| `min_rent` | Minimum rent, inclusive. Must be a non-negative decimal amount. |
| `max_rent` | Maximum rent, inclusive. Must be a non-negative decimal amount. |
| `bedrooms` | Minimum bedroom count, inclusive; accepts a whole number from 0 to 30. |
| `sort` | `newest` (default), `rent_asc`, or `rent_desc`. Unrecognized values use newest-first ordering. |

Example:

```text
GET /api/listings/?area=Tanke&period=year&min_rent=300000&bedrooms=2&sort=rent_asc
```

Response envelope:

```json
{
  "count": 1,
  "results": [
    {
      "id": "listing-uuid",
      "title": "Three-bedroom apartment near Tanke",
      "property_type": "apartment",
      "property_type_label": "Apartment",
      "area": "Tanke",
      "address": "Tanke, Ilorin",
      "rent_amount": "650000.00",
      "rent_period": "year",
      "agency_fee": "65000.00",
      "legal_fee": null,
      "caution_fee": null,
      "bedrooms": 3,
      "bathrooms": 3,
      "description": "Listing description",
      "facilities": ["Parking", "Water supply"],
      "availability": true,
      "status": "approved",
      "agent": {
        "name": "Agent name",
        "phone": "08000000000",
        "role": "agent",
        "identity_review": "not_reviewed",
        "identity_reviewed_at": null
      },
      "property_inspected": false,
      "property_inspected_at": null,
      "is_demo": false,
      "images": [{ "url": "/api/images/1/", "alt": "Listing photo" }],
      "created_at": "2026-01-01T10:00:00+00:00",
      "updated_at": "2026-01-01T10:00:00+00:00"
    }
  ]
}
```

The `count` is the number of returned results after the 100-record cap.

### `GET /api/listings/<listing_id>/`

Returns one approved, available listing using the same public listing fields as above. Returns `404` when the UUID is unknown or the listing is not currently public.

### `GET /api/images/<image_id>/`

Streams an uploaded image when its listing is approved and available. Returns `404` if the image or public listing cannot be found. Remote image URLs are included directly in listing JSON and are not proxied by this endpoint.

### `POST /api/listings/submit/`

Submits a property for administrator review as `multipart/form-data`. A newly submitted listing is always `pending` and does not appear in public results until approved.

Required fields:

| Field | Accepted values or notes |
| --- | --- |
| `title` | Up to 180 characters. |
| `property_type` | `apartment`, `self_contained`, `duplex`, or `house`. |
| `area` | One of `Tanke`, `Fate`, `GRA`, `Basin`, `Adewole`, `Unity`, `Sango`, `Agbo-Oba`, `Taiwo`, `Kulende`, or `Other in Ilorin`. |
| `address` | Up to 240 characters. |
| `rent_amount` | Decimal amount greater than zero. |
| `rent_period` | `year` or `month`. |
| `description` | Up to 6,000 characters. |
| `submitter_name` | Name of the agent or landlord. |
| `submitter_phone` | Must contain 7 to 15 digits; punctuation is allowed. |
| `submitter_role` | `agent` or `landlord`. |
| `authorized` | Must be the string `true`, confirming authority and accuracy. |
| `photos` | At least one uploaded image. Repeat this field for multiple images. |

Optional fields are `agency_fee`, `legal_fee`, `caution_fee` (each a non-negative decimal or blank), `bedrooms` and `bathrooms` (whole numbers 0–30 or blank), `submitter_email`, and repeated `facilities` values. Allowed facility values are `Parking`, `Water supply`, `Prepaid meter`, `Fitted kitchen`, `Wardrobes`, `Security`, `Balcony`, and `Tiled floors`. Unsupported facility values are ignored.

Photos must be JPG, PNG, or WebP. Each file may be at most 5 MB, and no more than 8 files may be submitted. The content signature and filename extension are checked.

Successful response (`201 Created`):

```json
{
  "id": "listing-uuid",
  "reference": "A1B2C3D4",
  "status": "pending"
}
```

The `reference` is the first segment of the UUID in uppercase.

### `POST /api/listings/<listing_id>/inspection/`

Creates a follow-up request for an approved, available listing. Accepts JSON (or form data) with required `tenant_name` and `tenant_phone`; optional fields are `preferred_datetime` and `message`.

```json
{
  "tenant_name": "Ada Example",
  "tenant_phone": "08000000000",
  "preferred_datetime": "Saturday afternoon",
  "message": "Please call before visiting."
}
```

Text values are trimmed and limited to 120 characters for the name, 32 for the phone, 80 for the preferred time, and 2,000 for the message. Successful response (`201 Created`):

```json
{ "id": "request-uuid", "status": "new" }
```

This records a request for follow-up; the backend does not schedule or confirm an inspection.

### `POST /api/listings/<listing_id>/reports/`

Creates a report on an approved, available listing. `reason` is required. `details` and `reporter_contact` are optional.

```json
{
  "reason": "The property is no longer available",
  "details": "The contact said it was rented last week.",
  "reporter_contact": "08000000000"
}
```

Values are trimmed and limited to 120 characters for `reason`, 2,000 for `details`, and 120 for `reporter_contact`. Successful response (`201 Created`):

```json
{ "id": "report-uuid", "status": "open" }
```

## Staff API

All routes in this section, except the session status endpoint and login/logout, require an authenticated staff user. Mutating routes also require CSRF protection.

### Session management

| Method and path | Description |
| --- | --- |
| `GET /api/admin/session/` | Returns whether the current session belongs to an authenticated staff user and, if so, the username. |
| `POST /api/admin/login/` | Authenticates a Django username and password, then creates a session. Accepts JSON. |
| `POST /api/admin/logout/` | Ends the current Django session. |

Login request:

```json
{ "username": "admin", "password": "..." }
```

Successful login response:

```json
{ "authenticated": true, "username": "admin" }
```

Login rejects invalid credentials, inactive accounts, and accounts without staff status.

### Review queue and listing detail

| Method and path | Description |
| --- | --- |
| `GET /api/admin/overview/` | Returns dashboard counts, up to 30 pending/correction listings, up to 10 recent active inspection requests, and up to 10 non-closed reports. |
| `GET /api/admin/listings/<listing_id>/` | Returns a listing with private submission details and status history. |
| `GET /api/admin/images/<image_id>/` | Streams an uploaded listing image to staff. The response disables caching. |

Private listing responses add `submitter_email`, `status_reason`, `reviewed_at`, and `status_history` to the public listing fields. Each history item contains the previous and new status, reason, staff username (or `System`), and timestamp.

The overview `counts` object contains `pending`, `published`, `inspection_requests` (new requests), and `reports` (open reports).

### Review a listing

`POST /api/admin/listings/<listing_id>/action/` accepts JSON with an `action` and, where required, a `reason`.

| Action | Effect | Reason requirement |
| --- | --- | --- |
| `approve` | Sets status to `approved`, marks the listing available, and records review time. | Not required. |
| `reject` | Sets status to `rejected` and records review time. | Required. |
| `request_corrections` | Sets status to `corrections` and records review time. | Required. |
| `unpublish` | Sets status to `unpublished` and records review time. | Required. |
| `mark_unavailable` | Sets status to `unavailable`, sets availability to false, and records review time. | Optional; a default note is recorded if omitted. |
| `mark_available` | Restores an `unavailable` or `unpublished` listing to approved and available. | Not required. |
| `mark_agent_reviewed` | Marks the submitter's identity details as reviewed and records the review time. | Optional; a default note is recorded if omitted. |
| `mark_inspected` | Marks the property as inspected and records the time. | Required inspection record. |

Example:

```json
{ "action": "request_corrections", "reason": "Please add the total move-in charges." }
```

Each action creates a `ListingStatusChange` history record. Agent-detail review and property inspection are separate markers from listing approval. Public visibility requires both `status=approved` and `availability=true`.

### Update requests and reports

| Method and path | JSON body | Description |
| --- | --- | --- |
| `POST /api/admin/requests/<request_id>/` | `{ "status": "new" }`, `contacted`, or `closed` | Updates an inspection request. |
| `POST /api/admin/reports/<report_id>/` | `{ "status": "open" }`, `reviewing`, or `closed` | Updates a listing report. |

Both endpoints return the updated record or a validation error for an unsupported status.

## Data model and review workflow

- **`PropertyListing`** stores the property, rental, contact, review, availability, and demonstration fields. Listing IDs are UUIDs. Supported statuses are `pending`, `corrections`, `approved`, `rejected`, `unpublished`, and `unavailable`.
- **`ListingImage`** belongs to a listing and stores either an uploaded file or a remote image URL, plus alternative text.
- **`ListingStatusChange`** records review status history, optional reason, acting staff member, and timestamp.
- **`InspectionRequest`** stores a tenant's contact and follow-up details. Statuses are `new`, `contacted`, and `closed`.
- **`ListingReport`** stores a listing concern and optional reporter contact. Statuses are `open`, `reviewing`, and `closed`.

New public submissions enter `pending` with identity review and inspection both unset. Staff can request corrections, reject, approve, or otherwise change listing state. Approval makes a listing available. Agent identity review and physical inspection are independent fields and do not happen automatically when a listing is approved.

Fee fields are nullable. A missing fee is represented as JSON `null`; it is not converted to zero.

## Management and administration

The `seed_demo` command inserts six illustrative, approved demo listings and remote sample image URLs. It is safe to run repeatedly: existing demo records with matching titles are left unchanged.

Use `python manage.py createsuperuser` to create a staff account. Django's built-in administration is available at `/django-admin/` and supports managing listings, listing images, inspection requests, reports, and status history. The JSON staff API uses the same Django users and session authentication.

## Media handling

Uploaded files are stored below `backend/media/listing-photos/<year>/<month>/`. In development, Django serves `/media/` while `DEBUG=True`. Public uploaded-image API responses are served from `/api/images/<image_id>/` and can be cached for one hour. Staff image responses use `/api/admin/images/<image_id>/` and are marked private and non-cacheable.

Keep `backend/media/` on persistent storage and include it in backups if user-uploaded images must survive restarts. The application currently uses Django's default local file storage; no object-storage provider is configured.

## Deployment notes

The included configuration is for local development. Before deploying:

1. Set a private `DJANGO_SECRET_KEY` and `DJANGO_DEBUG=False`.
2. Set `DJANGO_ALLOWED_HOSTS` to the deployment hostnames.
3. Set `DJANGO_CSRF_TRUSTED_ORIGINS` to the trusted HTTPS origins that will make browser requests.
4. Use a production WSGI server behind HTTPS; Django's `runserver` is for development.
5. Use persistent storage and backups for the database and uploaded media. SQLite is the configured default; no production database service is wired up here.
6. Run database migrations as part of release setup: `python manage.py migrate`.

The settings do not configure a production static-file pipeline, object storage, API throttling, or a separate database backend. Review and configure those deployment concerns for the target environment.
