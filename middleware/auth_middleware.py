"""
Authentication middleware – role-based decorators.
"""
from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from bson import ObjectId


def _get_db():
    from flask import current_app
    return current_app.config["db"]


def _role_required(required_role):
    """Generic role gate."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            identity = get_jwt_identity()
            db = _get_db()
            user = db.users.find_one({"_id": ObjectId(identity)})
            if not user:
                return jsonify(msg="User not found"), 401
            if not user.get("is_active", False):
                return jsonify(msg="Account deactivated"), 403
            if user["role"] != required_role:
                return jsonify(msg="Forbidden – wrong role"), 403
            kwargs["current_user"] = user
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def any_role_required(fn):
    """Allow any authenticated active user."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        identity = get_jwt_identity()
        db = _get_db()
        user = db.users.find_one({"_id": ObjectId(identity)})
        if not user:
            return jsonify(msg="User not found"), 401
        if not user.get("is_active", False):
            return jsonify(msg="Account deactivated"), 403
        kwargs["current_user"] = user
        return fn(*args, **kwargs)
    return wrapper


admin_required      = _role_required("admin")
hod_required        = _role_required("hod")
dept_head_required  = _role_required("dept_head")
event_head_required = _role_required("event_head")
faculty_required    = _role_required("faculty")
student_required    = _role_required("student")
