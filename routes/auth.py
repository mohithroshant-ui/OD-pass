"""
Auth routes – login, logout, change-password.
"""
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import (
    create_access_token, jwt_required, get_jwt_identity, get_jwt
)
from bson import ObjectId
from models.user import verify_password, hash_password
from middleware.auth_middleware import any_role_required
from utils.audit_logger import log_action

auth_bp = Blueprint("auth", __name__)


def _db():
    return current_app.config["db"]


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = data.get("email", "").strip()
    password = data.get("password", "").strip()
    role = data.get("role", "").strip()

    if not email or not password or not role:
        return jsonify(msg="Email, password, and role are required"), 400

    db = _db()
    user = db.users.find_one({"email": email, "role": role})
    if not user:
        # try roll_no login for students
        if role == "student":
            user = db.users.find_one({"roll_no": email, "role": "student"})
        # try staff_id login for staff
        elif role != "admin":
            user = db.users.find_one({"staff_id": email, "role": role})

    if not user:
        return jsonify(msg="Invalid credentials"), 401

    if not user.get("is_active", False):
        return jsonify(msg="Account has been deactivated"), 403

    if not verify_password(password, user["password"]):
        return jsonify(msg="Invalid credentials"), 401

    token = create_access_token(identity=str(user["_id"]))

    log_action(db, user["_id"], user["role"], "login",
               "users", user["_id"], f"Login from {request.remote_addr}")

    return jsonify(
        token=token,
        role=user["role"],
        name=user["name"],
        is_first_login=user.get("is_first_login", False),
        user_id=str(user["_id"]),
    ), 200


@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    jti = get_jwt()["jti"]
    db = _db()
    db.token_blocklist.insert_one({"jti": jti})
    return jsonify(msg="Logged out"), 200


@auth_bp.route("/change-password", methods=["POST"])
def change_password(**kwargs):
    # Accept both JWT and direct token
    try:
        from flask_jwt_extended import verify_jwt_in_request
        verify_jwt_in_request()
        identity = get_jwt_identity()
    except Exception:
        return jsonify(msg="Unauthorized"), 401

    data = request.get_json(silent=True) or {}
    current_pw = data.get("current_password", "")
    new_pw = data.get("new_password", "")

    if not current_pw or not new_pw:
        return jsonify(msg="Current and new password are required"), 400
    if len(new_pw) < 6:
        return jsonify(msg="New password must be at least 6 characters"), 400

    db = _db()
    user = db.users.find_one({"_id": ObjectId(identity)})
    if not user:
        return jsonify(msg="User not found"), 404

    if not verify_password(current_pw, user["password"]):
        return jsonify(msg="Current password is incorrect"), 401

    db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {
            "password": hash_password(new_pw),
            "is_first_login": False,
        }}
    )

    log_action(db, user["_id"], user["role"], "change_password",
               "users", user["_id"], "Password changed")

    return jsonify(msg="Password changed successfully", role=user["role"]), 200


@auth_bp.route("/me", methods=["GET"])
@any_role_required
def me(**kwargs):
    user = kwargs["current_user"]
    return jsonify(
        user_id=str(user["_id"]),
        name=user["name"],
        email=user.get("email", ""),
        role=user["role"],
        department=user.get("department", ""),
        is_first_login=user.get("is_first_login", False),
    ), 200
