import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _styled_table(data):
    table = Table(data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def generate_summary_pdf(summary: dict) -> io.BytesIO:
    """Render the ITAMS summary report into an in-memory PDF document."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, title="ITAMS Maintenance Report")
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph("ITAMS - Maintenance & Asset Summary Report", styles["Title"]))
    elements.append(Spacer(1, 12))

    avg_hours = summary.get("avg_resolution_hours")
    avg_text = f"{avg_hours:.2f} hours" if avg_hours is not None else "N/A"
    elements.append(Paragraph(f"<b>Average Resolution Time:</b> {avg_text}", styles["Normal"]))
    elements.append(Spacer(1, 14))

    # Monthly maintenance
    elements.append(Paragraph("Monthly Maintenance Count & Cost", styles["Heading2"]))
    monthly = summary.get("monthly_maintenance", [])
    if monthly:
        rows = [["Month", "Work Orders", "Total Cost"]]
        for m in monthly:
            rows.append([m["month"], str(m["count"]), f"Tk {m['total_cost']:.2f}"])
        elements.append(_styled_table(rows))
    else:
        elements.append(Paragraph("No work order data available.", styles["Normal"]))
    elements.append(Spacer(1, 14))

    # Top failure-prone devices
    elements.append(Paragraph("Most Failure-Prone Devices", styles["Heading2"]))
    top_devices = summary.get("top_failure_prone", [])
    if top_devices:
        rows = [["Asset ID", "Type", "Brand", "Serial No", "Issues"]]
        for d in top_devices:
            rows.append(
                [
                    str(d["asset_id"]),
                    d.get("type") or "",
                    d.get("brand") or "",
                    d.get("serial_no") or "",
                    str(d["issue_count"]),
                ]
            )
        elements.append(_styled_table(rows))
    else:
        elements.append(Paragraph("No issue data available.", styles["Normal"]))
    elements.append(Spacer(1, 14))

    # Warranty expiring soon
    elements.append(Paragraph("Warranties Expiring Within 30 Days", styles["Heading2"]))
    warranties = summary.get("warranty_expiring_soon", [])
    if warranties:
        rows = [["Asset ID", "Brand", "Serial No", "Warranty Expiry"]]
        for w in warranties:
            rows.append(
                [
                    str(w["id"]),
                    w.get("brand") or "",
                    w.get("serial_no") or "",
                    w.get("warranty_expiry") or "",
                ]
            )
        elements.append(_styled_table(rows))
    else:
        elements.append(Paragraph("No warranties expiring in the next 30 days.", styles["Normal"]))

    doc.build(elements)
    buf.seek(0)
    return buf
