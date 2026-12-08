from flask import Blueprint, g, jsonify, request
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash
from models import Role, User, db
from utils.auth import role_required

users_bp = Blueprint("users", __name__, url_prefix="/api/users")


@users_bp.route("", methods=["GET"])
@role_required("admin", "superadmin")
def list_users():
    """List users, optionally filtered by ?role=<role_name>."""
    role_filter = (request.args.get("role") or "").strip().lower()
    query = User.query.join(Role)
    if role_filter:
        query = query.filter(Role.name == role_filter)

    users = query.order_by(User.id.asc()).all()
    return jsonify([u.to_dict() for u in users]), 200


@users_bp.route("", methods=["POST"])
@role_required("admin", "superadmin")
def create_user():
    """Create a user. Admin cannot create admin; nobody can create superadmin."""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role_id = data.get("role_id")

    if not name or not email or not password or not role_id:
        return jsonify(error="name, email, password, and role_id are required"), 400

    target_role = db.session.get(Role, role_id)
    if not target_role:
        return jsonify(error="Invalid role_id"), 400

    if target_role.name == "superadmin":
        return jsonify(error="Cannot create superadmin via API"), 403

    caller_role = g.current_user.role.name if g.current_user.role else None
    if caller_role == "admin" and target_role.name == "admin":
        return jsonify(error="Admin cannot create another admin"), 403

    if User.query.filter_by(email=email).first():
        return jsonify(error="Email already registered"), 409

    user = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password),
        role_id=target_role.id,
    )
    db.session.add(user)
    db.session.commit()

    return jsonify(user.to_dict()), 201


@users_bp.route("/<int:user_id>", methods=["DELETE"])
@role_required("admin", "superadmin")
def delete_user(user_id):
    """Delete a user. Superadmin can delete admins/others; admin can delete non-admins."""
    target = User.query.get_or_404(user_id)

    if target.id == g.current_user.id:
        return jsonify(error="Cannot delete your own account"), 400

    target_role = target.role.name if target.role else None
    caller_role = g.current_user.role.name if g.current_user.role else None

    if target_role == "superadmin":
        return jsonify(error="Cannot delete superadmin"), 403

    if caller_role == "admin" and target_role == "admin":
        return jsonify(error="Admin cannot delete an admin account"), 403

    try:
        db.session.delete(target)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="Cannot delete user with existing linked records"), 400

    return jsonify(message="User deleted"), 200
