// Employee issue reporting and request tracking

async function initReportIssuePage() {
  const user = await requireRole(["employee"]);
  if (!user) return;
  renderNav(user);

  try {
    const [assets, lookups] = await Promise.all([apiFetch("/assets"), getLookups()]);
    const assetSelect = document.getElementById("issueAsset");
    if (!assets.length) {
      assetSelect.innerHTML = '<option value="">No devices assigned to you</option>';
      document.getElementById("submitIssueBtn").disabled = true;
    } else {
      assetSelect.innerHTML = assets
        .map(
          (a) =>
            `<option value="${a.id}">${escapeHtml(formatLabel(a.type))} - ${escapeHtml(a.brand || "")} (${escapeHtml(a.serial_no)})</option>`
        )
        .join("");
    }
    fillSelect(document.getElementById("issuePriority"), lookups.priorities);
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to load form options");
  }

  document.getElementById("reportIssueForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    showAlert("alertBox", "");
    const btn = document.getElementById("submitIssueBtn");
    setButtonLoading(btn, true, "Submitting...");

    try {
      const res = await apiFetch("/issues", {
        method: "POST",
        body: JSON.stringify({
          asset_id: Number(document.getElementById("issueAsset").value),
          priority_id: Number(document.getElementById("issuePriority").value),
          description: document.getElementById("issueDescription").value.trim(),
        }),
      });
      e.target.reset();
      showAlert(
        "alertBox",
        `Issue reported! Your tracking ID is ${res.tracking_id}.`,
        "success"
      );
    } catch (err) {
      showAlert("alertBox", err.message || "Failed to submit issue");
    } finally {
      setButtonLoading(btn, false);
    }
  });
}

async function initMyRequestsPage() {
  const user = await requireRole(["employee"]);
  if (!user) return;
  renderNav(user);
  await loadMyRequests();
}

async function loadMyRequests() {
  const tbody = document.getElementById("requestsTableBody");
  setTableLoading(tbody, 6, "Loading requests...");

  try {
    const items = await apiFetch("/issues/mine");
    if (!items.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="empty-text">You have not reported any issues.</td></tr>';
      return;
    }

    tbody.innerHTML = items
      .map((item) => {
        const deviceLabel = item.asset
          ? `${formatLabel(item.asset.type)} ${item.asset.brand || ""} (${item.asset.serial_no})`
          : "-";
        const canConfirm = item.status === "resolved" && item.work_order_id;

        return `
          <tr>
            <td><strong>${escapeHtml(item.tracking_id)}</strong></td>
            <td>${escapeHtml(deviceLabel)}</td>
            <td>${escapeHtml(item.description)}</td>
            <td>${priorityBadge(item.priority)}</td>
            <td>${statusBadge(item.status)}</td>
            <td class="actions-cell">
              ${
                canConfirm
                  ? `<button type="button" class="btn btn-success btn-sm" onclick="confirmResolved(${item.work_order_id}, this)">Confirm Resolved</button>`
                  : "-"
              }
            </td>
          </tr>`;
      })
      .join("");
  } catch (err) {
    tbody.innerHTML = "";
    showAlert("alertBox", err.message || "Failed to load requests");
  } finally {
    tbody.classList.remove("is-refreshing");
  }
}

async function confirmResolved(workOrderId, btn) {
  showAlert("alertBox", "");
  setButtonLoading(btn, true, "Confirming...");
  try {
    await apiFetch(`/work-orders/${workOrderId}/confirm`, { method: "PUT" });
    showAlert("alertBox", "Resolution confirmed. Work order closed.", "success");
    await loadMyRequests();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to confirm resolution");
    setButtonLoading(btn, false);
  }
}
