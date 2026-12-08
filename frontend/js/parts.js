// Parts catalog management (admin, superadmin)

let partsList = [];

async function initPartsPage() {
  const user = await requireRole(["admin", "superadmin"]);
  if (!user) return;
  renderNav(user);

  document.getElementById("partForm").addEventListener("submit", handleSavePart);
  document.getElementById("cancelEditBtn").addEventListener("click", resetPartForm);

  await loadParts();
}

async function loadParts() {
  const tbody = document.getElementById("partsTableBody");
  setTableLoading(tbody, 3, "Loading parts...");

  try {
    partsList = await apiFetch("/parts");
    if (!partsList.length) {
      tbody.innerHTML = '<tr><td colspan="3" class="empty-text">No parts in catalog.</td></tr>';
      return;
    }

    tbody.innerHTML = partsList
      .map(
        (p) => `
        <tr>
          <td>${escapeHtml(p.name)}</td>
          <td>${formatMoney(p.unit_price)}</td>
          <td class="actions-cell">
            <button type="button" class="btn btn-secondary btn-sm" onclick="editPart(${p.id})">Edit</button>
            <button type="button" class="btn btn-danger btn-sm" onclick="deletePart(${p.id}, '${escapeHtml(p.name)}', this)">Delete</button>
          </td>
        </tr>`
      )
      .join("");
  } catch (err) {
    tbody.innerHTML = "";
    showAlert("alertBox", err.message || "Failed to load parts");
  } finally {
    tbody.classList.remove("is-refreshing");
  }
}

function editPart(partId) {
  const part = partsList.find((p) => p.id === partId);
  if (!part) return;
  document.getElementById("partId").value = part.id;
  document.getElementById("partName").value = part.name;
  document.getElementById("partPrice").value = part.unit_price;
  document.getElementById("partFormTitle").textContent = "Edit Part";
  document.getElementById("cancelEditBtn").classList.remove("hidden");
}

function resetPartForm() {
  document.getElementById("partForm").reset();
  document.getElementById("partId").value = "";
  document.getElementById("partFormTitle").textContent = "Add Part";
  document.getElementById("cancelEditBtn").classList.add("hidden");
}

async function handleSavePart(e) {
  e.preventDefault();
  showAlert("alertBox", "");
  const btn = e.target.querySelector('button[type="submit"]');
  const id = document.getElementById("partId").value;
  const payload = {
    name: document.getElementById("partName").value.trim(),
    unit_price: Number(document.getElementById("partPrice").value || 0),
  };

  setButtonLoading(btn, true, id ? "Updating..." : "Saving...");
  try {
    if (id) {
      await apiFetch(`/parts/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      showAlert("alertBox", "Part updated.", "success");
    } else {
      await apiFetch("/parts", { method: "POST", body: JSON.stringify(payload) });
      showAlert("alertBox", "Part added.", "success");
    }
    resetPartForm();
    await loadParts();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to save part");
  } finally {
    setButtonLoading(btn, false);
  }
}

async function deletePart(partId, name, btn) {
  const confirmed = await confirmAction({
    title: "Delete Part",
    message: `Delete part "${name}"?`,
    confirmText: "Delete",
  });
  if (!confirmed) return;
  showAlert("alertBox", "");
  setButtonLoading(btn, true, "Deleting...");
  try {
    await apiFetch(`/parts/${partId}`, { method: "DELETE" });
    showAlert("alertBox", "Part deleted.", "success");
    await loadParts();
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to delete part");
    setButtonLoading(btn, false);
  }
}

initPartsPage();
