// User management (superadmin / admin)

let currentUser = null;

async function initUsersPage() {
  currentUser = await requireRole(["admin", "superadmin"]);
  if (!currentUser) return;
  renderNav(currentUser);

  try {
    const lookups = await getLookups();
    const allowedRoles = (lookups.roles || []).filter((r) => {
      if (r.name === "superadmin") return false;
      if (currentUser.role === "admin" && r.name === "admin") return false;
      return true;
    });
    fillSelect(document.getElementById("userRole"), allowedRoles);
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to load roles");
  }

  document.getElementById("createUserForm").addEventListener("submit", handleCreateUser);
  await loadUsers();
}

async function loadUsers() {
  const tbody = document.getElementById("usersTableBody");
  tbody.innerHTML = '<tr><td colspan="4" class="loading-text">Loading users...</td></tr>';

  try {
    const users = await apiFetch("/users");
    if (!users.length) {
      tbody.innerHTML = '<tr><td colspan="4" class="empty-text">No users found.</td></tr>';
      return;
    }

    tbody.innerHTML = users
      .map((u) => {
        const canDelete =
          u.id !== currentUser.id &&
          u.role !== "superadmin" &&
          !(currentUser.role === "admin" && u.role === "admin");

        return `
          <tr>
            <td>${escapeHtml(u.name)}</td>
            <td>${escapeHtml(u.email)}</td>
            <td><span class="badge badge-blue">${escapeHtml(u.role)}</span></td>
            <td class="actions-cell">
              ${
                canDelete
                  ? `<button type="button" class="btn btn-danger btn-sm" onclick="handleDeleteUser(${u.id}, '${escapeHtml(u.name)}')">Delete</button>`
                  : `<span class="text-muted">-</span>`
              }
            </td>
          </tr>`;
      })
      .join("");
  } catch (err) {
    tbody.innerHTML = "";
    showAlert("alertBox", err.message || "Failed to load users");
  }
}

async function handleCreateUser(e) {
  e.preventDefault();
  showAlert("alertBox", "");
  const btn = document.getElementById("createUserBtn");
  btn.disabled = true;

  try {
    await apiFetch("/users", {
      method: "POST",
      body: JSON.stringify({
        name: document.getElementById("userName").value.trim(),
        email: document.getElementById("userEmail").value.trim(),
        password: document.getElementById("userPassword").value,
        role_id: Number(document.getElementById("userRole").value),
      }),
    });
    e.target.reset();
    showAlert("alertBox", "User created successfully.", "success");
    await loadUsers();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to create user");
  } finally {
    btn.disabled = false;
  }
}

async function handleDeleteUser(userId, userName) {
  if (!confirm(`Delete user "${userName}"?`)) return;
  showAlert("alertBox", "");

  try {
    await apiFetch(`/users/${userId}`, { method: "DELETE" });
    showAlert("alertBox", "User deleted.", "success");
    await loadUsers();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to delete user");
  }
}

initUsersPage();
