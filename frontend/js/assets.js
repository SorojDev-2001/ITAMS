// Asset list, filters, add/edit, assign modal, and asset detail page

let assetPageUser = null;
let cachedAssets = [];
let cachedUsers = [];

function isAdminRole(user) {
  return user && (user.role === "admin" || user.role === "superadmin");
}

async function initAssetsPage() {
  assetPageUser = await requireRole(["superadmin", "admin", "employee", "technician"]);
  if (!assetPageUser) return;
  renderNav(assetPageUser);

  const admin = isAdminRole(assetPageUser);
  if (admin) {
    document.getElementById("addAssetBtn").classList.remove("hidden");
  }

  try {
    const lookups = await getLookups();
    fillSelect(document.getElementById("filterType"), lookups.asset_types, null, "All Types");
    fillSelect(document.getElementById("filterCondition"), lookups.conditions, null, "All Conditions");
    fillSelect(document.getElementById("assetType"), lookups.asset_types);
    fillSelect(document.getElementById("assetCondition"), lookups.conditions);

    if (admin) {
      cachedUsers = await apiFetch("/users");
      const assignSelect = document.getElementById("assignUserId");
      assignSelect.innerHTML = cachedUsers
        .map((u) => `<option value="${u.id}">${escapeHtml(u.name)} (${escapeHtml(u.role)})</option>`)
        .join("");
    }
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to initialize asset page");
  }

  document.getElementById("filterForm").addEventListener("submit", (e) => {
    e.preventDefault();
    loadAssets();
  });
  document.getElementById("resetFilterBtn").addEventListener("click", () => {
    document.getElementById("filterForm").reset();
    loadAssets();
  });
  document.getElementById("addAssetBtn").addEventListener("click", () => openAssetModal(null));
  document.getElementById("assetForm").addEventListener("submit", handleSaveAsset);
  document.getElementById("assignForm").addEventListener("submit", handleAssignAsset);

  await loadAssets();
}

async function loadAssets() {
  const tbody = document.getElementById("assetsTableBody");
  setTableLoading(tbody, 7, "Loading assets...");

  const params = new URLSearchParams();
  const search = document.getElementById("filterSearch").value.trim();
  const typeId = document.getElementById("filterType").value;
  const conditionId = document.getElementById("filterCondition").value;
  const location = document.getElementById("filterLocation").value.trim();

  if (search) params.set("search", search);
  if (typeId) params.set("type_id", typeId);
  if (conditionId) params.set("condition_id", conditionId);
  if (location) params.set("location", location);

  const qs = params.toString() ? `?${params.toString()}` : "";

  try {
    cachedAssets = await apiFetch(`/assets${qs}`);
    if (!cachedAssets.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="empty-text">No assets found.</td></tr>';
      return;
    }

    const admin = isAdminRole(assetPageUser);
    tbody.innerHTML = cachedAssets
      .map(
        (a) => `
      <tr>
        <td>${escapeHtml(formatLabel(a.type))}</td>
        <td>${escapeHtml(a.brand || "-")}</td>
        <td><strong>${escapeHtml(a.serial_no)}</strong></td>
        <td>${escapeHtml(a.location || "-")}</td>
        <td>${conditionBadge(a.condition)}</td>
        <td>${a.current_holder ? escapeHtml(a.current_holder.name) : '<span class="badge badge-grey">Unassigned</span>'}</td>
        <td class="actions-cell">
          <a href="asset_detail.html?id=${a.id}" class="btn btn-secondary btn-sm">View</a>
          ${
            admin
              ? `<button type="button" class="btn btn-secondary btn-sm" onclick="openAssetModal(${a.id})">Edit</button>
                 <button type="button" class="btn btn-primary btn-sm" onclick="openAssignModal(${a.id}, '${escapeHtml(a.serial_no)}')">Assign</button>
                 <button type="button" class="btn btn-danger btn-sm" onclick="handleDeleteAsset(${a.id}, '${escapeHtml(a.serial_no)}', this)">Delete</button>`
              : ""
          }
        </td>
      </tr>`
      )
      .join("");
  } catch (err) {
    tbody.innerHTML = "";
    showAlert("alertBox", err.message || "Failed to load assets");
  } finally {
    tbody.classList.remove("is-refreshing");
  }
}

function openAssetModal(assetId) {
  const modal = document.getElementById("assetModal");
  const form = document.getElementById("assetForm");
  form.reset();

  if (assetId) {
    const asset = cachedAssets.find((a) => a.id === assetId);
    if (!asset) return;
    document.getElementById("assetModalTitle").textContent = "Edit Asset";
    document.getElementById("assetId").value = asset.id;
    document.getElementById("assetType").value = asset.type_id;
    document.getElementById("assetBrand").value = asset.brand || "";
    document.getElementById("assetSerial").value = asset.serial_no || "";
    document.getElementById("assetPurchaseDate").value = asset.purchase_date || "";
    document.getElementById("assetPurchasePrice").value = asset.purchase_price ?? 0;
    document.getElementById("assetWarranty").value = asset.warranty_expiry || "";
    document.getElementById("assetLocation").value = asset.location || "";
    document.getElementById("assetCondition").value = asset.condition_id;
  } else {
    document.getElementById("assetModalTitle").textContent = "Add Asset";
    document.getElementById("assetId").value = "";
  }
  modal.classList.add("open");
}

function closeAssetModal() {
  document.getElementById("assetModal").classList.remove("open");
}

async function handleSaveAsset(e) {
  e.preventDefault();
  showAlert("alertBox", "");
  const btn = e.target.querySelector('button[type="submit"]');
  const id = document.getElementById("assetId").value;

  const payload = {
    type_id: Number(document.getElementById("assetType").value),
    brand: document.getElementById("assetBrand").value.trim(),
    serial_no: document.getElementById("assetSerial").value.trim(),
    purchase_date: document.getElementById("assetPurchaseDate").value || null,
    purchase_price: Number(document.getElementById("assetPurchasePrice").value || 0),
    warranty_expiry: document.getElementById("assetWarranty").value || null,
    location: document.getElementById("assetLocation").value.trim(),
    condition_id: Number(document.getElementById("assetCondition").value),
  };

  setButtonLoading(btn, true, id ? "Updating..." : "Saving...");
  try {
    if (id) {
      await apiFetch(`/assets/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      showAlert("alertBox", "Asset updated.", "success");
    } else {
      await apiFetch("/assets", { method: "POST", body: JSON.stringify(payload) });
      showAlert("alertBox", "Asset created.", "success");
    }
    closeAssetModal();
    await loadAssets();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to save asset");
  } finally {
    setButtonLoading(btn, false);
  }
}

function openAssignModal(assetId, serialNo) {
  document.getElementById("assignAssetId").value = assetId;
  document.getElementById("assignAssetLabel").textContent = serialNo;
  document.getElementById("assignModal").classList.add("open");
}

function closeAssignModal() {
  document.getElementById("assignModal").classList.remove("open");
}

async function handleAssignAsset(e) {
  e.preventDefault();
  showAlert("alertBox", "");
  const btn = e.target.querySelector('button[type="submit"]');
  const assetId = document.getElementById("assignAssetId").value;
  const userId = Number(document.getElementById("assignUserId").value);

  setButtonLoading(btn, true, "Assigning...");
  try {
    await apiFetch(`/assets/${assetId}/assign`, {
      method: "POST",
      body: JSON.stringify({ user_id: userId }),
    });
    closeAssignModal();
    showAlert("alertBox", "Asset assigned successfully.", "success");
    await loadAssets();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to assign asset");
  } finally {
    setButtonLoading(btn, false);
  }
}

async function handleDeleteAsset(assetId, serialNo, btn) {
  const confirmed = await confirmAction({
    title: "Delete Asset",
    message: `Delete asset "${serialNo}"? This cannot be undone.`,
    confirmText: "Delete",
  });
  if (!confirmed) return;
  showAlert("alertBox", "");
  setButtonLoading(btn, true, "Deleting...");
  try {
    await apiFetch(`/assets/${assetId}`, { method: "DELETE" });
    showAlert("alertBox", "Asset deleted.", "success");
    await loadAssets();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to delete asset");
    setButtonLoading(btn, false);
  }
}

// ---------------------------------------------------------------------------
// Asset Detail Page (asset_detail.html?id=<id>)
// ---------------------------------------------------------------------------

async function initAssetDetailPage() {
  const user = await requireRole(["superadmin", "admin", "employee", "technician"]);
  if (!user) return;
  renderNav(user);

  const params = new URLSearchParams(window.location.search);
  const assetId = params.get("id");
  if (!assetId) {
    showAlert("alertBox", "Missing asset id in URL (?id=...)");
    return;
  }

  const admin = isAdminRole(user);

  try {
    const asset = await apiFetch(`/assets/${assetId}`);
    renderAssetInfo(asset);

    // Repair history + Replace-or-Repair banner (available to admin, superadmin, current holder)
    try {
      const history = await apiFetch(`/assets/${assetId}/history`);
      renderRepairHistory(history);
    } catch (err) {
      document.getElementById("historyCard").classList.add("hidden");
    }

    // Assignment history & QR code (admin / superadmin only)
    if (admin) {
      document.getElementById("assignmentsCard").classList.remove("hidden");
      document.getElementById("qrCard").classList.remove("hidden");

      const assignments = await apiFetch(`/assets/${assetId}/assignments`);
      renderAssignments(assignments);

      const qrUrl = await fetchBlobUrl(`/assets/${assetId}/qr`);
      const qrImg = document.getElementById("qrImage");
      qrImg.src = qrUrl;

      document.getElementById("downloadQrBtn").addEventListener("click", () => {
        downloadFile(`/assets/${assetId}/qr`, `asset_${assetId}_qr.png`).catch((e) =>
          showAlert("alertBox", e.message)
        );
      });
    }
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to load asset details");
  }
}

function renderAssetInfo(a) {
  document.getElementById("assetInfo").innerHTML = `
    <div class="detail-item"><div class="detail-label">Type</div><div class="detail-value">${escapeHtml(formatLabel(a.type))}</div></div>
    <div class="detail-item"><div class="detail-label">Brand</div><div class="detail-value">${escapeHtml(a.brand || "-")}</div></div>
    <div class="detail-item"><div class="detail-label">Serial No</div><div class="detail-value">${escapeHtml(a.serial_no)}</div></div>
    <div class="detail-item"><div class="detail-label">Location</div><div class="detail-value">${escapeHtml(a.location || "-")}</div></div>
    <div class="detail-item"><div class="detail-label">Condition</div><div class="detail-value">${conditionBadge(a.condition)}</div></div>
    <div class="detail-item"><div class="detail-label">Current Holder</div><div class="detail-value">${a.current_holder ? `${escapeHtml(a.current_holder.name)} (${escapeHtml(a.current_holder.email)})` : "Unassigned"}</div></div>
    <div class="detail-item"><div class="detail-label">Purchase Date</div><div class="detail-value">${escapeHtml(a.purchase_date || "-")}</div></div>
    <div class="detail-item"><div class="detail-label">Purchase Price</div><div class="detail-value">${formatMoney(a.purchase_price)}</div></div>
    <div class="detail-item"><div class="detail-label">Warranty Expiry</div><div class="detail-value">${escapeHtml(a.warranty_expiry || "-")}</div></div>
  `;
}

function renderAssignments(rows) {
  const tbody = document.getElementById("assignmentsBody");
  if (!rows.length) {
    tbody.innerHTML = '<tr><td colspan="4" class="empty-text">No assignment history.</td></tr>';
    return;
  }
  tbody.innerHTML = rows
    .map(
      (r) => `
      <tr>
        <td>${escapeHtml(r.user_name || "-")}</td>
        <td>${escapeHtml(r.user_email || "-")}</td>
        <td>${escapeHtml(r.assigned_date || "-")}</td>
        <td>${r.returned_date ? escapeHtml(r.returned_date) : '<span class="badge badge-green">Current</span>'}</td>
      </tr>`
    )
    .join("");
}

function renderRepairHistory(history) {
  if (history.recommend_replace) {
    document.getElementById("replaceBanner").classList.remove("hidden");
  }

  document.getElementById("totalRepairCost").textContent = formatMoney(history.total_repair_cost);

  const tbody = document.getElementById("historyBody");
  const orders = history.work_orders || [];
  if (!orders.length) {
    tbody.innerHTML = '<tr><td colspan="6" class="empty-text">No repair history for this asset.</td></tr>';
    return;
  }

  tbody.innerHTML = orders
    .map((wo) => {
      const partsText = (wo.parts || [])
        .map((p) => `${p.part_name} x${p.quantity}`)
        .join(", ");
      return `
        <tr>
          <td><strong>${escapeHtml(wo.tracking_id)}</strong></td>
          <td>${statusBadge(wo.status)}</td>
          <td>${escapeHtml(wo.technician_name || "-")}</td>
          <td>${escapeHtml(partsText || "-")}</td>
          <td>${formatMoney(wo.labor_cost)}</td>
          <td>${formatMoney(wo.total_cost)}</td>
        </tr>`;
    })
    .join("");
}
