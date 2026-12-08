// Reports summary and authenticated PDF export (admin, superadmin)

let monthlyChartInstance = null;

async function initReportsPage() {
  const user = await requireRole(["admin", "superadmin"]);
  if (!user) return;
  renderNav(user);

  document.getElementById("downloadPdfBtn").addEventListener("click", async () => {
    const btn = document.getElementById("downloadPdfBtn");
    btn.disabled = true;
    btn.textContent = "Generating PDF...";
    try {
      await downloadFile("/reports/pdf", "itams_report.pdf");
    } catch (err) {
      showAlert("alertBox", err.message || "Failed to download PDF");
    } finally {
      btn.disabled = false;
      btn.textContent = "Download PDF Report";
    }
  });

  await loadReports();
}

async function loadReports() {
  try {
    const data = await apiFetch("/reports/summary");

    const avgEl = document.getElementById("avgResolution");
    avgEl.textContent =
      data.avg_resolution_hours !== null && data.avg_resolution_hours !== undefined
        ? `${data.avg_resolution_hours} hrs`
        : "N/A";

    const monthly = data.monthly_maintenance || [];
    const monthlyBody = document.getElementById("monthlyBody");
    monthlyBody.innerHTML = monthly.length
      ? monthly
          .map(
            (m) => `
          <tr>
            <td>${escapeHtml(m.month)}</td>
            <td>${m.count}</td>
            <td>${formatMoney(m.total_cost)}</td>
          </tr>`
          )
          .join("")
      : '<tr><td colspan="3" class="empty-text">No maintenance records yet.</td></tr>';

    renderMonthlyChart(monthly);

    const failure = data.top_failure_prone || [];
    const failureBody = document.getElementById("failureBody");
    failureBody.innerHTML = failure.length
      ? failure
          .map(
            (f) => `
          <tr>
            <td><a href="asset_detail.html?id=${f.asset_id}">${escapeHtml(f.serial_no)}</a></td>
            <td>${escapeHtml(formatLabel(f.type))}</td>
            <td>${escapeHtml(f.brand || "-")}</td>
            <td><strong>${f.issue_count}</strong></td>
          </tr>`
          )
          .join("")
      : '<tr><td colspan="4" class="empty-text">No issue records yet.</td></tr>';

    const warranty = data.warranty_expiring_soon || [];
    const warrantyBody = document.getElementById("warrantyBody");
    warrantyBody.innerHTML = warranty.length
      ? warranty
          .map(
            (w) => `
          <tr>
            <td><a href="asset_detail.html?id=${w.id}">${escapeHtml(w.serial_no)}</a></td>
            <td>${escapeHtml(formatLabel(w.type))}</td>
            <td>${escapeHtml(w.brand || "-")}</td>
            <td>${escapeHtml(w.warranty_expiry)}</td>
          </tr>`
          )
          .join("")
      : '<tr><td colspan="4" class="empty-text">No warranties expiring within 30 days.</td></tr>';
  } catch (err) {
    showAlert("alertBox", err.message || "Failed to load reports");
  }
}

function renderMonthlyChart(monthly) {
  const canvas = document.getElementById("monthlyChart");
  if (!canvas || typeof Chart === "undefined" || !monthly.length) return;

  if (monthlyChartInstance) {
    monthlyChartInstance.destroy();
  }

  monthlyChartInstance = new Chart(canvas, {
    type: "bar",
    data: {
      labels: monthly.map((m) => m.month),
      datasets: [
        {
          label: "Total Cost (Tk)",
          data: monthly.map((m) => m.total_cost),
          backgroundColor: "rgba(37, 99, 235, 0.7)",
        },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: true } },
    },
  });
}

initReportsPage();
