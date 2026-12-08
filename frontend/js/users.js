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
  setTableLoading(tbody, 4, "Loading users...");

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
                  ? `<button type="button" class="btn btn-danger btn-sm" onclick="handleDeleteUser(${u.id}, '${escapeHtml(u.name)}', this)">Delete</button>`
                  : `<span class="text-muted">-</span>`
              }
            </td>
          </tr>`;
      })
      .join("");
  } catch (err) {
    tbody.innerHTML = "";
    showAlert("alertBox", err.message || "Failed to load users");
  } finally {
    tbody.classList.remove("is-refreshing");
  }
}

async function handleCreateUser(e) {
  e.preventDefault();
  showAlert("alertBox", "");
  const btn = document.getElementById("createUserBtn");
  setButtonLoading(btn, true, "Creating...");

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
    setButtonLoading(btn, false);
  }
}

async function handleDeleteUser(userId, userName, btn) {
  const confirmed = await confirmAction({
    title: "Delete User",
    message: `Delete user "${userName}"?`,
    confirmText: "Delete",
  });
  if (!confirmed) return;
  showAlert("alertBox", "");
  setButtonLoading(btn, true, "Deleting...");

  try {
    await apiFetch(`/users/${userId}`, { method: "DELETE" });
    showAlert("alertBox", "User deleted.", "success");
    await loadUsers();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to delete user");
    setButtonLoading(btn, false);
  }
}

initUsersPage();
