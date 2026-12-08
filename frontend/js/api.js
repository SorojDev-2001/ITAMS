// Shared API configuration and helpers for ITAMS frontend

const API_BASE = "http://127.0.0.1:5000/api";

/**
 * Resolve a page URL relative to the current location (root vs /pages/).
 */
function pageUrl(page) {
  return window.location.pathname.includes("/pages/") ? page : `pages/${page}`;
}

/**
 * Authenticated fetch wrapper for the Flask JSON API.
 * Automatically attaches Bearer token and handles 401 by logging out.
 */
async function apiFetch(path, options = {}) {
  const token = localStorage.getItem("token");
  const res = await fetch(API_BASE + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
      ...(options.headers || {}),
    },
  });

  if (res.status === 401 && !path.startsWith("/auth/login")) {
    if (typeof logout === "function") {
      logout();
    }
    throw new Error("Session expired. Please log in again.");
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

let _lookups = null;

/**
 * Load lookup tables once and cache them in sessionStorage.
 */
async function getLookups() {
  if (_lookups) return _lookups;
  const saved = sessionStorage.getItem("lookups");
  if (saved) {
    _lookups = JSON.parse(saved);
    return _lookups;
  }
  _lookups = await apiFetch("/lookups");
  sessionStorage.setItem("lookups", JSON.stringify(_lookups));
  return _lookups;
}

/**
 * Populate a <select> element from a lookup list of {id, name}.
 */
function fillSelect(selectEl, list, selectedId = null, placeholder = null) {
  if (!selectEl) return;
  const options = [];
  if (placeholder !== null) {
    options.push(`<option value="">${escapeHtml(placeholder)}</option>`);
  }
  for (const item of list || []) {
    const isSelected = selectedId !== null && Number(item.id) === Number(selectedId);
    options.push(
      `<option value="${item.id}" ${isSelected ? "selected" : ""}>${escapeHtml(formatLabel(item.name))}</option>`
    );
  }
  selectEl.innerHTML = options.join("");
}

/**
 * Authenticated binary download (e.g., PDF report or QR PNG).
 */
async function downloadFile(path, filename) {
  const token = localStorage.getItem("token");
  const res = await fetch(API_BASE + path, {
    headers: token ? { Authorization: "Bearer " + token } : {},
  });
  if (res.status === 401) {
    if (typeof logout === "function") logout();
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || `Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/**
 * Authenticated fetch returning an Object URL for inline <img> display (e.g., QR code).
 */
async function fetchBlobUrl(path) {
  const token = localStorage.getItem("token");
  const res = await fetch(API_BASE + path, {
    headers: token ? { Authorization: "Bearer " + token } : {},
  });
  if (res.status === 401) {
    if (typeof logout === "function") logout();
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    throw new Error(`Failed to load resource (${res.status})`);
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function formatMoney(amount) {
  const num = Number(amount || 0);
  return "Tk " + num.toFixed(2);
}

function formatLabel(name) {
  if (!name) return "";
  return String(name).replace(/_/g, " ");
}

function showAlert(containerId, message, type = "error") {
  const el = document.getElementById(containerId);
  if (el) {
    if (!message) {
      el.innerHTML = "";
    } else {
      el.innerHTML = `<div class="alert alert-${type}">${escapeHtml(message)}</div>`;
    }
  }
  if (message && type === "success") {
    showToast(message, "success");
  }
}

function showToast(message, type = "info", duration = 3000) {
  let container = document.getElementById("toastContainer");
  if (!container) {
    container = document.createElement("div");
    container.id = "toastContainer";
    container.className = "toast-container";
    document.body.appendChild(container);
  }
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  container.appendChild(toast);

  requestAnimationFrame(() => toast.classList.add("show"));
  setTimeout(() => {
    toast.classList.remove("show");
    setTimeout(() => toast.remove(), 220);
  }, duration);
}

function setButtonLoading(btn, isLoading, loadingText = "Saving...") {
  if (!btn) return;
  if (isLoading) {
    if (!btn.dataset.originalText) {
      btn.dataset.originalText = btn.textContent;
    }
    btn.disabled = true;
    btn.classList.add("is-loading");
    btn.textContent = loadingText;
  } else {
    btn.disabled = false;
    btn.classList.remove("is-loading");
    if (btn.dataset.originalText) {
      btn.textContent = btn.dataset.originalText;
      delete btn.dataset.originalText;
    }
  }
}

function setTableLoading(tbody, colspan, message = "Loading...") {
  if (!tbody) return;
  const hasContent = tbody.children.length > 0 && !tbody.querySelector(".loading-text");
  if (hasContent) {
    tbody.classList.add("is-refreshing");
  } else {
    tbody.classList.remove("is-refreshing");
    tbody.innerHTML = `<tr><td colspan="${colspan}" class="loading-text">${escapeHtml(message)}</td></tr>`;
  }
}

function confirmAction({
  title = "Confirm Action",
  message = "Are you sure?",
  confirmText = "Confirm",
  confirmClass = "btn-danger",
} = {}) {
  return new Promise((resolve) => {
    let backdrop = document.getElementById("itamsConfirmModal");
    if (!backdrop) {
      backdrop = document.createElement("div");
      backdrop.id = "itamsConfirmModal";
      backdrop.className = "modal-backdrop";
      backdrop.innerHTML = `
        <div class="modal" style="max-width:420px;">
          <div class="modal-header">
            <h3 class="card-title" id="itamsConfirmTitle"></h3>
            <button type="button" class="modal-close" id="itamsConfirmClose">&times;</button>
          </div>
          <p id="itamsConfirmMsg" style="color:var(--text-muted);font-size:0.92rem;"></p>
          <div class="modal-footer">
            <button type="button" class="btn btn-secondary" id="itamsConfirmCancel">Cancel</button>
            <button type="button" class="btn" id="itamsConfirmOk"></button>
          </div>
        </div>
      `;
      document.body.appendChild(backdrop);
    }

    const titleEl = document.getElementById("itamsConfirmTitle");
    const msgEl = document.getElementById("itamsConfirmMsg");
    const okBtn = document.getElementById("itamsConfirmOk");
    const cancelBtn = document.getElementById("itamsConfirmCancel");
    const closeBtn = document.getElementById("itamsConfirmClose");

    titleEl.textContent = title;
    msgEl.textContent = message;
    okBtn.textContent = confirmText;
    okBtn.className = `btn ${confirmClass}`;

    const cleanup = (result) => {
      backdrop.classList.remove("open");
      okBtn.onclick = null;
      cancelBtn.onclick = null;
      closeBtn.onclick = null;
      backdrop.onclick = null;
      resolve(result);
    };

    okBtn.onclick = () => cleanup(true);
    cancelBtn.onclick = () => cleanup(false);
    closeBtn.onclick = () => cleanup(false);
    backdrop.onclick = (e) => {
      if (e.target === backdrop) cleanup(false);
    };

    requestAnimationFrame(() => backdrop.classList.add("open"));
  });
}

function conditionBadge(name) {
  const map = {
    good: "badge-green",
    needs_repair: "badge-orange",
    under_maintenance: "badge-blue",
    retired: "badge-grey",
  };
  const cls = map[name] || "badge-grey";
  return `<span class="badge ${cls}">${escapeHtml(formatLabel(name || "unknown"))}</span>`;
}

function priorityBadge(name) {
  const map = {
    low: "badge-grey",
    medium: "badge-blue",
    high: "badge-orange",
    critical: "badge-red",
  };
  const cls = map[name] || "badge-grey";
  return `<span class="badge ${cls}">${escapeHtml(formatLabel(name || "unknown"))}</span>`;
}

function statusBadge(name) {
  const map = {
    open: "badge-grey",
    assigned: "badge-blue",
    in_progress: "badge-orange",
    resolved: "badge-purple",
    closed: "badge-green",
  };
  const cls = map[name] || "badge-grey";
  return `<span class="badge ${cls}">${escapeHtml(formatLabel(name || "unknown"))}</span>`;
}
