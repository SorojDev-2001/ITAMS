from datetime import date, datetime, timedelta, timezone
from flask import Blueprint, g, jsonify
from sqlalchemy import func
from sqlalchemy.orm import selectinload
from models import Asset, AssetAssignment, Issue, Role, User, WorkOrder, WorkOrderStatus, db
from utils.auth import login_required

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


def _cost_this_month():
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    orders = (
        WorkOrder.query.options(selectinload(WorkOrder.parts_used))
        .filter(WorkOrder.created_at >= month_start)
        .all()
    )
    return round(sum(wo.total_cost for wo in orders), 2)


def _open_work_orders_count():
    return (
        WorkOrder.query.join(WorkOrderStatus)
        .filter(WorkOrderStatus.name != "closed")
        .count()
    )


def _warranty_expiring_soon_count():
    today = date.today()
    cutoff = today + timedelta(days=30)
    return Asset.query.filter(
        Asset.warranty_expiry.isnot(None),
        Asset.warranty_expiry >= today,
        Asset.warranty_expiry <= cutoff,
    ).count()


@dashboard_bp.route("", methods=["GET"])
@login_required
def get_dashboard():
    """Return role-specific dashboard summary cards."""
    user = g.current_user
    role_name = user.role.name if user.role else None

    if role_name == "superadmin":
        role_counts = (
            db.session.query(Role.name, func.count(User.id))
            .outerjoin(User, User.role_id == Role.id)
            .group_by(Role.name)
            .all()
        )
        return jsonify(
            role="superadmin",
            users_by_role={name: count for name, count in role_counts},
            total_assets=Asset.query.count(),
            open_work_orders=_open_work_orders_count(),
            cost_this_month=_cost_this_month(),
        ), 200

    if role_name == "admin":
        return jsonify(
            role="admin",
            total_assets=Asset.query.count(),
            open_work_orders=_open_work_orders_count(),
            cost_this_month=_cost_this_month(),
            warranty_expiring_soon=_warranty_expiring_soon_count(),
        ), 200

    if role_name == "employee":
        held_assets = (
            Asset.query.join(AssetAssignment)
            .filter(
                AssetAssignment.user_id == user.id,
                AssetAssignment.returned_date.is_(None),
            )
            .all()
        )
        my_issues = (
            Issue.query.filter_by(reported_by=user.id)
            .order_by(Issue.id.desc())
            .all()
        )
        return jsonify(
            role="employee",
            my_devices=[a.to_dict() for a in held_assets],
            my_requests=[
                {
                    "id": i.id,
                    "tracking_id": i.tracking_id,
                    "description": i.description,
                    "priority": i.priority.name if i.priority else None,
                    "status": (
                        i.work_order.status.name
                        if i.work_order and i.work_order.status
                        else None
                    ),
                    "work_order_id": i.work_order.id if i.work_order else None,
                }
                for i in my_issues
            ],
        ), 200

    if role_name == "technician":
        my_orders = (
            WorkOrder.query.filter_by(technician_id=user.id)
            .order_by(WorkOrder.created_at.desc())
            .all()
        )
        by_status = {}
        for wo in my_orders:
            sname = wo.status.name if wo.status else "unknown"
            by_status[sname] = by_status.get(sname, 0) + 1

        return jsonify(
            role="technician",
            jobs_by_status=by_status,
            my_jobs=[wo.to_dict() for wo in my_orders],
        ), 200

    return jsonify(error="Unknown role"), 400
