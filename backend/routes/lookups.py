from flask import Blueprint, jsonify
from models import AssetCondition, AssetType, Priority, Role, WorkOrderStatus
from utils.auth import login_required

lookups_bp = Blueprint("lookups", __name__, url_prefix="/api/lookups")


@lookups_bp.route("", methods=["GET"])
@login_required
def get_lookups():
    """Return all lookup tables as {id, name} lists for frontend dropdowns."""
    return jsonify(
        roles=[r.to_dict() for r in Role.query.order_by(Role.id).all()],
        asset_types=[t.to_dict() for t in AssetType.query.order_by(AssetType.id).all()],
        conditions=[c.to_dict() for c in AssetCondition.query.order_by(AssetCondition.id).all()],
        priorities=[p.to_dict() for p in Priority.query.order_by(Priority.id).all()],
        statuses=[s.to_dict() for s in WorkOrderStatus.query.order_by(WorkOrderStatus.id).all()],
    ), 200
