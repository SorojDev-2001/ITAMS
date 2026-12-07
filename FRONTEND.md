# FRONTEND: IT Asset Maintenance and Tracking System (ITAMS)

This file must match `BACKEND.md`. If the two ever disagree about an endpoint or field, `BACKEND.md` wins.

## Tech Stack

| Item | Choice |
|---|---|
| Markup / Style | Plain HTML + CSS |
| Scripting | Vanilla JavaScript (ES6+), `fetch()` for API calls |
| Frameworks | **None.** No React, no Vue, no build tools |
| Templates | **None.** No Jinja2, no server-side rendering |
| Auth storage | JWT in `localStorage`, sent as `Authorization: Bearer <token>` |
| Optional | Chart.js (CDN) for report charts |
| Dev server | VS Code Live Server (or `python -m http.server`) |

The frontend only talks to the Flask backend through the JSON API. Set the base URL once in `js/api.js`:

```js
const API_BASE = "http://127.0.0.1:5000/api";
```

## Roles and Landing Pages

Role names come from the backend (`GET /api/auth/me` returns `role` as a name string such as `"admin"`).

| Role | Redirect after login |
|---|---|
| superadmin | `superadmin_dashboard.html` |
| admin | `admin_dashboard.html` |
| employee | `employee_dashboard.html` |
| technician | `technician_dashboard.html` |

Role guard: every page calls `requireRole([...])` from `auth.js` on load. If there is no token or the role does not match, redirect to `login.html`. Superadmin passes every admin-page guard.

## Lookup Data (dropdowns)

Roles, asset types, conditions, priorities and work order statuses live in database lookup tables. **Never hardcode these lists in the frontend.**

Call `GET /api/lookups` once after login and keep the result in `sessionStorage`. Expected shape:

```json
{
  "roles":       [{"id": 1, "name": "superadmin"}, ...],
  "asset_types": [{"id": 1, "name": "computer"}, ...],
  "conditions":  [{"id": 1, "name": "good"}, ...],
  "priorities":  [{"id": 1, "name": "low"}, ...],
  "statuses":    [{"id": 1, "name": "open"}, ...]
}
```

Rules:
- Forms **send ids** (`type_id`, `condition_id`, `priority_id`, `role_id`, `status_id`).
- API responses contain both id and name (e.g. `condition_id: 1`, `condition: "good"`). **Always display the name**, never the raw id.
- Helper in `api.js`: `getLookups()` (loads once, caches) and `fillSelect(selectEl, list, selectedId)`.

## Folder Structure

```
frontend/
├── index.html                  # redirects to login or dashboard
├── css/
│   └── style.css               # shared styles, badges, cards, tables, modal
├── js/
│   ├── api.js                  # API_BASE, apiFetch, getLookups, fillSelect, downloadFile
│   ├── auth.js                 # login, register, logout, requireRole, role redirect
│   ├── nav.js                  # builds sidebar/navbar by role
│   ├── users.js                # user management (superadmin/admin)
│   ├── assets.js               # list, search, filter, add/edit, assign, detail, QR
│   ├── issues.js               # report issue, my requests, confirm
│   ├── work_orders.js          # assign technician, status update, parts used
│   ├── parts.js                # parts catalog
│   ├── maintenance.js          # schedules
│   ├── reports.js              # reports, PDF download
│   └── dashboard.js            # summary cards per role
└── pages/
    ├── login.html
    ├── register.html           # employee self-registration
    ├── superadmin_dashboard.html
    ├── admin_dashboard.html
    ├── employee_dashboard.html
    ├── technician_dashboard.html
    ├── users.html
    ├── assets.html
    ├── asset_detail.html       # QR scan opens this page (?id=<asset id>)
    ├── report_issue.html
    ├── my_requests.html
    ├── work_orders.html
    ├── parts.html
    ├── maintenance.html
    └── reports.html
```

## Pages, Fields and API Calls

### Public

| Page | Fields | API |
|---|---|---|
| `login.html` | email, password | `POST /api/auth/login` (returns token, store in `localStorage`), then `GET /api/auth/me` to get the role and redirect |
| `register.html` | name, email, password (no role selector, backend makes it `employee`) | `POST /api/auth/register` |

### Dashboards (`GET /api/dashboard`, response depends on role)

| Page | Cards |
|---|---|
| `superadmin_dashboard.html` | Users by role, total assets, open work orders, cost this month |
| `admin_dashboard.html` | Total assets, open work orders, cost this month, warranty expiring soon |
| `employee_dashboard.html` | My devices (devices I currently hold), my requests with status |
| `technician_dashboard.html` | My jobs grouped by status |

### `users.html` (superadmin, admin)

- List: `GET /api/users` (name, email, role name), delete button: `DELETE /api/users/<id>`.
- Create form: name, email, password, role dropdown (`role_id`) from lookups: `POST /api/users`.
- Role dropdown rules: **superadmin** sees admin, technician, employee. **admin** sees technician and employee only. Nobody can create a `superadmin` from the UI.
- Admin must not see a delete button on admin or superadmin rows.

### `assets.html` (all roles, API filters by role)

- List: `GET /api/assets` with query params `search`, `type_id`, `condition_id`, `location`. Admin/superadmin see all assets. Employees see only devices they currently hold.
- Columns: type, brand, serial no, location, condition badge, current holder, actions.
- Admin/superadmin extras:
  - Add/edit form fields: `type_id` (dropdown), `brand`, `serial_no`, `purchase_date`, `purchase_price`, `warranty_expiry`, `location`, `condition_id` (dropdown). Calls `POST /api/assets` or `PUT /api/assets/<id>`.
  - There is **no `assigned_to` field** in the asset form.
  - "Assign to user" button opens a modal with a user dropdown: `POST /api/assets/<id>/assign` with `{ "user_id": ... }`.
  - Delete: `DELETE /api/assets/<id>`.

### `asset_detail.html` (`?id=<asset id>`)

- Reads `id` from the URL query string.
- Asset info: `GET /api/assets/<id>`.
- Current holder and assignment history table (assigned date, returned date, user): `GET /api/assets/<id>/assignments` (admin/superadmin only; employees see just their own info).
- Repair history table (issue tracking ID, status, technician, parts, labor cost, total cost) and `recommend_replace`: `GET /api/assets/<id>/history`.
- **Replace warning banner** (yellow/red) when `recommend_replace` is true: "Total repair cost is above 60% of the purchase price. Consider replacing this device."
- QR code image: `GET /api/assets/<id>/qr` (admin/superadmin). The QR links to `asset_detail.html?id=<id>`.
- If a user scans the QR while logged out, save the current URL in `sessionStorage` as `returnUrl`, send them to login, and redirect back after login.

### `report_issue.html` (employee)

- Fields: asset dropdown (from `GET /api/assets`, which returns the employee's own devices), description, priority dropdown (`priority_id`).
- `POST /api/issues`. Show the returned **tracking ID** (e.g. ISS-2026-0001) after submit.

### `my_requests.html` (employee)

- List: `GET /api/issues/mine` (tracking ID, device, description, priority badge, status badge, `work_order_id`).
- When the status is `resolved`, show a "Confirm resolved" button: `PUT /api/work-orders/<work_order_id>/confirm`.

### `work_orders.html` (admin, superadmin, technician)

- List: `GET /api/work-orders` (admin sees all, technician sees only own jobs).
- **Admin/superadmin:** for status `open`, show a technician dropdown (users with role technician, from `GET /api/users`) and an Assign button: `PUT /api/work-orders/<id>/assign` with `{ "technician_id": ... }`.
- **Technician:**
  - Status buttons follow the flow only: `assigned` -> "Start work" (`in_progress`), `in_progress` -> "Mark resolved" (`resolved`). Find the status id from the lookups by name, then `PUT /api/work-orders/<id>/status` with `{ "status_id": ..., "repair_notes": "...", "labor_cost": ... }`.
  - "Add part used": part dropdown (from `GET /api/parts`), quantity: `POST /api/work-orders/<id>/parts` with `{ "part_id": ..., "quantity": ... }`. Show the list of parts added with quantity and unit cost.
  - Show running total = labor cost + parts cost.
- Never show buttons for transitions that are not allowed. The backend rejects them anyway (`400`), so show the error message if it happens.

### `parts.html` (admin, superadmin)

- List: `GET /api/parts` (name, unit price).
- Add/edit/delete: `POST /api/parts`, `PUT /api/parts/<id>`, `DELETE /api/parts/<id>`.

### `maintenance.html` (admin, superadmin)

- List: `GET /api/maintenance` (asset, task, interval days, next due).
- Add/edit: asset dropdown, task, `interval_days`, `next_due`: `POST /api/maintenance`, `PUT /api/maintenance/<id>`. Delete: `DELETE /api/maintenance/<id>`.
- Highlight rows where `next_due` is today or overdue.

### `reports.html` (admin, superadmin)

- `GET /api/reports/summary`: monthly maintenance count, cost per month, top failure-prone devices, average resolution time. Show as tables (optional Chart.js).
- PDF download button: `GET /api/reports/pdf`. Because the API needs the Bearer token, **do not use a plain link**. Use `downloadFile()` in `api.js`: fetch with the token, turn the response into a blob, create an object URL and click a temporary `<a download>`.

## UI Rules

- Condition badges: `good` green, `needs_repair` orange, `under_maintenance` blue, `retired` grey.
- Priority badges: `low` grey, `medium` blue, `high` orange, `critical` red.
- Work order status badges follow the flow: open, assigned, in_progress, resolved, closed.
- Badge colors are chosen by the **name** string returned by the API, not by id.
- Show buttons only for actions the current role is allowed to do. The backend still enforces permissions.
- Responsive layout (works on phone, since the QR scan opens `asset_detail.html` on mobile).
- Show loading and error messages for every API call.
- Confirm before delete actions using a custom modal or `confirm()`.
- Show money with 2 decimals.

## Shared JavaScript Helpers

`api.js`
```js
const API_BASE = "http://127.0.0.1:5000/api";

async function apiFetch(path, options = {}) {
  const token = localStorage.getItem("token");
  const res = await fetch(API_BASE + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(options.headers || {}),
    },
  });
  if (res.status === 401) { logout(); return; }
  return res.json();
}

let _lookups = null;
async function getLookups() {
  if (_lookups) return _lookups;
  const saved = sessionStorage.getItem("lookups");
  _lookups = saved ? JSON.parse(saved) : await apiFetch("/lookups");
  sessionStorage.setItem("lookups", JSON.stringify(_lookups));
  return _lookups;
}

function fillSelect(selectEl, list, selectedId) {
  selectEl.innerHTML = list
    .map(i => `<option value="${i.id}" ${i.id === selectedId ? "selected" : ""}>${i.name}</option>`)
    .join("");
}
```

`auth.js` must provide: `login()`, `register()`, `logout()` (clears token and lookups), `getCurrentUser()`, `requireRole(roles)`, `redirectByRole(roleName)`.

`api.js` must also provide `downloadFile(path, filename)` for authenticated downloads (PDF).

## Build Order (one prompt per step, commit after each)

1. `api.js` (apiFetch, getLookups, fillSelect), `auth.js`, `style.css`, `login.html`, `register.html`, role redirect
2. `nav.js` + role-based dashboards (empty cards first)
3. `users.html` (superadmin/admin user management)
4. `assets.html` (list, filters, add/edit, assign to user) + `asset_detail.html` (info, holder, assignment history)
5. `report_issue.html` + `my_requests.html`
6. `work_orders.html` (admin assign, technician status flow, employee confirm)
7. `parts.html` + parts used on `work_orders.html`
8. Repair history table + replace-or-repair banner on `asset_detail.html`
9. `maintenance.html`
10. QR display on asset detail + login return URL
11. `reports.html` + authenticated PDF download (optional Chart.js)
12. Connect dashboard cards to real data
13. Responsive polish, error handling, test every role

## Rules for the AI Assistant (paste at the start of every session)

- Plain HTML, CSS and vanilla JavaScript only. No frameworks, no build tools.
- Never use Jinja2 or any server-side templating.
- All data comes from the Flask JSON API using `fetch()` via `apiFetch()` in `api.js`.
- Follow `BACKEND.md` for endpoint names, request fields and response fields.
- Roles are: superadmin, admin, employee, technician. Guard every page with `requireRole()`.
- Fill all dropdowns from `GET /api/lookups`. Never hardcode roles, asset types, conditions, priorities or statuses.
- Send ids in requests (`condition_id`, ...) and display names from responses.
- Assets have no `assigned_to` field. Devices are assigned through the assign endpoint.
- Use authenticated fetch (blob download) for PDF and QR images, never plain links.
- Never put secrets or database credentials in frontend code.
- Keep the code simple, commented, and split by feature file.
