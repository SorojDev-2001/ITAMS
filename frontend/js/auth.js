// Authentication, role guards, and role-based redirects

const ROLE_DASHBOARDS = {
  superadmin: "superadmin_dashboard.html",
  admin: "admin_dashboard.html",
  employee: "employee_dashboard.html",
  technician: "technician_dashboard.html",
};

/**
 * Redirect user to their role-specific dashboard (or saved returnUrl).
 */
function redirectByRole(roleName) {
  const returnUrl = sessionStorage.getItem("returnUrl");
  if (returnUrl) {
    sessionStorage.removeItem("returnUrl");
    window.location.href = returnUrl;
    return;
  }
  const target = ROLE_DASHBOARDS[roleName] || "login.html";
  window.location.href = pageUrl(target);
}

/**
 * Log in with email and password, store JWT, fetch profile, and redirect.
 */
async function login(email, password) {
  const data = await apiFetch("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  localStorage.setItem("token", data.token);
  const user = await apiFetch("/auth/me");
  localStorage.setItem("user", JSON.stringify(user));
  await getLookups();
  redirectByRole(user.role);
}

/**
 * Self-register as an employee.
 */
async function register(name, email, password) {
  return apiFetch("/auth/register", {
    method: "POST",
    body: JSON.stringify({ name, email, password }),
  });
}

/**
 * Clear stored credentials and lookups, then redirect to login.
 */
function logout() {
  localStorage.removeItem("token");
  localStorage.removeItem("user");
  sessionStorage.removeItem("lookups");
  window.location.href = pageUrl("login.html");
}

/**
 * Return the currently logged-in user from /api/auth/me (or null if unauthenticated).
 */
async function getCurrentUser() {
  const token = localStorage.getItem("token");
  if (!token) return null;
  try {
    const user = await apiFetch("/auth/me");
    localStorage.setItem("user", JSON.stringify(user));
    return user;
  } catch {
    return null;
  }
}

/**
 * Guard a page by allowed role names.
 * Superadmin automatically passes every admin-page guard.
 */
async function requireRole(allowedRoles = []) {
  const token = localStorage.getItem("token");
  if (!token) {
    if (window.location.pathname.includes("asset_detail.html")) {
      sessionStorage.setItem("returnUrl", window.location.href);
    }
    window.location.href = pageUrl("login.html");
    return null;
  }

  let user = null;
  const cached = localStorage.getItem("user");
  if (cached) {
    try {
      user = JSON.parse(cached);
    } catch {
      user = null;
    }
  }
  if (!user) {
    user = await getCurrentUser();
  }
  if (!user) {
    if (window.location.pathname.includes("asset_detail.html")) {
      sessionStorage.setItem("returnUrl", window.location.href);
    }
    window.location.href = pageUrl("login.html");
    return null;
  }

  if (allowedRoles.length > 0) {
    const isSuperadminOnAdminPage =
      user.role === "superadmin" && allowedRoles.includes("admin");
    if (!allowedRoles.includes(user.role) && !isSuperadminOnAdminPage) {
      redirectByRole(user.role);
      return null;
    }
  }

  return user;
}
