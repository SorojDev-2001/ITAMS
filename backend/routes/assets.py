from datetime import date
from flask import Blueprint, current_app, g, jsonify, request, send_file
from sqlalchemy import or_
from sqlalchemy.orm import joinedload, selectinload
from models import (
    Asset,
    AssetAssignment,
    AssetCondition,
    AssetType,
    Issue,
    User,
    WorkOrder,
    db,
)
from services.qr_service import generate_qr_png
from utils.auth import login_required, role_required

assets_bp = Blueprint("assets", __name__, url_prefix="/api/assets")


def _parse_date(value):
    if not value:
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


@assets_bp.route("", methods=["GET"])
@login_required
def list_assets():
    """List assets. Employees see only devices they currently hold."""
    query = Asset.query

    role_name = g.current_user.role.name if g.current_user.role else None
    if role_name == "employee":
        query = query.join(AssetAssignment).filter(
            AssetAssignment.user_id == g.current_user.id,
            AssetAssignment.returned_date.is_(None),
        )

    search = (request.args.get("search") or "").strip()
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Asset.brand.ilike(pattern),
                Asset.serial_no.ilike(pattern),
                Asset.location.ilike(pattern),
            )
        )

    type_id = request.args.get("type_id", type=int)
    if type_id:
        query = query.filter(Asset.type_id == type_id)

    condition_id = request.args.get("condition_id", type=int)
    if condition_id:
        query = query.filter(Asset.condition_id == condition_id)

    location = (request.args.get("location") or "").strip()
    if location:
        query = query.filter(Asset.location.ilike(f"%{location}%"))

    assets = (
        query.options(
            joinedload(Asset.asset_type),
            joinedload(Asset.condition),
            selectinload(Asset.assignments).joinedload(AssetAssignment.user),
        )
        .order_by(Asset.id.asc())
        .all()
    )
    return jsonify([a.to_dict() for a in assets]), 200


@assets_bp.route("", methods=["POST"])
@role_required("admin", "superadmin")
def create_asset():
    """Create a new IT asset."""
    data = request.get_json(silent=True) or {}
    type_id = data.get("type_id")
    serial_no = (data.get("serial_no") or "").strip()

    if not type_id or not serial_no:
        return jsonify(error="type_id and serial_no are required"), 400

    if not db.session.get(AssetType, type_id):
        return jsonify(error="Invalid type_id"), 400

    if Asset.query.filter_by(serial_no=serial_no).first():
        return jsonify(error="serial_no already exists"), 409

    condition_id = data.get("condition_id")
    if condition_id:
        if not db.session.get(AssetCondition, condition_id):
            return jsonify(error="Invalid condition_id"), 400
    else:
        good_cond = AssetCondition.query.filter_by(name="good").first()
        if not good_cond:
            return jsonify(error="Default condition 'good' not seeded"), 500
        condition_id = good_cond.id

    try:
        purchase_date = _parse_date(data.get("purchase_date"))
        warranty_expiry = _parse_date(data.get("warranty_expiry"))
    except ValueError:
        return jsonify(error="Dates must be in YYYY-MM-DD format"), 400

    asset = Asset(
        type_id=type_id,
        brand=(data.get("brand") or "").strip() or None,
        serial_no=serial_no,
        purchase_date=purchase_date,
        purchase_price=data.get("purchase_price", 0) or 0,
        warranty_expiry=warranty_expiry,
        location=(data.get("location") or "").strip() or None,
        condition_id=condition_id,
    )
    db.session.add(asset)
    db.session.commit()

    return jsonify(asset.to_dict()), 201


@assets_bp.route("/<int:asset_id>", methods=["GET"])
@login_required
def get_asset(asset_id):
    """Get asset details. Employees can only view devices they currently hold."""
    asset = Asset.query.get_or_404(asset_id)

    role_name = g.current_user.role.name if g.current_user.role else None
    if role_name == "employee":
        active = asset.current_assignment
        if not active or active.user_id != g.current_user.id:
            return jsonify(error="Forbidden"), 403

    return jsonify(asset.to_dict()), 200


@assets_bp.route("/<int:asset_id>", methods=["PUT"])
@role_required("admin", "superadmin")
def update_asset(asset_id):
    """Update an existing asset."""
    asset = Asset.query.get_or_404(asset_id)
    data = request.get_json(silent=True) or {}

    if "type_id" in data:
        if not db.session.get(AssetType, data["type_id"]):
            return jsonify(error="Invalid type_id"), 400
        asset.type_id = data["type_id"]

    if "condition_id" in data:
        if not db.session.get(AssetCondition, data["condition_id"]):
            return jsonify(error="Invalid condition_id"), 400
        asset.condition_id = data["condition_id"]

    if "serial_no" in data:
        new_serial = (data["serial_no"] or "").strip()
        if not new_serial:
            return jsonify(error="serial_no cannot be empty"), 400
        existing = Asset.query.filter(
            Asset.serial_no == new_serial, Asset.id != asset.id
        ).first()
        if existing:
            return jsonify(error="serial_no already exists"), 409
        asset.serial_no = new_serial

    if "brand" in data:
        asset.brand = (data["brand"] or "").strip() or None
    if "location" in data:
        asset.location = (data["location"] or "").strip() or None
    if "purchase_price" in data:
        asset.purchase_price = data["purchase_price"] if data["purchase_price"] is not None else 0

    try:
        if "purchase_date" in data:
            asset.purchase_date = _parse_date(data["purchase_date"])
        if "warranty_expiry" in data:
            asset.warranty_expiry = _parse_date(data["warranty_expiry"])
    except ValueError:
        return jsonify(error="Dates must be in YYYY-MM-DD format"), 400

    db.session.commit()
    return jsonify(asset.to_dict()), 200


@assets_bp.route("/<int:asset_id>", methods=["DELETE"])
@role_required("admin", "superadmin")
def delete_asset(asset_id):
    """Delete an asset."""
    asset = Asset.query.get_or_404(asset_id)
    db.session.delete(asset)
    db.session.commit()
    return jsonify(message="Asset deleted"), 200


@assets_bp.route("/<int:asset_id>/assign", methods=["POST"])
@role_required("admin", "superadmin")
def assign_asset(asset_id):
    """Assign an asset to a user, closing any previous open assignment."""
    asset = Asset.query.get_or_404(asset_id)
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")

    if not user_id:
        return jsonify(error="user_id is required"), 400

    user = db.session.get(User, user_id)
    if not user:
        return jsonify(error="User not found"), 404

    today = date.today()
    open_assignments = AssetAssignment.query.filter_by(
        asset_id=asset.id, returned_date=None
    ).all()
    for open_row in open_assignments:
        open_row.returned_date = today

    assignment = AssetAssignment(
        asset_id=asset.id,
        user_id=user.id,
        assigned_date=today,
        returned_date=None,
    )
    db.session.add(assignment)
    db.session.commit()

    return jsonify(assignment.to_dict()), 201


@assets_bp.route("/<int:asset_id>/assignments", methods=["GET"])
@role_required("admin", "superadmin")
def list_asset_assignments(asset_id):
    """Return full assignment history for an asset."""
    Asset.query.get_or_404(asset_id)
    rows = (
        AssetAssignment.query.filter_by(asset_id=asset_id)
        .order_by(AssetAssignment.id.desc())
        .all()
    )
    return jsonify([r.to_dict() for r in rows]), 200


@assets_bp.route("/<int:asset_id>/history", methods=["GET"])
@login_required
def asset_repair_history(asset_id):
    """Return repair history, total repair cost, and Replace-or-Repair flag."""
    asset = Asset.query.get_or_404(asset_id)

    role_name = g.current_user.role.name if g.current_user.role else None
    if role_name not in ("admin", "superadmin"):
        active = asset.current_assignment
        if not active or active.user_id != g.current_user.id:
            return jsonify(error="Forbidden"), 403

    work_orders = (
        WorkOrder.query.join(Issue)
        .filter(Issue.asset_id == asset.id)
        .order_by(WorkOrder.created_at.desc())
        .all()
    )

    total_repair_cost = round(sum(wo.total_cost for wo in work_orders), 2)
    purchase_price = float(asset.purchase_price or 0)
    recommend_replace = purchase_price > 0 and total_repair_cost > (0.60 * purchase_price)

    return jsonify(
        asset_id=asset.id,
        purchase_price=purchase_price,
        total_repair_cost=total_repair_cost,
        recommend_replace=recommend_replace,
        work_orders=[wo.to_dict() for wo in work_orders],
    ), 200


@assets_bp.route("/<int:asset_id>/qr", methods=["GET"])
@role_required("admin", "superadmin")
def asset_qr(asset_id):
    """Return a PNG QR code linking to the asset detail page on the frontend."""
    Asset.query.get_or_404(asset_id)
    frontend_url = current_app.config["FRONTEND_URL"].rstrip("/")
    target_url = f"{frontend_url}/pages/asset_detail.html?id={asset_id}"
    buf = generate_qr_png(target_url)
    return send_file(buf, mimetype="image/png", download_name=f"asset_{asset_id}_qr.png")
