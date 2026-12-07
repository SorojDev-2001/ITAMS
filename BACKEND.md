# BACKEND: IT Asset Maintenance and Tracking System (ITAMS)

## Tech Stack

| Item | Choice |
|---|---|
| Language / Framework | Python, Flask (REST API only, returns JSON) |
| Templates | **None.** Never use Jinja2 or `render_template` |
| ORM | Flask-SQLAlchemy (plain `db.Model`) |
| Database | PostgreSQL (local, no Supabase) |
| Driver | psycopg2-binary |
| Auth | JWT (PyJWT), passwords hashed with `werkzeug.security` |
| CORS | flask-cors |
| Scheduler | APScheduler |
| Extras | `qrcode[pil]`, `reportlab`, `smtplib` |

## Environment (.env)

```
SECRET_KEY=any-long-random-string
DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/it_asset_db
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
FRONTEND_URL=http://127.0.0.1:5500
```

## Database Design Rules

- **No enum types and no constants file.** Fixed lists (roles, conditions, priorities, statuses, asset types) are stored in **lookup tables** and linked with foreign keys.
- **Every table name starts with `itams_`** (IT Asset Maintenance and Tracking System). Set it in `__tablename__` and in every `ForeignKey("itams_users.id")`. Column names, Python class names and API URLs have **no** prefix.
- Many-to-many relationships use **junction tables**.
- IDs are auto-increment integers (not UUID).
- Tables are created by `db.create_all()` at startup.
- The database is seeded **manually** (no `seed.py`). Insert lookup rows first (see "Manual Seeding").
- API requests send IDs (e.g. `condition_id: 2`). API responses return both the id and the readable name (e.g. `condition: "good"`), because the frontend should never show raw numbers.

## Roles

| Role | Permissions |
|---|---|
| superadmin | Everything an admin can do, plus create and delete admin accounts |
| admin | Manage assets, assign work orders, assign devices to employees, set maintenance schedules, create technicians/employees, view reports |
| employee | View own devices, report issues, track requests, confirm resolution |
| technician | View assigned jobs, update status, record repair notes, parts and cost |

Account creation rules:
- Public register creates **employee** only (backend looks up the `employee` role id).
- **Admin** accounts are created by the superadmin.
- **Technician** accounts are created by admin or superadmin.
- **Superadmin** is inserted manually in the database.

## Tables Overview (12 tables)

| Type | Table |
|---|---|
| Lookup | `itams_roles`, `itams_asset_types`, `itams_asset_conditions`, `itams_priorities`, `itams_work_order_statuses` |
| Main | `itams_users`, `itams_assets`, `itams_issues`, `itams_work_orders`, `itams_maintenance_schedules`, `itams_parts` |
| Junction | `itams_work_order_parts` (work order <-> part), `itams_asset_assignments` (asset <-> user, with history) |

### Lookup tables (all have the same two columns)

| Table | Columns | Fixed values |
|---|---|---|
| `itams_roles` | id (PK), name (String(30), UNIQUE, NOT NULL) | superadmin, admin, employee, technician |
| `itams_asset_types` | id (PK), name (String(50), UNIQUE, NOT NULL) | computer, laptop, printer, router, switch, other |
| `itams_asset_conditions` | id (PK), name (String(30), UNIQUE, NOT NULL) | good, needs_repair, under_maintenance, retired |
| `itams_priorities` | id (PK), name (String(20), UNIQUE, NOT NULL) | low, medium, high, critical |
| `itams_work_order_statuses` | id (PK), name (String(30), UNIQUE, NOT NULL) | open, assigned, in_progress, resolved, closed |

### `itams_users`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK, auto-increment |
| name | String(100) | NOT NULL |
| email | String(120) | UNIQUE, NOT NULL |
| password_hash | String(255) | NOT NULL, never returned in API |
| role_id | Integer | FK -> itams_roles.id, NOT NULL |

### `itams_assets`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK, auto-increment (also used in QR code link) |
| type_id | Integer | FK -> itams_asset_types.id, NOT NULL |
| brand | String(100) | |
| serial_no | String(100) | UNIQUE, NOT NULL |
| purchase_date | Date | |
| purchase_price | Numeric(12,2) | NOT NULL, default 0 (needed for Replace-or-Repair) |
| warranty_expiry | Date | (needed for warranty alerts) |
| location | String(100) | |
| condition_id | Integer | FK -> itams_asset_conditions.id, NOT NULL (default: id of `good`) |

There is no `assigned_to` column. The current holder of a device is found in `itams_asset_assignments` (row where `returned_date` is NULL).

### `itams_issues`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| tracking_id | String(30) | UNIQUE, NOT NULL (e.g. ISS-2026-0001) |
| asset_id | Integer | FK -> itams_assets.id, ON DELETE CASCADE |
| reported_by | Integer | FK -> itams_users.id, NOT NULL |
| description | Text | NOT NULL |
| priority_id | Integer | FK -> itams_priorities.id, NOT NULL |

### `itams_work_orders`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| issue_id | Integer | FK -> itams_issues.id, ON DELETE CASCADE, UNIQUE (one work order per issue) |
| technician_id | Integer | FK -> itams_users.id, nullable until assigned |
| status_id | Integer | FK -> itams_work_order_statuses.id, NOT NULL (default: id of `open`) |
| repair_notes | Text | |
| labor_cost | Numeric(12,2) | default 0 (service/labor charge, parts cost is in the junction table) |
| created_at | DateTime (tz) | default now (needed for resolution time report) |
| resolved_at | DateTime (tz) | set when status becomes `resolved` |

Total cost of a work order = `labor_cost` + sum of (`quantity` x `unit_cost`) from `itams_work_order_parts`.

### `itams_maintenance_schedules`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| asset_id | Integer | FK -> itams_assets.id, ON DELETE CASCADE |
| task | String(200) | NOT NULL |
| interval_days | Integer | NOT NULL |
| next_due | Date | NOT NULL |

### `itams_parts`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| name | String(100) | NOT NULL |
| unit_price | Numeric(12,2) | default 0 |

### `itams_work_order_parts` (junction: work order <-> part)

| Column | Type | Notes |
|---|---|---|
| work_order_id | Integer | FK -> itams_work_orders.id, ON DELETE CASCADE, part of composite PK |
| part_id | Integer | FK -> itams_parts.id, part of composite PK |
| quantity | Integer | NOT NULL, default 1 |
| unit_cost | Numeric(12,2) | price at the time of repair (copied from the part, so old repairs keep correct cost) |

### `itams_asset_assignments` (junction: asset <-> user, keeps history)

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK (own id, because the same user can get the same asset more than once) |
| asset_id | Integer | FK -> itams_assets.id, ON DELETE CASCADE, NOT NULL |
| user_id | Integer | FK -> itams_users.id, NOT NULL |
| assigned_date | Date | NOT NULL, default today |
| returned_date | Date | NULL means the user currently holds the device |

When assigning a device to a new user, first set `returned_date = today` on the open row (if any), then insert the new row.

### Relationships

| Relationship | Type |
|---|---|
| Role -> User | one-to-many |
| AssetType / AssetCondition -> Asset | one-to-many |
| Priority -> Issue | one-to-many |
| WorkOrderStatus -> WorkOrder | one-to-many |
| User -> Issue (reported_by) | one-to-many |
| User -> WorkOrder (technician_id) | one-to-many |
| Asset -> Issue | one-to-many |
| Asset -> MaintenanceSchedule | one-to-many |
| Issue -> WorkOrder | one-to-one |
| WorkOrder <-> Part | many-to-many via `itams_work_order_parts` |
| Asset <-> User | many-to-many via `itams_asset_assignments` |

## Work Order Flow

```
open -> assigned -> in_progress -> resolved -> closed
```

Employee reports a problem, admin assigns a technician, technician repairs it, job is closed after the employee confirms.
Status names live in `itams_work_order_statuses`. Enforce transitions in the route using the status **names**:

```python
allowed = {"open": "assigned", "assigned": "in_progress",
           "in_progress": "resolved", "resolved": "closed"}
if allowed.get(wo.status.name) != new_status_name:
    return jsonify(error="Invalid status change"), 400
```

When status becomes `resolved`, set `resolved_at` to the current time.
When an issue is created, auto-create its work order with status `open`.

## Business Rule: Replace-or-Repair

For an asset, add up the total cost of all its work orders (labor cost + parts cost). If the total is greater than 60% of `itams_assets.purchase_price`, the API returns `recommend_replace = true`.

## Reports use these columns

| Report | Uses |
|---|---|
| Monthly maintenance count and cost | `itams_work_orders.created_at`, labor cost + parts cost |
| Most failure-prone devices | count of `itams_issues` per `asset_id` |
| Average resolution time | `resolved_at - created_at` |
| Warranty alerts | `itams_assets.warranty_expiry` |
| Preventive maintenance | `itams_maintenance_schedules.next_due`, `interval_days` |
| Device history (who had it) | `itams_asset_assignments` |

## Manual Seeding

**Order matters.** Insert lookup rows first, then users and assets, otherwise foreign keys will fail.

```sql
INSERT INTO itams_roles (name) VALUES ('superadmin'), ('admin'), ('employee'), ('technician');
INSERT INTO itams_asset_types (name) VALUES ('computer'), ('laptop'), ('printer'), ('router'), ('switch'), ('other');
INSERT INTO itams_asset_conditions (name) VALUES ('good'), ('needs_repair'), ('under_maintenance'), ('retired');
INSERT INTO itams_priorities (name) VALUES ('low'), ('medium'), ('high'), ('critical');
INSERT INTO itams_work_order_statuses (name) VALUES ('open'), ('assigned'), ('in_progress'), ('resolved'), ('closed');
```

Plain-text passwords will **not** work, because login checks a hash. Generate a hash:

```
python -c "from werkzeug.security import generate_password_hash as g; print(g('admin123'))"
```

Paste the output as `password_hash`:

```sql
INSERT INTO itams_users (name, email, password_hash, role_id)
VALUES ('Super Admin', 'superadmin@example.com', '<paste hash here>',
        (SELECT id FROM itams_roles WHERE name = 'superadmin'));
```

Suggested starter data: 1 superadmin, 1 admin, 2 technicians, 3 employees, 10 assets, a few parts.

## Folder Structure

```
backend/
├── app.py                  # Flask app factory, CORS, db.create_all()
├── config.py               # SECRET_KEY, DATABASE_URL
├── models.py               # all 12 SQLAlchemy models
├── requirements.txt
├── .env                    # NOT committed
├── .env.example
├── routes/
│   ├── __init__.py
│   ├── auth.py             # register (employee), login, me
│   ├── lookups.py          # GET /api/lookups (dropdown data)
│   ├── users.py            # create/list/delete users
│   ├── assets.py           # CRUD, search, filter, history, assignments, QR
│   ├── issues.py           # report issue, my requests
│   ├── work_orders.py      # assign, status update, parts used, confirm
│   ├── parts.py            # parts catalog
│   ├── maintenance.py      # preventive schedules
│   ├── reports.py          # reports + PDF export
│   └── dashboard.py        # summary cards per role
├── services/
│   ├── __init__.py
│   ├── scheduler.py        # APScheduler jobs (maintenance + warranty)
│   ├── email_service.py    # warranty alert emails
│   ├── qr_service.py       # QR code generation
│   └── pdf_service.py      # reportlab PDF reports
└── utils/
    ├── __init__.py
    └── auth.py             # JWT helpers, role_required decorator
```

## API Endpoints

| Area | Endpoint | Access |
|---|---|---|
| Health | `GET /api/health` | public |
| Lookups | `GET /api/lookups` returns JSON with keys `roles`, `asset_types`, `conditions`, `priorities`, `statuses`, each a list of `{id, name}` | any logged-in user |
| Auth | `POST /api/auth/register` (employee only) | public |
| Auth | `POST /api/auth/login` (returns token), `GET /api/auth/me` (returns id, name, email, `role` as a name string) | public / any |
| Users | `GET /api/users` (optional `?role=technician`), `POST /api/users` (body: name, email, password, role_id) | superadmin, admin (admin cannot create admin; nobody can create superadmin) |
| Users | `DELETE /api/users/<id>` | superadmin (admins), admin (others) |
| Assets | `GET /api/assets` (query: `search`, `type_id`, `condition_id`, `location`), `POST /api/assets`, `GET/PUT/DELETE /api/assets/<id>` | admin/superadmin write. Employees `GET` only devices they currently hold. Responses include `type_id`/`type`, `condition_id`/`condition` and current holder |
| Assignments | `POST /api/assets/<id>/assign` (body: `user_id`), `GET /api/assets/<id>/assignments` | admin, superadmin |
| History | `GET /api/assets/<id>/history` (work orders, costs, `recommend_replace`) | admin, superadmin, current holder |
| QR | `GET /api/assets/<id>/qr` | admin, superadmin |
| Issues | `POST /api/issues` (body: asset_id, description, priority_id), `GET /api/issues/mine` (each item includes `tracking_id`, `priority`, `status` name, `work_order_id`) | employee |
| Work Orders | `GET /api/work-orders` | by role |
| Work Orders | `PUT /api/work-orders/<id>/assign` (body: `technician_id`, sets status to `assigned`) | admin, superadmin |
| Work Orders | `PUT /api/work-orders/<id>/status` (body: `status_id`, optional `repair_notes`, `labor_cost`) | technician (own jobs only) |
| Work Orders | `POST /api/work-orders/<id>/parts` (body: `part_id`, `quantity`) | technician |
| Work Orders | `PUT /api/work-orders/<id>/confirm` (sets status to `closed`, only if `resolved` and the issue belongs to the employee) | employee |
| Parts | `GET/POST /api/parts`, `PUT/DELETE /api/parts/<id>` | admin, superadmin (GET: technician too) |
| Maintenance | `GET/POST /api/maintenance`, `PUT/DELETE /api/maintenance/<id>` | admin, superadmin |
| Reports | `GET /api/reports/summary`, `GET /api/reports/pdf` | admin, superadmin |
| Dashboard | `GET /api/dashboard` | by role |

`role_required("admin", "superadmin")` is used wherever admin access is needed. Superadmin passes every admin check. Role checks use the **role name** (`user.role.name`), loaded from `itams_roles`.

## Build Order (one prompt per step, commit after each)

1. Folder structure, requirements, config, DB connection, `/api/health`
2. `models.py` (all 12 tables) + `db.create_all()`, then seed the database manually
3. `/api/lookups`, authentication + roles + user management
4. Asset registry + asset assignments
5. Issue reporting + tracking ID + auto work order
6. Work orders (assign, status flow)
7. Parts catalog + parts used on work orders
8. Repair history + Replace-or-Repair
9. Preventive maintenance scheduler
10. QR codes + warranty alerts
11. Reports + PDF export
12. Dashboards API
13. Test full flow, README, polish

## Rules for the AI Assistant (paste at the start of every session)

- Flask REST API only. Never use Jinja2 or `render_template`.
- PostgreSQL only via Flask-SQLAlchemy plain `db.Model`. No Supabase.
- No enums and no constants file. Roles, asset types, conditions, priorities and statuses are lookup tables with foreign keys.
- All table names start with `itams_`. Column names, class names and URLs have no prefix.
- Use the exact table and column names above. IDs are integers.
- Requests use ids (`condition_id`), responses return id and name.
- Check permissions with the role name from `itams_roles`.
- Never return `password_hash` in any response.
- Enforce valid work order status transitions in the route.
- Public register creates employees only.
- Do not create a seed script. The database is seeded manually.
- Keep secrets in `.env`, never hardcode them.
