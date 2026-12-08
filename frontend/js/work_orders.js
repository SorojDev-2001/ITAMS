// Work orders management (admin, superadmin, technician)

let woUser = null;
let woLookups = null;
let woTechnicians = [];
let woParts = [];
let woList = [];

async function initWorkOrdersPage() {
  woUser = await requireRole(["superadmin", "admin", "technician"]);
  if (!woUser) return;
  renderNav(woUser);

  try {
    woLookups = await getLookups();
    if (woUser.role === "admin" || woUser.role === "superadmin") {
      woTechnicians = await apiFetch("/users?role=technician");
    }
    if (woUser.role === "technician") {
      woParts = await apiFetch("/parts");
      const partSelect = document.getElementById("partSelect");
      partSelect.innerHTML = woParts
        .map((p) => `<option value="${p.id}">${escapeHtml(p.name)} (${formatMoney(p.unit_price)})</option>`)
        .join("");
    }
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to initialize work orders");
  }

  document.getElementById("resolveForm").addEventListener("submit", handleResolveSubmit);
  document.getElementById("addPartForm").addEventListener("submit", handleAddPartSubmit);

  await loadWorkOrders();
}

function getStatusIdByName(name) {
  const found = (woLookups?.statuses || []).find((s) => s.name === name);
  return found ? found.id : null;
}

async function loadWorkOrders() {
  const tbody = document.getElementById("workOrdersBody");
  setTableLoading(tbody, 8, "Loading work orders...");

  try {
    woList = await apiFetch("/work-orders");
    if (!woList.length) {
      tbody.innerHTML = '<tr><td colspan="8" class="empty-text">No work orders found.</td></tr>';
      return;
    }

    const isAdmin = woUser.role === "admin" || woUser.role === "superadmin";
    const isTech = woUser.role === "technician";

    tbody.innerHTML = woList
      .map((wo) => {
        const assetLabel = wo.asset
          ? `${formatLabel(wo.asset.type)} ${wo.asset.brand || ""} (${wo.asset.serial_no})`
          : "-";
        const partsSummary = (wo.parts || [])
          .map((p) => `${p.part_name} x${p.quantity} (${formatMoney(p.unit_cost)})`)
          .join("<br>");

        let actionsHtml = "";

        if (isAdmin && wo.status === "open") {
          const opts = woTechnicians
            .map((t) => `<option value="${t.id}">${escapeHtml(t.name)}</option>`)
            .join("");
          actionsHtml = `
            <div class="actions-cell">
              <select id="techSelect-${wo.id}" style="width:auto;min-width:130px;">${opts}</select>
              <button type="button" class="btn btn-primary btn-sm" onclick="assignTechnician(${wo.id}, this)">Assign</button>
            </div>`;
        } else if (isTech) {
          const btns = [];
          if (wo.status === "assigned") {
            btns.push(
              `<button type="button" class="btn btn-primary btn-sm" onclick="startWork(${wo.id}, this)">Start Work</button>`
            );
          }
          if (wo.status === "in_progress") {
            btns.push(
              `<button type="button" class="btn btn-success btn-sm" onclick="openResolveModal(${wo.id})">Mark Resolved</button>`
            );
          }
          if (wo.status === "assigned" || wo.status === "in_progress") {
            btns.push(
              `<button type="button" class="btn btn-secondary btn-sm" onclick="openPartModal(${wo.id}, '${escapeHtml(wo.tracking_id)}')">+ Part</button>`
            );
          }
          actionsHtml = `<div class="actions-cell">${btns.join("") || "-"}</div>`;
        } else {
          actionsHtml = "-";
        }

        return `
          <tr>
            <td><strong>${escapeHtml(wo.tracking_id)}</strong></td>
            <td>${escapeHtml(assetLabel)}</td>
            <td>${escapeHtml(wo.description || "-")}</td>
            <td>${priorityBadge(wo.priority)}</td>
            <td>${statusBadge(wo.status)}</td>
            <td>${escapeHtml(wo.technician_name || "Unassigned")}</td>
            <td>
              <div>Labor: ${formatMoney(wo.labor_cost)}</div>
              <div>Parts: ${formatMoney(wo.parts_cost)}</div>
              <div><strong>Total: ${formatMoney(wo.total_cost)}</strong></div>
              ${partsSummary ? `<div style="font-size:0.78rem;color:var(--text-muted);margin-top:4px;">${partsSummary}</div>` : ""}
            </td>
            <td>${actionsHtml}</td>
          </tr>`;
      })
      .join("");
  } catch (err) {
    tbody.innerHTML = "";
    showAlert("alertBox", err.message || "Failed to load work orders");
  } finally {
    tbody.classList.remove("is-refreshing");
  }
}

async function assignTechnician(woId, btn) {
  showAlert("alertBox", "");
  const select = document.getElementById(`techSelect-${woId}`);
  const technicianId = Number(select?.value);
  if (!technicianId) {
    showAlert("alertBox", "Please select a technician.");
    return;
  }

  setButtonLoading(btn, true, "Assigning...");
  try {
    await apiFetch(`/work-orders/${woId}/assign`, {
      method: "PUT",
      body: JSON.stringify({ technician_id: technicianId }),
    });
    showAlert("alertBox", "Technician assigned.", "success");
    await loadWorkOrders();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to assign technician");
    setButtonLoading(btn, false);
  }
}

async function startWork(woId, btn) {
  showAlert("alertBox", "");
  const statusId = getStatusIdByName("in_progress");
  if (!statusId) {
    showAlert("alertBox", "Status 'in_progress' not found in lookups.");
    return;
  }
  setButtonLoading(btn, true, "Starting...");
  try {
    await apiFetch(`/work-orders/${woId}/status`, {
      method: "PUT",
      body: JSON.stringify({ status_id: statusId }),
    });
    showAlert("alertBox", "Work started.", "success");
    await loadWorkOrders();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to update status");
    setButtonLoading(btn, false);
  }
}

function openResolveModal(woId) {
  const wo = woList.find((w) => w.id === woId);
  document.getElementById("resolveWoId").value = woId;
  document.getElementById("repairNotes").value = wo?.repair_notes || "";
  document.getElementById("laborCost").value = wo?.labor_cost ?? 0;
  document.getElementById("resolveModal").classList.add("open");
}

function closeResolveModal() {
  document.getElementById("resolveModal").classList.remove("open");
}

async function handleResolveSubmit(e) {
  e.preventDefault();
  showAlert("alertBox", "");
  const woId = document.getElementById("resolveWoId").value;
  const statusId = getStatusIdByName("resolved");
  if (!statusId) {
    showAlert("alertBox", "Status 'resolved' not found in lookups.");
    return;
  }

  const btn = e.target.querySelector('button[type="submit"]');
  setButtonLoading(btn, true, "Saving...");
  try {
    await apiFetch(`/work-orders/${woId}/status`, {
      method: "PUT",
      body: JSON.stringify({
        status_id: statusId,
        repair_notes: document.getElementById("repairNotes").value.trim(),
        labor_cost: Number(document.getElementById("laborCost").value || 0),
      }),
    });
    closeResolveModal();
    showAlert("alertBox", "Work order marked as resolved.", "success");
    await loadWorkOrders();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to resolve work order");
  } finally {
    setButtonLoading(btn, false);
  }
}

function openPartModal(woId, trackingId) {
  document.getElementById("partWoId").value = woId;
  document.getElementById("partWoLabel").textContent = trackingId;
  document.getElementById("partQuantity").value = 1;
  document.getElementById("partModal").classList.add("open");
}

function closePartModal() {
  document.getElementById("partModal").classList.remove("open");
}

async function handleAddPartSubmit(e) {
  e.preventDefault();
  showAlert("alertBox", "");
  const woId = document.getElementById("partWoId").value;
  const partId = Number(document.getElementById("partSelect").value);
  const quantity = Number(document.getElementById("partQuantity").value || 1);

  const btn = e.target.querySelector('button[type="submit"]');
  setButtonLoading(btn, true, "Adding...");
  try {
    await apiFetch(`/work-orders/${woId}/parts`, {
      method: "POST",
      body: JSON.stringify({ part_id: partId, quantity }),
    });
    closePartModal();
    showAlert("alertBox", "Part added to work order.", "success");
    await loadWorkOrders();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to add part");
  } finally {
    setButtonLoading(btn, false);
  }
}

initWorkOrdersPage();
