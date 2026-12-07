from datetime import datetime, timezone
from flask import Blueprint, g, jsonify, request
from models import (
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

    orders = query.order_by(WorkOrder.created_at.desc()).all()
    return jsonify([wo.to_dict() for wo in orders]), 200


@work_orders_bp.route("/<int:wo_id>/assign", methods=["PUT"])
@role_required("admin", "superadmin")
def assign_work_order(wo_id):
    """Assign a technician to an open work order and set status to 'assigned'."""
    wo = WorkOrder.query.get_or_404(wo_id)
    data = request.get_json(silent=True) or {}
    technician_id = data.get("technician_id")

    if not technician_id:
        return jsonify(error="technician_id is required"), 400

    technician = User.query.get(technician_id)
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

    new_status = WorkOrderStatus.query.get(status_id)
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
        wo.labor_cost = data["labor_cost"]

    wo.status_id = new_status.id
    if new_status.name == "resolved":
        wo.resolved_at = datetime.now(timezone.utc)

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

    part = Part.query.get(part_id)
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
    db.session.commit()
    return jsonify(wo.to_dict()), 200
