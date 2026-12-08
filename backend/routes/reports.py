from collections import defaultdict
from datetime import date, timedelta
from flask import Blueprint, jsonify, send_file
from sqlalchemy import func
from sqlalchemy.orm import selectinload
from models import Asset, Issue, WorkOrder, db
from services.pdf_service import generate_summary_pdf
from utils.auth import role_required

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


def _build_summary():
    # Monthly maintenance count and cost
    monthly_map = defaultdict(lambda: {"count": 0, "total_cost": 0.0})
    work_orders = WorkOrder.query.options(selectinload(WorkOrder.parts_used)).all()

    resolution_hours = []
    for wo in work_orders:
        if wo.created_at:
            month_key = wo.created_at.strftime("%Y-%m")
            monthly_map[month_key]["count"] += 1
            monthly_map[month_key]["total_cost"] += wo.total_cost
        if wo.created_at and wo.resolved_at:
            delta = (wo.resolved_at - wo.created_at).total_seconds() / 3600.0
            resolution_hours.append(delta)

    monthly_maintenance = [
        {
            "month": month,
            "count": vals["count"],
            "total_cost": round(vals["total_cost"], 2),
        }
        for month, vals in sorted(monthly_map.items())
    ]

    avg_resolution_hours = (
        round(sum(resolution_hours) / len(resolution_hours), 2)
        if resolution_hours
        else None
    )

    # Most failure-prone devices
    failure_rows = (
        db.session.query(Asset, func.count(Issue.id).label("issue_count"))
        .join(Issue, Issue.asset_id == Asset.id)
        .group_by(Asset.id)
        .order_by(func.count(Issue.id).desc())
        .limit(10)
        .all()
    )
    top_failure_prone = [
        {
            "asset_id": asset.id,
            "serial_no": asset.serial_no,
            "brand": asset.brand,
            "type": asset.asset_type.name if asset.asset_type else None,
            "issue_count": count,
        }
        for asset, count in failure_rows
    ]

    # Warranty expiring within 30 days
    today = date.today()
    cutoff = today + timedelta(days=30)
    expiring_assets = Asset.query.filter(
        Asset.warranty_expiry.isnot(None),
        Asset.warranty_expiry >= today,
        Asset.warranty_expiry <= cutoff,
    ).order_by(Asset.warranty_expiry.asc()).all()

    warranty_expiring_soon = [
        {
            "id": a.id,
            "serial_no": a.serial_no,
            "brand": a.brand,
            "type": a.asset_type.name if a.asset_type else None,
            "warranty_expiry": a.warranty_expiry.isoformat(),
        }
        for a in expiring_assets
    ]

    return {
        "monthly_maintenance": monthly_maintenance,
        "top_failure_prone": top_failure_prone,
        "avg_resolution_hours": avg_resolution_hours,
        "warranty_expiring_soon": warranty_expiring_soon,
    }


@reports_bp.route("/summary", methods=["GET"])
@role_required("admin", "superadmin")
def summary():
    """Return aggregated maintenance, failure, resolution time, and warranty reports."""
    return jsonify(_build_summary()), 200


@reports_bp.route("/pdf", methods=["GET"])
@role_required("admin", "superadmin")
def export_pdf():
    """Export the summary report as a downloadable PDF."""
    summary_data = _build_summary()
    buf = generate_summary_pdf(summary_data)
    return send_file(
        buf,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="itams_report.pdf",
    )
