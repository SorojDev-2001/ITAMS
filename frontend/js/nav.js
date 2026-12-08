// Role-based sidebar navigation builder

const NAV_ITEMS = {
  superadmin: [
    { label: "Dashboard", page: "superadmin_dashboard.html" },
    { label: "Users", page: "users.html" },
    { label: "Assets", page: "assets.html" },
    { label: "Work Orders", page: "work_orders.html" },
    { label: "Parts Catalog", page: "parts.html" },
    { label: "Maintenance", page: "maintenance.html" },
    { label: "Reports", page: "reports.html" },
  ],
  admin: [
    { label: "Dashboard", page: "admin_dashboard.html" },
    { label: "Users", page: "users.html" },
    { label: "Assets", page: "assets.html" },
    { label: "Work Orders", page: "work_orders.html" },
    { label: "Parts Catalog", page: "parts.html" },
    { label: "Maintenance", page: "maintenance.html" },
    { label: "Reports", page: "reports.html" },
  ],
  employee: [
    { label: "Dashboard", page: "employee_dashboard.html" },
    { label: "My Devices", page: "assets.html" },
    { label: "Report Issue", page: "report_issue.html" },
    { label: "My Requests", page: "my_requests.html" },
  ],
  technician: [
    { label: "Dashboard", page: "technician_dashboard.html" },
    { label: "My Work Orders", page: "work_orders.html" },
    { label: "Assets", page: "assets.html" },
  ],
};

/**
 * Render the sidebar navigation and wire up mobile menu toggle + logout.
 */
function renderNav(user) {
  const sidebar = document.getElementById("sidebar");
  if (!sidebar || !user) return;

  const currentFile = window.location.pathname.split("/").pop();
  const items = NAV_ITEMS[user.role] || [];

  sidebar.innerHTML = `
    <div class="sidebar-header">
      <span class="sidebar-brand">ITAMS</span>
    </div>
    <nav class="sidebar-nav">
      ${items
        .map(
          (item) => `
        <a href="${pageUrl(item.page)}" class="nav-link ${currentFile === item.page ? "active" : ""}">
          ${escapeHtml(item.label)}
        </a>`
        )
        .join("")}
    </nav>
    <div class="sidebar-footer">
      <div class="user-meta">
        <span class="user-name">${escapeHtml(user.name)}</span>
        <span class="user-role">${escapeHtml(user.role)}</span>
      </div>
      <button type="button" id="logoutBtn" class="btn btn-secondary btn-sm btn-block">Logout</button>
    </div>
  `;

  const logoutBtn = document.getElementById("logoutBtn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", logout);
  }

  const toggleBtn = document.getElementById("menuToggle");
  if (toggleBtn) {
    toggleBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
  }
}
