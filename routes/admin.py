"""
Admin routes – user management, bulk upload.
"""
from flask import Blueprint, request, jsonify, current_app
from bson import ObjectId
from datetime import datetime
from models.user import create_user_doc, hash_password
from middleware.auth_middleware import admin_required
from utils.excel_handler import process_student_excel, process_staff_excel
from utils.audit_logger import log_action
from config import ALLOWED_EXCEL_EXTENSIONS, MAX_EXCEL_SIZE

admin_bp = Blueprint("admin", __name__)


def _db():
    return current_app.config["db"]


@admin_bp.route("/users", methods=["GET"])
@admin_required
def list_users(**kwargs):
    db = _db()
    page = int(request.args.get("page", 1))
    per_page = 20
    skip = (page - 1) * per_page

    query = {}
    role_filter = request.args.get("role")
    dept_filter = request.args.get("department")
    active_filter = request.args.get("is_active")
    search = request.args.get("search", "").strip()

    if role_filter:
        query["role"] = role_filter
    if dept_filter:
        query["department"] = dept_filter
    if active_filter is not None:
        query["is_active"] = active_filter.lower() == "true"
    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"email": {"$regex": search, "$options": "i"}},
            {"roll_no": {"$regex": search, "$options": "i"}},
            {"staff_id": {"$regex": search, "$options": "i"}},
        ]

    total = db.users.count_documents(query)
    users = list(db.users.find(query, {"password": 0})
                 .sort("created_at", -1)
                 .skip(skip).limit(per_page))

    for u in users:
        u["_id"] = str(u["_id"])
        if u.get("created_by"):
            u["created_by"] = str(u["created_by"])

    return jsonify(users=users, total=total, page=page,
                   pages=(total + per_page - 1) // per_page), 200


@admin_bp.route("/users", methods=["POST"])
@admin_required
def create_user(**kwargs):
    data = request.get_json(silent=True) or {}
    required = ["name", "email", "password", "role", "department"]
    for f in required:
        if not data.get(f):
            return jsonify(msg=f"'{f}' is required"), 400

    db = _db()
    if db.users.find_one({"email": data["email"]}):
        return jsonify(msg="Email already exists"), 409

    doc = create_user_doc(
        name=data["name"],
        email=data["email"],
        password=data["password"],
        role=data["role"],
        department=data["department"],
        staff_id=data.get("staff_id"),
        roll_no=data.get("roll_no"),
        created_by=str(kwargs["current_user"]["_id"]),
    )
    result = db.users.insert_one(doc)

    # If student, also create student record
    if data["role"] == "student" and data.get("roll_no"):
        db.students.insert_one({
            "name": data["name"],
            "roll_no": data["roll_no"],
            "department": data["department"],
            "year": data.get("year", ""),
            "dob": data.get("dob", ""),
            "user_id": result.inserted_id,
            "created_at": datetime.utcnow(),
        })

    log_action(db, kwargs["current_user"]["_id"],
               "admin", "create_user", "users",
               result.inserted_id, f"Created user {data['email']}")

    return jsonify(msg="User created", user_id=str(result.inserted_id)), 201


@admin_bp.route("/users/<uid>", methods=["PUT"])
@admin_required
def edit_user(uid, **kwargs):
    data = request.get_json(silent=True) or {}
    db = _db()
    updates = {}
    for field in ("name", "email", "department"):
        if data.get(field):
            updates[field] = data[field]
    if not updates:
        return jsonify(msg="Nothing to update"), 400

    db.users.update_one({"_id": ObjectId(uid)}, {"$set": updates})

    log_action(db, kwargs["current_user"]["_id"],
               "admin", "edit_user", "users",
               ObjectId(uid), f"Updated fields: {list(updates.keys())}")

    return jsonify(msg="User updated"), 200


@admin_bp.route("/users/<uid>", methods=["DELETE"])
@admin_required
def deactivate_user(uid, **kwargs):
    db = _db()
    db.users.update_one({"_id": ObjectId(uid)},
                        {"$set": {"is_active": False}})

    log_action(db, kwargs["current_user"]["_id"],
               "admin", "deactivate_user", "users",
               ObjectId(uid), "Deactivated user")

    return jsonify(msg="User deactivated"), 200


@admin_bp.route("/users/<uid>/reset-password", methods=["POST"])
@admin_required
def reset_password(uid, **kwargs):
    db = _db()
    user = db.users.find_one({"_id": ObjectId(uid)})
    if not user:
        return jsonify(msg="User not found"), 404

    # Determine default password
    if user["role"] == "student":
        student = db.students.find_one({"user_id": user["_id"]})
        default_pw = student["dob"] if student else user.get("roll_no", "password123")
    else:
        default_pw = user.get("staff_id", "password123")

    db.users.update_one(
        {"_id": user["_id"]},
        {"$set": {
            "password": hash_password(default_pw),
            "is_first_login": True,
        }}
    )

    log_action(db, kwargs["current_user"]["_id"],
               "admin", "reset_password", "users",
               user["_id"], "Password reset to default")

    return jsonify(msg="Password reset to default"), 200


@admin_bp.route("/users/bulk-upload", methods=["POST"])
@admin_required
def bulk_upload(**kwargs):
    if "file" not in request.files:
        return jsonify(msg="No file uploaded"), 400

    file = request.files["file"]
    upload_type = request.form.get("type", "student")  # student or staff

    if not file.filename:
        return jsonify(msg="Empty filename"), 400

    ext = file.filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXCEL_EXTENSIONS:
        return jsonify(msg=f"Only {', '.join(ALLOWED_EXCEL_EXTENSIONS)} allowed"), 400

    # Check file size
    file.seek(0, 2)
    size = file.tell()
    file.seek(0)
    if size > MAX_EXCEL_SIZE:
        return jsonify(msg="File too large (max 10 MB)"), 400

    db = _db()
    created_by = str(kwargs["current_user"]["_id"])

    if upload_type == "staff":
        success, errors = process_staff_excel(db, file, created_by)
    else:
        success, errors = process_student_excel(db, file, created_by)

    log_action(db, kwargs["current_user"]["_id"],
               "admin", "bulk_upload", "users", None,
               f"Bulk upload ({upload_type}): {success} ok, {len(errors)} errors")

    return jsonify(msg=f"Uploaded {success} {upload_type}(s)",
                   success_count=success, errors=errors), 200


@admin_bp.route("/stats", methods=["GET"])
@admin_required
def stats(**kwargs):
    db = _db()
    total = db.users.count_documents({})
    active = db.users.count_documents({"is_active": True})
    students = db.users.count_documents({"role": "student"})
    staff = db.users.count_documents({"role": {"$ne": "student"}})
    return jsonify(total_users=total, active_users=active,
                   total_students=students, total_staff=staff), 200
