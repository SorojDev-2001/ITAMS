from datetime import datetime, timezone
from flask import Blueprint, g, jsonify, request
from sqlalchemy.orm import joinedload, selectinload
from models import (
    Asset,
    AssetCondition,
    Issue,
    Part,
    User,
    WorkOrder,
    WorkOrderPart,
    WorkOrderStatus,
    db,
)
from utils.auth import role_required

work_orders_bp = Blueprint("work_orders", __name__, url_prefix="/api/work-orders")

ALLOWED_TRANSITIONS = {
    "open": "assigned",
    "assigned": "in_progress",
    "in_progress": "resolved",
    "resolved": "closed",
}


@work_orders_bp.route("", methods=["GET"])
@role_required("admin", "superadmin", "technician")
def list_work_orders():
    """List work orders. Admin sees all; technician sees only assigned jobs."""
    query = WorkOrder.query
    role_name = g.current_user.role.name if g.current_user.role else None
    if role_name == "technician":
        query = query.filter(WorkOrder.technician_id == g.current_user.id)

    orders = (
        query.options(
            joinedload(WorkOrder.status),
            joinedload(WorkOrder.technician),
            joinedload(WorkOrder.issue).joinedload(Issue.priority),
            joinedload(WorkOrder.issue).joinedload(Issue.reporter),
            joinedload(WorkOrder.issue).joinedload(Issue.asset).joinedload(Asset.asset_type),
            selectinload(WorkOrder.parts_used).joinedload(WorkOrderPart.part),
        )
        .order_by(WorkOrder.created_at.desc())
        .all()
    )
    return jsonify([wo.to_dict() for wo in orders]), 200


def _sync_asset_condition(wo, target_condition_name):
    asset = wo.issue.asset if wo.issue else None
    if not asset or (asset.condition and asset.condition.name == "retired"):
        return
    cond = AssetCondition.query.filter_by(name=target_condition_name).first()
    if cond:
        asset.condition_id = cond.id


@work_orders_bp.route("/<int:wo_id>/assign", methods=["PUT"])
@role_required("admin", "superadmin")
def assign_work_order(wo_id):
    """Assign a technician to an open work order and set status to 'assigned'."""
    wo = WorkOrder.query.get_or_404(wo_id)
    data = request.get_json(silent=True) or {}
    technician_id = data.get("technician_id")

    if not technician_id:
        return jsonify(error="technician_id is required"), 400

    technician = db.session.get(User, technician_id)
    if not technician or not technician.role or technician.role.name != "technician":
        return jsonify(error="User is not a valid technician"), 400

    current_status = wo.status.name if wo.status else None
    if ALLOWED_TRANSITIONS.get(current_status) != "assigned":
        return jsonify(error="Invalid status change"), 400

    assigned_status = WorkOrderStatus.query.filter_by(name="assigned").first()
    if not assigned_status:
        return jsonify(error="Work order status 'assigned' not seeded"), 500

    wo.technician_id = technician.id
    wo.status_id = assigned_status.id
    db.session.commit()

    return jsonify(wo.to_dict()), 200


@work_orders_bp.route("/<int:wo_id>/status", methods=["PUT"])
@role_required("technician")
def update_work_order_status(wo_id):
    """Technician updates status (assigned -> in_progress -> resolved), notes, and labor cost."""
    wo = WorkOrder.query.get_or_404(wo_id)
    if wo.technician_id != g.current_user.id:
        return jsonify(error="Forbidden: not assigned to you"), 403

    data = request.get_json(silent=True) or {}
    status_id = data.get("status_id")
    if not status_id:
        return jsonify(error="status_id is required"), 400

    new_status = db.session.get(WorkOrderStatus, status_id)
    if not new_status:
        return jsonify(error="Invalid status_id"), 400

    current_status_name = wo.status.name if wo.status else None
    if ALLOWED_TRANSITIONS.get(current_status_name) != new_status.name:
        return jsonify(error="Invalid status change"), 400

    if new_status.name not in ("in_progress", "resolved"):
        return jsonify(error="Technicians can only transition to in_progress or resolved"), 400

    if "repair_notes" in data:
        wo.repair_notes = data["repair_notes"]
    if "labor_cost" in data and data["labor_cost"] is not None:
        try:
            labor_cost = float(data["labor_cost"])
        except (TypeError, ValueError):
            return jsonify(error="labor_cost must be a number"), 400
        if labor_cost < 0:
            return jsonify(error="labor_cost cannot be negative"), 400
        wo.labor_cost = labor_cost

    wo.status_id = new_status.id
    if new_status.name == "in_progress":
        _sync_asset_condition(wo, "under_maintenance")
    elif new_status.name == "resolved":
        wo.resolved_at = datetime.now(timezone.utc)
        _sync_asset_condition(wo, "good")

    db.session.commit()
    return jsonify(wo.to_dict()), 200


@work_orders_bp.route("/<int:wo_id>/parts", methods=["POST"])
@role_required("technician")
def add_work_order_part(wo_id):
    """Record a part used on a work order, snapshotting unit_cost from the catalog."""
    wo = WorkOrder.query.get_or_404(wo_id)
    if wo.technician_id != g.current_user.id:
        return jsonify(error="Forbidden: not assigned to you"), 403

    data = request.get_json(silent=True) or {}
    part_id = data.get("part_id")
    quantity = data.get("quantity", 1)

    if not part_id:
        return jsonify(error="part_id is required"), 400
    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        return jsonify(error="quantity must be an integer"), 400
    if quantity <= 0:
        return jsonify(error="quantity must be positive"), 400

    if wo.status and wo.status.name == "closed":
        return jsonify(error="Cannot modify parts on a closed work order"), 400

    part = db.session.get(Part, part_id)
    if not part:
        return jsonify(error="Part not found"), 404

    existing = WorkOrderPart.query.filter_by(
        work_order_id=wo.id, part_id=part.id
    ).first()
    if existing:
        existing.quantity += quantity
    else:
        entry = WorkOrderPart(
            work_order_id=wo.id,
            part_id=part.id,
            quantity=quantity,
            unit_cost=part.unit_price,
        )
        db.session.add(entry)

    db.session.commit()
    return jsonify(wo.to_dict()), 201


@work_orders_bp.route("/<int:wo_id>/parts/<int:part_id>", methods=["DELETE"])
@role_required("technician")
def remove_work_order_part(wo_id, part_id):
    """Remove a part entry from an open/in-progress work order."""
    wo = WorkOrder.query.get_or_404(wo_id)
    if wo.technician_id != g.current_user.id:
        return jsonify(error="Forbidden: not assigned to you"), 403
    if wo.status and wo.status.name == "closed":
        return jsonify(error="Cannot modify parts on a closed work order"), 400

    entry = WorkOrderPart.query.filter_by(work_order_id=wo.id, part_id=part_id).first()
    if not entry:
        return jsonify(error="Part entry not found on work order"), 404

    db.session.delete(entry)
    db.session.commit()
    return jsonify(wo.to_dict()), 200


@work_orders_bp.route("/<int:wo_id>/confirm", methods=["PUT"])
@role_required("employee")
def confirm_work_order(wo_id):
    """Employee confirms resolution, moving a 'resolved' work order to 'closed'."""
    wo = WorkOrder.query.get_or_404(wo_id)
    if not wo.issue or wo.issue.reported_by != g.current_user.id:
        return jsonify(error="Forbidden: you did not report this issue"), 403

    current_status_name = wo.status.name if wo.status else None
    if ALLOWED_TRANSITIONS.get(current_status_name) != "closed":
        return jsonify(error="Invalid status change"), 400

    closed_status = WorkOrderStatus.query.filter_by(name="closed").first()
    if not closed_status:
        return jsonify(error="Work order status 'closed' not seeded"), 500

    wo.status_id = closed_status.id
    _sync_asset_condition(wo, "good")
    db.session.commit()
    return jsonify(wo.to_dict()), 200
