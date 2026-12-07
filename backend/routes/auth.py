from flask import Blueprint, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash
from models import Role, User, db
from utils.auth import generate_token, login_required

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/register", methods=["POST"])
def register():
    """Public registration endpoint: creates an employee account only."""
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not name or not email or not password:
        return jsonify(error="name, email, and password are required"), 400

    if User.query.filter_by(email=email).first():
        return jsonify(error="Email already registered"), 409

    employee_role = Role.query.filter_by(name="employee").first()
    if not employee_role:
        return jsonify(error="Employee role not seeded in database"), 500

    user = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password),
        role_id=employee_role.id,
    )
    db.session.add(user)
    db.session.commit()

    return jsonify(user=user.to_dict()), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    """Authenticate user by email and password and return a JWT token."""
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify(error="email and password are required"), 400

    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify(error="Invalid email or password"), 401

    token = generate_token(user)
    return jsonify(token=token, user=user.to_dict()), 200


@auth_bp.route("/me", methods=["GET"])
@login_required
def me():
    """Return the currently authenticated user's profile."""
    return jsonify(g.current_user.to_dict()), 200
