"""
Faculty routes – OD search, class summary.
"""
from flask import Blueprint, request, jsonify, current_app
from bson import ObjectId
from datetime import datetime
from middleware.auth_middleware import faculty_required
from config import get_current_academic_year

faculty_bp = Blueprint("faculty", __name__)

def _db():
    return current_app.config["db"]

@faculty_bp.route("/search", methods=["GET"])
@faculty_required
def search_od(**kwargs):
    db = _db()
    roll_no = request.args.get("roll_no", "").strip()
    pass_id = request.args.get("pass_id", "").strip()

    if pass_id:
        od_pass = db.od_passes.find_one({"pass_id": pass_id})
        if not od_pass:
            return jsonify(msg="Pass not found"), 404
        student = db.students.find_one({"_id": od_pass["student_id"]})
        rec = db.od_records.find_one({"_id": od_pass["od_record_id"]})
        return jsonify(found=True, student={
            "name": student["name"] if student else "", "roll_no": student["roll_no"] if student else "",
            "department": student.get("department", "") if student else "", "year": student.get("year", "") if student else "",
        }, od={
            "od_type": od_pass.get("od_type", ""), "event_name": od_pass.get("event_name", ""),
            "reason": od_pass.get("reason", ""), "od_date": od_pass["od_date"].strftime("%Y-%m-%d") if isinstance(od_pass.get("od_date"), datetime) else "",
            "start_time": od_pass.get("start_time", ""), "end_time": od_pass.get("end_time", ""),
            "status": "hod_approved", "pass_id": od_pass["pass_id"],
            "hod_name": od_pass.get("hod_name", ""), "approved_at": od_pass["approved_at"].isoformat() if isinstance(od_pass.get("approved_at"), datetime) else "",
            "hod_letter_path": od_pass.get("hod_letter_path", ""),
        }), 200

    if not roll_no:
        return jsonify(msg="roll_no or pass_id required"), 400

    student = db.students.find_one({"roll_no": roll_no})
    if not student:
        return jsonify(msg="Student not found"), 404

    rec = db.od_records.find_one({"student_id": student["_id"], "status": {"$nin": ["rejected"]}}, sort=[("created_at", -1)])
    if not rec:
        return jsonify(found=True, student={
            "name": student["name"], "roll_no": student["roll_no"],
            "department": student.get("department", ""), "year": student.get("year", ""),
        }, od=None, msg="No active OD"), 200

    event_name = ""
    if rec.get("event_id"):
        ev = db.events.find_one({"_id": rec["event_id"]})
        event_name = ev["event_name"] if ev else ""

    od_pass = db.od_passes.find_one({"od_record_id": rec["_id"]})

    return jsonify(found=True, student={
        "name": student["name"], "roll_no": student["roll_no"],
        "department": student.get("department", ""), "year": student.get("year", ""),
    }, od={
        "od_type": rec.get("od_type", ""), "event_name": event_name,
        "reason": rec.get("reason", ""), "od_date": rec["od_date"].strftime("%Y-%m-%d") if isinstance(rec.get("od_date"), datetime) else "",
        "start_time": rec.get("start_time", ""), "end_time": rec.get("end_time", ""),
        "status": rec["status"], "pass_id": od_pass["pass_id"] if od_pass else "",
        "hod_name": od_pass.get("hod_name", "") if od_pass else "",
        "approved_at": od_pass["approved_at"].isoformat() if od_pass and isinstance(od_pass.get("approved_at"), datetime) else "",
        "hod_letter_path": rec.get("hod_letter_path", ""),
    }), 200

@faculty_bp.route("/class-summary", methods=["GET"])
@faculty_required
def class_summary(**kwargs):
    db = _db()
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow = today.replace(hour=23, minute=59, second=59)
    periods = [
        {"period": 1, "time": "08:00 - 08:50"},
        {"period": 2, "time": "08:50 - 09:40"},
        {"period": 3, "time": "09:50 - 10:40"},
        {"period": 4, "time": "10:40 - 11:30"},
        {"period": 5, "time": "11:40 - 12:30"},
        {"period": 6, "time": "13:30 - 14:20"},
        {"period": 7, "time": "14:20 - 15:10"},
        {"period": 8, "time": "15:20 - 16:10"},
    ]
    total_od = db.od_records.count_documents({
        "od_date": {"$gte": today, "$lte": tomorrow},
        "status": {"$in": ["dept_approved", "hod_approved"]},
    })
    for p in periods:
        p["od_count"] = total_od
    return jsonify(date=today.strftime("%Y-%m-%d"), periods=periods, total_od=total_od), 200

@faculty_bp.route("/class-summary/<int:period>", methods=["GET"])
@faculty_required
def period_detail(period, **kwargs):
    db = _db()
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    tomorrow = today.replace(hour=23, minute=59, second=59)
    records = list(db.od_records.find({
        "od_date": {"$gte": today, "$lte": tomorrow},
        "status": {"$in": ["dept_approved", "hod_approved"]},
    }))
    students = []
    for r in records:
        s = db.students.find_one({"_id": r["student_id"]})
        if s:
            students.append({"name": s["name"], "roll_no": s["roll_no"], "department": s.get("department", "")})
    return jsonify(period=period, students=students), 200
