"""
Department Head routes – approve / reject OD records.
"""
from flask import Blueprint, request, jsonify, current_app
from bson import ObjectId
from datetime import datetime
from middleware.auth_middleware import dept_head_required
from utils.audit_logger import log_action
from utils.notification_helper import send_notification
from config import get_current_academic_year

dept_head_bp = Blueprint("dept_head", __name__)


def _db():
    return current_app.config["db"]


def _enrich_od(db, rec):
    """Add student and event info to an OD record dict."""
    rec["_id"] = str(rec["_id"])
    student = db.students.find_one({"_id": rec.get("student_id")})
    if student:
        rec["student_name"] = student["name"]
        rec["roll_no"] = student["roll_no"]
        rec["department"] = student.get("department", "")
        rec["year"] = student.get("year", "")
    else:
        rec["student_name"] = "Unknown"
        rec["roll_no"] = ""

    if rec.get("event_id"):
        event = db.events.find_one({"_id": rec["event_id"]})
        rec["event_name"] = event["event_name"] if event else ""
    else:
        rec["event_name"] = ""

    rec["student_id"] = str(rec.get("student_id", ""))
    rec["event_id"] = str(rec["event_id"]) if rec.get("event_id") else None
    rec["od_date"] = rec["od_date"].strftime("%Y-%m-%d") if rec.get("od_date") else ""
    rec["created_at"] = rec["created_at"].isoformat() if rec.get("created_at") else ""
    for k in ("dept_head_id", "hod_id"):
        if rec.get(k):
            rec[k] = str(rec[k])
    if rec.get("dept_approved_at"):
        rec["dept_approved_at"] = rec["dept_approved_at"].isoformat()
    if rec.get("hod_approved_at"):
        rec["hod_approved_at"] = rec["hod_approved_at"].isoformat()
    return rec


@dept_head_bp.route("/pending", methods=["GET"])
@dept_head_required
def pending(**kwargs):
    db = _db()
    user = kwargs["current_user"]
    ay = request.args.get("academic_year", get_current_academic_year())

    query = {"status": "pending", "academic_year": ay}
    # Dept head sees only their department
    # Get students in dept
    dept_students = [s["_id"] for s in
                     db.students.find({"department": user["department"]}, {"_id": 1})]
    query["student_id"] = {"$in": dept_students}

    recs = list(db.od_records.find(query).sort("created_at", -1))
    out = [_enrich_od(db, r) for r in recs]
    return jsonify(records=out), 200


@dept_head_bp.route("/approve/<rid>", methods=["POST"])
@dept_head_required
def approve(rid, **kwargs):
    db = _db()
    user = kwargs["current_user"]
    rec = db.od_records.find_one({"_id": ObjectId(rid)})
    if not rec:
        return jsonify(msg="OD record not found"), 404
    if rec["status"] != "pending":
        return jsonify(msg="OD is not pending"), 400

    db.od_records.update_one(
        {"_id": ObjectId(rid)},
        {"$set": {
            "status": "dept_approved",
            "dept_head_id": user["_id"],
            "dept_approved_at": datetime.utcnow(),
        }}
    )

    # Notify HOD
    hod = db.users.find_one({"role": "hod", "department": user["department"]})
    if hod:
        student = db.students.find_one({"_id": rec["student_id"]})
        sname = student["name"] if student else "A student"
        send_notification(db, hod["_id"],
                          f"OD for {sname} approved by dept head – pending your approval",
                          f"/hod/dashboard",
                          "approval")

    log_action(db, user["_id"], user["role"], "dept_approve",
               "od_records", ObjectId(rid), "Dept head approved")

    return jsonify(msg="OD approved by department head"), 200


@dept_head_bp.route("/approve/bulk", methods=["POST"])
@dept_head_required
def bulk_approve(**kwargs):
    data = request.get_json(silent=True) or {}
    ids = data.get("ids", [])
    if not ids:
        return jsonify(msg="No IDs provided"), 400
    db = _db()
    user = kwargs["current_user"]
    count = 0
    for rid in ids:
        rec = db.od_records.find_one({"_id": ObjectId(rid), "status": "pending"})
        if rec:
            db.od_records.update_one(
                {"_id": ObjectId(rid)},
                {"$set": {
                    "status": "dept_approved",
                    "dept_head_id": user["_id"],
                    "dept_approved_at": datetime.utcnow(),
                }}
            )
            count += 1
    log_action(db, user["_id"], user["role"], "bulk_dept_approve",
               "od_records", None, f"Bulk approved {count} records")
    return jsonify(msg=f"Approved {count} OD records"), 200


@dept_head_bp.route("/reject/<rid>", methods=["POST"])
@dept_head_required
def reject(rid, **kwargs):
    data = request.get_json(silent=True) or {}
    reason = data.get("reason", "").strip()
    if not reason:
        return jsonify(msg="Rejection reason is required"), 400

    db = _db()
    user = kwargs["current_user"]
    rec = db.od_records.find_one({"_id": ObjectId(rid)})
    if not rec:
        return jsonify(msg="OD record not found"), 404

    db.od_records.update_one(
        {"_id": ObjectId(rid)},
        {"$set": {
            "status": "rejected",
            "dept_rejection_reason": reason,
            "dept_head_id": user["_id"],
        }}
    )

    # Notify student or event head
    student = db.students.find_one({"_id": rec["student_id"]})
    if student:
        send_notification(db, student["user_id"],
                          f"Your OD request has been rejected: {reason}",
                          "/student/dashboard", "rejection")

    if rec.get("event_id"):
        event = db.events.find_one({"_id": rec["event_id"]})
        if event:
            send_notification(db, event["event_head_id"],
                              f"OD for event '{event['event_name']}' rejected: {reason}",
                              "/event-head/dashboard", "rejection")

    log_action(db, user["_id"], user["role"], "dept_reject",
               "od_records", ObjectId(rid), f"Rejected: {reason}")

    return jsonify(msg="OD rejected"), 200


@dept_head_bp.route("/approved", methods=["GET"])
@dept_head_required
def approved(**kwargs):
    db = _db()
    user = kwargs["current_user"]
    ay = request.args.get("academic_year", get_current_academic_year())
    dept_students = [s["_id"] for s in
                     db.students.find({"department": user["department"]}, {"_id": 1})]
    recs = list(db.od_records.find({
        "status": {"$in": ["dept_approved", "hod_approved"]},
        "academic_year": ay,
        "student_id": {"$in": dept_students},
    }).sort("dept_approved_at", -1))
    out = [_enrich_od(db, r) for r in recs]
    return jsonify(records=out), 200


@dept_head_bp.route("/rejected", methods=["GET"])
@dept_head_required
def rejected(**kwargs):
    db = _db()
    user = kwargs["current_user"]
    ay = request.args.get("academic_year", get_current_academic_year())
    dept_students = [s["_id"] for s in
                     db.students.find({"department": user["department"]}, {"_id": 1})]
    recs = list(db.od_records.find({
        "status": "rejected",
        "academic_year": ay,
        "student_id": {"$in": dept_students},
    }).sort("created_at", -1))
    out = [_enrich_od(db, r) for r in recs]
    return jsonify(records=out), 200


@dept_head_bp.route("/stats", methods=["GET"])
@dept_head_required
def stats(**kwargs):
    db = _db()
    user = kwargs["current_user"]
    ay = request.args.get("academic_year", get_current_academic_year())
    dept_students = [s["_id"] for s in
                     db.students.find({"department": user["department"]}, {"_id": 1})]
    base = {"student_id": {"$in": dept_students}, "academic_year": ay}
    pending = db.od_records.count_documents({**base, "status": "pending"})
    approved = db.od_records.count_documents({**base, "status": {"$in": ["dept_approved", "hod_approved"]}})
    rejected = db.od_records.count_documents({**base, "status": "rejected"})
    total = db.od_records.count_documents(base)
    return jsonify(pending=pending, approved=approved,
                   rejected=rejected, total=total), 200
