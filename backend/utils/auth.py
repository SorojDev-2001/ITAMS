from datetime import datetime, timedelta, timezone
from functools import wraps
import jwt
from flask import current_app, g, jsonify, request
from models import User, db


def generate_token(user):
    """Create a signed JWT token containing user_id and role name."""
    now = datetime.now(timezone.utc)
    payload = {
        "user_id": user.id,
        "role": user.role.name if user.role else None,
        "iat": now,
        "exp": now + timedelta(hours=24),
    }
    return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")


def decode_token(token):
    """Decode and validate a JWT token."""
    return jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])


def _authenticate_request():
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None, (jsonify(error="Missing or invalid Authorization header"), 401)

    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        return None, (jsonify(error="Missing token"), 401)

    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError:
        return None, (jsonify(error="Token has expired"), 401)
    except jwt.InvalidTokenError:
        return None, (jsonify(error="Invalid token"), 401)

    user = db.session.get(User, payload.get("user_id"))
    if not user:
        return None, (jsonify(error="User not found"), 401)

    return user, None


def login_required(fn):
    """Decorator requiring a valid JWT Bearer token."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user, err = _authenticate_request()
        if err:
            return err
        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper


def role_required(*allowed_roles):
    """Decorator requiring authentication and a matching role name from itams_roles."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user, err = _authenticate_request()
            if err:
                return err
            g.current_user = user

            role_name = user.role.name if user.role else None
            # Superadmin passes every admin check
            effective_roles = set(allowed_roles)
            if "admin" in effective_roles:
                effective_roles.add("superadmin")

            if role_name not in effective_roles:
                return jsonify(error="Forbidden: insufficient permissions"), 403
            return fn(*args, **kwargs)

        return wrapper

    return decorator
