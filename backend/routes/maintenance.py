from datetime import date, timedelta
from flask import Blueprint, jsonify, request
from models import Asset, MaintenanceSchedule, db
from utils.auth import role_required

maintenance_bp = Blueprint("maintenance", __name__, url_prefix="/api/maintenance")


@maintenance_bp.route("", methods=["GET"])
@role_required("admin", "superadmin")
def list_schedules():
    """List all preventive maintenance schedules."""
    schedules = MaintenanceSchedule.query.order_by(MaintenanceSchedule.next_due.asc()).all()
    return jsonify([s.to_dict() for s in schedules]), 200


@maintenance_bp.route("", methods=["POST"])
@role_required("admin", "superadmin")
def create_schedule():
    """Create a preventive maintenance schedule for an asset."""
    data = request.get_json(silent=True) or {}
    asset_id = data.get("asset_id")
    task = (data.get("task") or "").strip()
    interval_days = data.get("interval_days")
    next_due_raw = data.get("next_due")

    if not asset_id or not task or not interval_days or not next_due_raw:
        return jsonify(error="asset_id, task, interval_days, and next_due are required"), 400

    if not db.session.get(Asset, asset_id):
        return jsonify(error="Asset not found"), 404

    try:
        interval_days = int(interval_days)
        if interval_days <= 0:
            raise ValueError
    except (TypeError, ValueError):
        return jsonify(error="interval_days must be a positive integer"), 400

    try:
        next_due = date.fromisoformat(str(next_due_raw))
    except ValueError:
        return jsonify(error="next_due must be in YYYY-MM-DD format"), 400

    schedule = MaintenanceSchedule(
        asset_id=asset_id,
        task=task,
        interval_days=interval_days,
        next_due=next_due,
    )
    db.session.add(schedule)
    db.session.commit()
    return jsonify(schedule.to_dict()), 201


@maintenance_bp.route("/<int:schedule_id>", methods=["PUT"])
@role_required("admin", "superadmin")
def update_schedule(schedule_id):
    """Update an existing maintenance schedule."""
    schedule = MaintenanceSchedule.query.get_or_404(schedule_id)
    data = request.get_json(silent=True) or {}

    if "asset_id" in data:
        if not db.session.get(Asset, data["asset_id"]):
            return jsonify(error="Asset not found"), 404
        schedule.asset_id = data["asset_id"]

    if "task" in data:
        task = (data["task"] or "").strip()
        if not task:
            return jsonify(error="task cannot be empty"), 400
        schedule.task = task

    if "interval_days" in data:
        try:
            interval = int(data["interval_days"])
            if interval <= 0:
                raise ValueError
            schedule.interval_days = interval
        except (TypeError, ValueError):
            return jsonify(error="interval_days must be a positive integer"), 400

    if "next_due" in data:
        try:
            schedule.next_due = date.fromisoformat(str(data["next_due"]))
        except ValueError:
            return jsonify(error="next_due must be in YYYY-MM-DD format"), 400

    db.session.commit()
    return jsonify(schedule.to_dict()), 200


@maintenance_bp.route("/<int:schedule_id>", methods=["DELETE"])
@role_required("admin", "superadmin")
def delete_schedule(schedule_id):
    """Delete a maintenance schedule."""
    schedule = MaintenanceSchedule.query.get_or_404(schedule_id)
    db.session.delete(schedule)
    db.session.commit()
    return jsonify(message="Maintenance schedule deleted"), 200


@maintenance_bp.route("/<int:schedule_id>/complete", methods=["POST"])
@role_required("admin", "superadmin")
def complete_schedule(schedule_id):
    """Mark a maintenance task completed and advance next_due by interval_days."""
    schedule = MaintenanceSchedule.query.get_or_404(schedule_id)
    base_date = max(schedule.next_due, date.today())
    schedule.next_due = base_date + timedelta(days=schedule.interval_days)
    db.session.commit()
    return jsonify(schedule.to_dict()), 200
