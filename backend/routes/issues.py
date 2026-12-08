from datetime import datetime, timezone
from flask import Blueprint, g, jsonify, request
from models import (
    Asset,
    AssetAssignment,
    AssetCondition,
    Issue,
    Priority,
    WorkOrder,
    WorkOrderStatus,
    db,
)
from utils.auth import role_required

issues_bp = Blueprint("issues", __name__, url_prefix="/api/issues")


def _generate_tracking_id():
    year = datetime.now(timezone.utc).year
    prefix = f"ISS-{year}-"
    last_issue = (
        Issue.query.filter(Issue.tracking_id.like(f"{prefix}%"))
        .order_by(Issue.id.desc())
        .first()
    )
    if last_issue:
        try:
            seq = int(last_issue.tracking_id.split("-")[-1]) + 1
        except ValueError:
            seq = Issue.query.count() + 1
    else:
        seq = 1
    return f"{prefix}{seq:04d}"


@issues_bp.route("", methods=["POST"])
@role_required("employee")
def report_issue():
    """Report an issue on a device the employee currently holds and auto-create a work order."""
    data = request.get_json(silent=True) or {}
    asset_id = data.get("asset_id")
    description = (data.get("description") or "").strip()
    priority_id = data.get("priority_id")

    if not asset_id or not description or not priority_id:
        return jsonify(error="asset_id, description, and priority_id are required"), 400

    asset = db.session.get(Asset, asset_id)
    if not asset:
        return jsonify(error="Asset not found"), 404

    active_assignment = AssetAssignment.query.filter_by(
        asset_id=asset.id, user_id=g.current_user.id, returned_date=None
    ).first()
    if not active_assignment:
        return jsonify(error="You can only report issues on devices currently assigned to you"), 403

    priority = db.session.get(Priority, priority_id)
    if not priority:
        return jsonify(error="Invalid priority_id"), 400

    open_status = WorkOrderStatus.query.filter_by(name="open").first()
    if not open_status:
        return jsonify(error="Work order status 'open' not seeded"), 500

    issue = Issue(
        tracking_id=_generate_tracking_id(),
        asset_id=asset.id,
        reported_by=g.current_user.id,
        description=description,
        priority_id=priority.id,
    )
    db.session.add(issue)
    db.session.flush()

    work_order = WorkOrder(
        issue_id=issue.id,
        status_id=open_status.id,
    )
    db.session.add(work_order)

    if not asset.condition or asset.condition.name != "retired":
        needs_repair = AssetCondition.query.filter_by(name="needs_repair").first()
        if needs_repair:
            asset.condition_id = needs_repair.id

    db.session.commit()

    return jsonify(
        id=issue.id,
        tracking_id=issue.tracking_id,
        asset_id=issue.asset_id,
        description=issue.description,
        priority_id=issue.priority_id,
        priority=priority.name,
        work_order_id=work_order.id,
        status_id=open_status.id,
        status=open_status.name,
    ), 201


@issues_bp.route("/mine", methods=["GET"])
@role_required("employee")
def my_issues():
    """Return all issues reported by the logged-in employee."""
    issues = (
        Issue.query.filter_by(reported_by=g.current_user.id)
        .order_by(Issue.id.desc())
        .all()
    )

    result = []
    for issue in issues:
        wo = issue.work_order
        asset = issue.asset
        result.append(
            {
                "id": issue.id,
                "tracking_id": issue.tracking_id,
                "asset_id": issue.asset_id,
                "asset": (
                    {
                        "id": asset.id,
                        "serial_no": asset.serial_no,
                        "brand": asset.brand,
                        "type": asset.asset_type.name if asset.asset_type else None,
                    }
                    if asset
                    else None
                ),
                "description": issue.description,
                "priority_id": issue.priority_id,
                "priority": issue.priority.name if issue.priority else None,
                "work_order_id": wo.id if wo else None,
                "status_id": wo.status_id if wo else None,
                "status": wo.status.name if wo and wo.status else None,
                "created_at": wo.created_at.isoformat() if wo and wo.created_at else None,
            }
        )
    return jsonify(result), 200
