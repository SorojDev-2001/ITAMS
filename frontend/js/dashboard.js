// Dashboard loader for all 4 roles

async function initDashboard(expectedRole) {
  const user = await requireRole([expectedRole]);
  if (!user) return;
  renderNav(user);

  const container = document.getElementById("dashboardContent");
  container.innerHTML = `<p class="loading-text">Loading dashboard...</p>`;

  try {
    const data = await apiFetch("/dashboard");
    if (expectedRole === "superadmin") renderSuperadminDashboard(container, data);
    else if (expectedRole === "admin") renderAdminDashboard(container, data);
    else if (expectedRole === "employee") renderEmployeeDashboard(container, data);
    else if (expectedRole === "technician") renderTechnicianDashboard(container, data);
  } catch (err) {
    container.innerHTML = "";
    showAlert("alertBox", err.message || "Failed to load dashboard");
  }
}

function renderSuperadminDashboard(container, data) {
  const roleRows = Object.entries(data.users_by_role || {})
    .map(([role, count]) => `<tr><td>${escapeHtml(role)}</td><td>${count}</td></tr>`)
    .join("");

  container.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-label">Total Assets</div>
        <div class="stat-value">${data.total_assets ?? 0}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Open Work Orders</div>
        <div class="stat-value">${data.open_work_orders ?? 0}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Cost This Month</div>
        <div class="stat-value">${formatMoney(data.cost_this_month)}</div>
      </div>
    </div>
    <div class="card">
      <div class="card-header">
        <h2 class="card-title">Users by Role</h2>
        <a href="users.html" class="btn btn-secondary btn-sm">Manage Users</a>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Role</th><th>Count</th></tr></thead>
          <tbody>${roleRows || '<tr><td colspan="2" class="empty-text">No users found</td></tr>'}</tbody>
        </table>
      </div>
    </div>
  `;
}

function renderAdminDashboard(container, data) {
  container.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-label">Total Assets</div>
        <div class="stat-value">${data.total_assets ?? 0}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Open Work Orders</div>
        <div class="stat-value">${data.open_work_orders ?? 0}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Cost This Month</div>
        <div class="stat-value">${formatMoney(data.cost_this_month)}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">Warranty Expiring (30d)</div>
        <div class="stat-value">${data.warranty_expiring_soon ?? 0}</div>
      </div>
    </div>
    <div class="card">
      <div class="card-header">
        <h2 class="card-title">Quick Actions</h2>
      </div>
      <div class="actions-cell">
        <a href="assets.html" class="btn btn-primary btn-sm">Manage Assets</a>
        <a href="work_orders.html" class="btn btn-secondary btn-sm">Assign Work Orders</a>
        <a href="maintenance.html" class="btn btn-secondary btn-sm">Maintenance Schedules</a>
        <a href="reports.html" class="btn btn-secondary btn-sm">View Reports</a>
      </div>
    </div>
  `;
}

function renderEmployeeDashboard(container, data) {
  const devices = data.my_devices || [];
  const requests = data.my_requests || [];

  const deviceRows = devices
    .map(
      (a) => `
      <tr>
        <td>${escapeHtml(formatLabel(a.type))}</td>
        <td>${escapeHtml(a.brand || "-")}</td>
        <td>${escapeHtml(a.serial_no)}</td>
        <td>${conditionBadge(a.condition)}</td>
        <td><a href="asset_detail.html?id=${a.id}" class="btn btn-secondary btn-sm">Details</a></td>
      </tr>`
    )
    .join("");

  const requestRows = requests
    .map(
      (r) => `
      <tr>
        <td><strong>${escapeHtml(r.tracking_id)}</strong></td>
        <td>${escapeHtml(r.description)}</td>
        <td>${priorityBadge(r.priority)}</td>
        <td>${statusBadge(r.status)}</td>
      </tr>`
    )
    .join("");

  container.innerHTML = `
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-label">My Assigned Devices</div>
        <div class="stat-value">${devices.length}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">My Reported Issues</div>
        <div class="stat-value">${requests.length}</div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h2 class="card-title">My Devices</h2>
        <a href="report_issue.html" class="btn btn-primary btn-sm">Report Issue</a>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Type</th><th>Brand</th><th>Serial No</th><th>Condition</th><th>Action</th></tr></thead>
          <tbody>${deviceRows || '<tr><td colspan="5" class="empty-text">No devices currently assigned to you.</td></tr>'}</tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h2 class="card-title">My Requests</h2>
        <a href="my_requests.html" class="btn btn-secondary btn-sm">View All</a>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Tracking ID</th><th>Description</th><th>Priority</th><th>Status</th></tr></thead>
          <tbody>${requestRows || '<tr><td colspan="4" class="empty-text">No issues reported yet.</td></tr>'}</tbody>
        </table>
      </div>
    </div>
  `;
}

function renderTechnicianDashboard(container, data) {
  const byStatus = data.jobs_by_status || {};
  const jobs = data.my_jobs || [];

  const statusCards = Object.entries(byStatus)
    .map(
      ([status, count]) => `
      <div class="stat-card">
        <div class="stat-label">${escapeHtml(formatLabel(status))}</div>
        <div class="stat-value">${count}</div>
      </div>`
    )
    .join("");

  const jobRows = jobs
    .map(
      (wo) => `
      <tr>
        <td><strong>${escapeHtml(wo.tracking_id)}</strong></td>
        <td>${escapeHtml(wo.asset ? `${wo.asset.brand || ""} (${wo.asset.serial_no})` : "-")}</td>
        <td>${priorityBadge(wo.priority)}</td>
        <td>${statusBadge(wo.status)}</td>
        <td>${formatMoney(wo.total_cost)}</td>
      </tr>`
    )
    .join("");

  container.innerHTML = `
    <div class="stats-grid">
      ${statusCards || '<div class="stat-card"><div class="stat-label">Assigned Jobs</div><div class="stat-value">0</div></div>'}
    </div>
    <div class="card">
      <div class="card-header">
        <h2 class="card-title">My Assigned Work Orders</h2>
        <a href="work_orders.html" class="btn btn-primary btn-sm">Manage Jobs</a>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Tracking ID</th><th>Asset</th><th>Priority</th><th>Status</th><th>Total Cost</th></tr></thead>
          <tbody>${jobRows || '<tr><td colspan="5" class="empty-text">No work orders assigned yet.</td></tr>'}</tbody>
        </table>
      </div>
    </div>
  `;
}
