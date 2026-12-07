from flask import Blueprint, jsonify, request
from sqlalchemy.exc import IntegrityError
from models import Part, db
from utils.auth import role_required

parts_bp = Blueprint("parts", __name__, url_prefix="/api/parts")


@parts_bp.route("", methods=["GET"])
@role_required("admin", "superadmin", "technician")
def list_parts():
    """List all parts in the catalog."""
    parts = Part.query.order_by(Part.id.asc()).all()
    return jsonify([p.to_dict() for p in parts]), 200


@parts_bp.route("", methods=["POST"])
@role_required("admin", "superadmin")
def create_part():
    """Add a new part to the catalog."""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    unit_price = data.get("unit_price", 0)

    if not name:
        return jsonify(error="name is required"), 400

    part = Part(name=name, unit_price=unit_price if unit_price is not None else 0)
    db.session.add(part)
    db.session.commit()
    return jsonify(part.to_dict()), 201


@parts_bp.route("/<int:part_id>", methods=["PUT"])
@role_required("admin", "superadmin")
def update_part(part_id):
    """Update a part's name or unit_price."""
    part = Part.query.get_or_404(part_id)
    data = request.get_json(silent=True) or {}

    if "name" in data:
        name = (data["name"] or "").strip()
        if not name:
            return jsonify(error="name cannot be empty"), 400
        part.name = name

    if "unit_price" in data and data["unit_price"] is not None:
        part.unit_price = data["unit_price"]

    db.session.commit()
    return jsonify(part.to_dict()), 200


@parts_bp.route("/<int:part_id>", methods=["DELETE"])
@role_required("admin", "superadmin")
def delete_part(part_id):
    """Delete a part from the catalog."""
    part = Part.query.get_or_404(part_id)
    try:
        db.session.delete(part)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Cannot delete part referenced by existing work orders"), 400
    return jsonify(message="Part deleted"), 200
