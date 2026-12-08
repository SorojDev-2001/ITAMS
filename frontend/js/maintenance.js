// Preventive maintenance schedules (admin, superadmin)

let schedulesList = [];

async function initMaintenancePage() {
  const user = await requireRole(["admin", "superadmin"]);
  if (!user) return;
  renderNav(user);

  try {
    const assets = await apiFetch("/assets");
    const select = document.getElementById("maintAsset");
    select.innerHTML = assets
      .map(
        (a) =>
          `<option value="${a.id}">${escapeHtml(formatLabel(a.type))} - ${escapeHtml(a.brand || "")} (${escapeHtml(a.serial_no)})</option>`
      )
      .join("");
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to load assets");
  }

  document.getElementById("maintForm").addEventListener("submit", handleSaveSchedule);
  document.getElementById("cancelMaintBtn").addEventListener("click", resetMaintForm);

  await loadSchedules();
}

async function loadSchedules() {
  const tbody = document.getElementById("maintTableBody");
  setTableLoading(tbody, 5, "Loading schedules...");

  try {
    schedulesList = await apiFetch("/maintenance");
    if (!schedulesList.length) {
      tbody.innerHTML = '<tr><td colspan="5" class="empty-text">No maintenance schedules configured.</td></tr>';
      return;
    }

    const todayStr = new Date().toISOString().slice(0, 10);

    tbody.innerHTML = schedulesList
      .map((s) => {
        let rowClass = "";
        let dueBadge = "";
        if (s.next_due && s.next_due < todayStr) {
          rowClass = "row-overdue";
          dueBadge = ' <span class="badge badge-red">Overdue</span>';
        } else if (s.next_due === todayStr) {
          rowClass = "row-due-today";
          dueBadge = ' <span class="badge badge-orange">Due Today</span>';
        }

        const assetLabel = s.asset
          ? `${formatLabel(s.asset.type)} ${s.asset.brand || ""} (${s.asset.serial_no})`
          : `#${s.asset_id}`;

        return `
          <tr class="${rowClass}">
            <td>${escapeHtml(assetLabel)}</td>
            <td>${escapeHtml(s.task)}</td>
            <td>${s.interval_days} days</td>
            <td>${escapeHtml(s.next_due)}${dueBadge}</td>
            <td class="actions-cell">
              <button type="button" class="btn btn-success btn-sm" onclick="completeSchedule(${s.id}, this)">Complete</button>
              <button type="button" class="btn btn-secondary btn-sm" onclick="editSchedule(${s.id})">Edit</button>
              <button type="button" class="btn btn-danger btn-sm" onclick="deleteSchedule(${s.id}, this)">Delete</button>
            </td>
          </tr>`;
      })
      .join("");
  } catch (err) {
    tbody.innerHTML = "";
    showAlert("alertBox", err.message || "Failed to load schedules");
  } finally {
    tbody.classList.remove("is-refreshing");
  }
}

function editSchedule(id) {
  const s = schedulesList.find((item) => item.id === id);
  if (!s) return;
  document.getElementById("maintId").value = s.id;
  document.getElementById("maintAsset").value = s.asset_id;
  document.getElementById("maintTask").value = s.task;
  document.getElementById("maintInterval").value = s.interval_days;
  document.getElementById("maintNextDue").value = s.next_due;
  document.getElementById("maintFormTitle").textContent = "Edit Schedule";
  document.getElementById("cancelMaintBtn").classList.remove("hidden");
}

function resetMaintForm() {
  document.getElementById("maintForm").reset();
  document.getElementById("maintId").value = "";
  document.getElementById("maintFormTitle").textContent = "Add Maintenance Schedule";
  document.getElementById("cancelMaintBtn").classList.add("hidden");
}

async function handleSaveSchedule(e) {
  e.preventDefault();
  showAlert("alertBox", "");
  const btn = e.target.querySelector('button[type="submit"]');
  const id = document.getElementById("maintId").value;
  const payload = {
    asset_id: Number(document.getElementById("maintAsset").value),
    task: document.getElementById("maintTask").value.trim(),
    interval_days: Number(document.getElementById("maintInterval").value),
    next_due: document.getElementById("maintNextDue").value,
  };

  setButtonLoading(btn, true, id ? "Updating..." : "Saving...");
  try {
    if (id) {
      await apiFetch(`/maintenance/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      showAlert("alertBox", "Schedule updated.", "success");
    } else {
      await apiFetch("/maintenance", { method: "POST", body: JSON.stringify(payload) });
      showAlert("alertBox", "Schedule created.", "success");
    }
    resetMaintForm();
    await loadSchedules();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to save schedule");
  } finally {
    setButtonLoading(btn, false);
  }
}

async function completeSchedule(id, btn) {
  showAlert("alertBox", "");
  setButtonLoading(btn, true, "Completing...");
  try {
    await apiFetch(`/maintenance/${id}/complete`, { method: "POST" });
    showAlert("alertBox", "Maintenance marked completed; next due date updated.", "success");
    await loadSchedules();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to complete schedule");
    setButtonLoading(btn, false);
  }
}

async function deleteSchedule(id, btn) {
  const confirmed = await confirmAction({
    title: "Delete Schedule",
    message: "Delete this maintenance schedule?",
    confirmText: "Delete",
  });
  if (!confirmed) return;
  showAlert("alertBox", "");
  setButtonLoading(btn, true, "Deleting...");
  try {
    await apiFetch(`/maintenance/${id}`, { method: "DELETE" });
    showAlert("alertBox", "Schedule deleted.", "success");
    await loadSchedules();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to delete schedule");
    setButtonLoading(btn, false);
  }
}

initMaintenancePage();
