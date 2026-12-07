# ITAMS: IT Asset Maintenance and Tracking System

**Project name:** ITAMS (IT Asset Maintenance and Tracking System)
**Root folder:** `itams/`
**Table prefix:** `itams_`

A web-based system that keeps records of all IT equipment (computers, printers, routers) in one place. Employees report problems, technicians carry out repairs, and administrators monitor the overall status. It replaces paper registers and scattered spreadsheets with a clear digital process.

## Documents in this project

| File | Purpose |
|---|---|
| `README.md` | This file: project name, overall structure, working rules |
| `BACKEND.md` | Backend rules, database tables, API endpoints (**the API contract**) |
| `FRONTEND.md` | Frontend pages, fields and API calls |

If `FRONTEND.md` and `BACKEND.md` disagree about an endpoint or field, **`BACKEND.md` wins.**

## Tech Stack (summary)

| Part | Technology |
|---|---|
| Backend | Python Flask, REST API only (JSON), no Jinja2 |
| ORM | Flask-SQLAlchemy |
| Database | PostgreSQL (database name: `it_asset_db`) |
| Auth | JWT (PyJWT), role-based: superadmin, admin, employee, technician |
| Frontend | Plain HTML, CSS and vanilla JavaScript (`fetch()`), no frameworks |
| Extras | APScheduler, `qrcode`, `reportlab`, `smtplib` |

## Overall Structure

```
itams/
├── README.md
├── BACKEND.md
├── FRONTEND.md
├── .gitignore
│
├── backend/                        # built first
│   ├── app.py                      # Flask app factory, CORS, db.create_all()
│   ├── config.py                   # SECRET_KEY, DATABASE_URL
│   ├── models.py                   # all 12 itams_ tables
│   ├── requirements.txt
│   ├── .env                        # NOT committed
│   ├── .env.example
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── lookups.py
│   │   ├── users.py
│   │   ├── assets.py
│   │   ├── issues.py
│   │   ├── work_orders.py
│   │   ├── parts.py
│   │   ├── maintenance.py
│   │   ├── reports.py
│   │   └── dashboard.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── scheduler.py
│   │   ├── email_service.py
│   │   ├── qr_service.py
│   │   └── pdf_service.py
│   └── utils/
│       ├── __init__.py
│       └── auth.py
│
└── frontend/                       # code is added later
    ├── index.html
    ├── css/
    │   └── style.css
    ├── js/
    │   ├── api.js
    │   ├── auth.js
    │   ├── nav.js
    │   ├── users.js
    │   ├── assets.js
    │   ├── issues.js
    │   ├── work_orders.js
    │   ├── parts.js
    │   ├── maintenance.js
    │   ├── reports.js
    │   └── dashboard.js
    └── pages/
        ├── login.html
        ├── register.html
        ├── superadmin_dashboard.html
        ├── admin_dashboard.html
        ├── employee_dashboard.html
        ├── technician_dashboard.html
        ├── users.html
        ├── assets.html
        ├── asset_detail.html
        ├── report_issue.html
        ├── my_requests.html
        ├── work_orders.html
        ├── parts.html
        ├── maintenance.html
        └── reports.html
```

Details of each part are in `BACKEND.md` (tables, endpoints) and `FRONTEND.md` (pages, fields).

## Frontend and Backend on the Same Machine

Both parts run on the same machine. The **backend is built first** with Antigravity. The **frontend code is added later** (pasted into the `frontend/` folder).

### Instructions for the AI assistant (Antigravity)

- Build **only the `backend/` folder** now.
- Create `frontend/` as an **empty folder** (put a `.gitkeep` file inside). Do **not** generate any HTML, CSS or JavaScript in it, because the frontend code will be added later and must not be overwritten.
- Do not add any server-side HTML rendering to the backend to fill the gap (no Jinja2, no `render_template`, no static page serving).
- Treat the API in `BACKEND.md` as a fixed contract. If an endpoint, field or response shape must change, update `BACKEND.md` and tell me.

### Running locally

- Backend: `cd backend`, then `flask run` (runs at `http://127.0.0.1:5000`).
- Frontend: open `frontend/` with VS Code Live Server (usually `http://127.0.0.1:5500`) or run `python -m http.server 5500` inside `frontend/`.
- In `frontend/js/api.js`: `const API_BASE = "http://127.0.0.1:5000/api";`
- The backend uses `CORS(app)` so the frontend origin is allowed during development.
- `.env` is never committed. Only `.env.example` is.

## Roles

| Role | Summary |
|---|---|
| superadmin | Everything an admin can do, plus create and delete admin accounts. Inserted manually in the DB |
| admin | Manage assets, assign devices and work orders, set schedules, create technicians/employees, view reports |
| employee | View own devices, report issues, track requests, confirm resolution |
| technician | View assigned jobs, update status, record repair notes, parts and cost |

## Work Order Flow

```
open -> assigned -> in_progress -> resolved -> closed
```

## Build Order

Backend and frontend follow the same feature steps. Each backend step should be finished and tested before the matching frontend step starts.

| Step | Backend (`BACKEND.md`) | Frontend (`FRONTEND.md`) |
|---|---|---|
| 1 | Structure, config, DB connection, `/api/health` | `api.js`, `auth.js`, styles, login/register |
| 2 | Models, `db.create_all()`, manual seed | Navigation + empty dashboards |
| 3 | Lookups, auth, user management | `users.html` |
| 4 | Assets + assignments | `assets.html`, `asset_detail.html` |
| 5 | Issues + tracking ID | `report_issue.html`, `my_requests.html` |
| 6 | Work orders | `work_orders.html` |
| 7 | Parts + parts used | `parts.html` |
| 8 | Repair history, Replace-or-Repair | History table + warning banner |
| 9 | Preventive maintenance scheduler | `maintenance.html` |
| 10 | QR codes + warranty alerts | QR display + login return URL |
| 11 | Reports + PDF | `reports.html` |
| 12 | Dashboards API | Real dashboard data |
| 13 | Test, README, polish | Responsive polish, test every role |

## Rules for Both Sides

- No Jinja2 and no server-side rendering anywhere.
- No Supabase. PostgreSQL only.
- No enums and no constants file. Fixed lists are lookup tables.
- All table names start with `itams_`.
- Passwords are never returned by the API and never stored in plain text.
- Secrets live in `.env` (backend only), never in frontend code.
