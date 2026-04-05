"""
Student routes – my OD, individual OD, reapply, pass download.
"""
import os
from flask import Blueprint, request, jsonify, current_app, send_file
from bson import ObjectId
from datetime import datetime
import io
from middleware.auth_middleware import student_required
from middleware.conflict_check import check_conflict
from models.od_record import create_od_record_doc
from utils.audit_logger import log_action
from utils.notification_helper import send_notification
from utils.pdf_generator import generate_od_pass_pdf
from config import (get_current_academic_year, ALLOWED_DOCUMENT_EXTENSIONS,
                    MAX_DOCUMENT_SIZE, OD_DOCUMENT_FOLDER)

student_bp = Blueprint("student", __name__)

def _db():
    return current_app.config["db"]

def _get_student(db, user):
    return db.students.find_one({"user_id": user["_id"]})

@student_bp.route("/my-od", methods=["GET"])
@student_required
def my_od(**kwargs):
    db = _db()
    user = kwargs["current_user"]
    student = _get_student(db, user)
    if not student:
        return jsonify(msg="Student profile not found"), 404
    ay = request.args.get("academic_year", get_current_academic_year())
    status = request.args.get("status")
    query = {"student_id": student["_id"], "academic_year": ay}
    if status:
        query["status"] = status
    records = list(db.od_records.find(query).sort("created_at", -1))
    out = []
    for r in records:
        event_name = ""
        if r.get("event_id"):
            ev = db.events.find_one({"_id": r["event_id"]})
            event_name = ev["event_name"] if ev else ""
        od_pass = db.od_passes.find_one({"od_record_id": r["_id"]})
        out.append({
            "_id": str(r["_id"]), "od_type": r.get("od_type", ""),
            "event_name": event_name, "reason": r.get("reason", ""),
            "od_date": r["od_date"].strftime("%Y-%m-%d") if isinstance(r.get("od_date"), datetime) else "",
            "start_time": r.get("start_time", ""), "end_time": r.get("end_time", ""),
            "status": r["status"], "reapply_count": r.get("reapply_count", 0),
            "dept_rejection_reason": r.get("dept_rejection_reason", ""),
            "hod_rejection_reason": r.get("hod_rejection_reason", ""),
            "pass_id": od_pass["pass_id"] if od_pass else None,
            "created_at": r["created_at"].isoformat() if isinstance(r.get("created_at"), datetime) else "",
        })
    return jsonify(records=out, student={
        "name": student["name"], "roll_no": student["roll_no"],
        "department": student.get("department", ""), "year": student.get("year", ""),
    }), 200

@student_bp.route("/individual-od", methods=["POST"])
@student_required
def apply_individual_od(**kwargs):
    db = _db()
    user = kwargs["current_user"]
    student = _get_student(db, user)
    if not student:
        return jsonify(msg="Student profile not found"), 404

    reason = request.form.get("reason", "").strip()
    od_date_str = request.form.get("od_date", "").strip()
    start_time = request.form.get("start_time", "").strip()
    end_time = request.form.get("end_time", "").strip()

    if not reason or not od_date_str or not start_time or not end_time:
        return jsonify(msg="All fields required"), 400

    try:
        od_date = datetime.strptime(od_date_str, "%Y-%m-%d")
    except ValueError:
        return jsonify(msg="Invalid date"), 400

    if od_date.date() < datetime.utcnow().date():
        return jsonify(msg="Cannot apply for past dates"), 400
    if end_time <= start_time:
        return jsonify(msg="End time must be after start time"), 400

    has_conflict, details = check_conflict(db, student["_id"], od_date)
    if has_conflict:
        return jsonify(msg="You already have an OD on this date", conflict=details), 409

    doc_path = None
    if "document" in request.files:
        file = request.files["document"]
        if file.filename:
            ext = file.filename.rsplit(".", 1)[-1].lower()
            if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
                return jsonify(msg=f"Only {', '.join(ALLOWED_DOCUMENT_EXTENSIONS)} allowed"), 400
            file.seek(0, 2)
            if file.tell() > MAX_DOCUMENT_SIZE:
                return jsonify(msg="Max 5 MB"), 400
            file.seek(0)
            os.makedirs(OD_DOCUMENT_FOLDER, exist_ok=True)
            fname = f"doc_{student['roll_no']}_{int(datetime.utcnow().timestamp())}.{ext}"
            file.save(os.path.join(OD_DOCUMENT_FOLDER, fname))
            doc_path = fname

    od = create_od_record_doc(od_type="individual", student_id=str(student["_id"]),
                              od_date=od_date, start_time=start_time, end_time=end_time,
                              reason=reason, supporting_document=doc_path)
    result = db.od_records.insert_one(od)

    dept_head = db.users.find_one({"role": "dept_head", "department": student.get("department", "")})
    if dept_head:
        send_notification(db, dept_head["_id"],
                          f"New individual OD from {student['name']} ({student['roll_no']})",
                          "/dept-head/dashboard", "submission")

    log_action(db, user["_id"], "student", "apply_individual_od",
               "od_records", result.inserted_id, f"Applied for {od_date_str}")

    return jsonify(msg="OD submitted", od_id=str(result.inserted_id)), 201

@student_bp.route("/individual-od/reapply/<rid>", methods=["POST"])
@student_required
def reapply(rid, **kwargs):
    db = _db()
    user = kwargs["current_user"]
    student = _get_student(db, user)
    if not student:
        return jsonify(msg="Student profile not found"), 404
    original = db.od_records.find_one({"_id": ObjectId(rid), "student_id": student["_id"]})
    if not original:
        return jsonify(msg="OD not found"), 404
    if original["status"] != "rejected":
        return jsonify(msg="Can only reapply rejected OD"), 400
    if original.get("reapply_count", 0) >= 2:
        return jsonify(msg="Max 2 reapply attempts. Please contact HOD."), 400

    data = request.get_json(silent=True) or {}
    reason = data.get("reason", original.get("reason", ""))

    new_od = create_od_record_doc(od_type="individual", student_id=str(student["_id"]),
                                  od_date=original["od_date"], start_time=original["start_time"],
                                  end_time=original["end_time"], reason=reason,
                                  supporting_document=original.get("supporting_document"))
    new_od["reapply_count"] = original.get("reapply_count", 0) + 1
    result = db.od_records.insert_one(new_od)

    db.od_records.update_one({"_id": ObjectId(rid)}, {"$inc": {"reapply_count": 1}})

    dept_head = db.users.find_one({"role": "dept_head", "department": student.get("department", "")})
    if dept_head:
        send_notification(db, dept_head["_id"],
                          f"OD re-applied by {student['name']} ({student['roll_no']})",
                          "/dept-head/dashboard", "submission")

    log_action(db, user["_id"], "student", "reapply_od", "od_records", result.inserted_id, "Reapplied")
    return jsonify(msg="OD reapplied", od_id=str(result.inserted_id)), 201

@student_bp.route("/od-status/<rid>", methods=["GET"])
@student_required
def od_status(rid, **kwargs):
    db = _db()
    rec = db.od_records.find_one({"_id": ObjectId(rid)})
    if not rec:
        return jsonify(msg="Not found"), 404
    timeline = [{"step": "Submitted", "done": True, "date": rec["created_at"].isoformat() if isinstance(rec.get("created_at"), datetime) else ""}]
    if rec["status"] in ("dept_approved", "hod_approved"):
        timeline.append({"step": "Dept Head Approved", "done": True, "date": rec["dept_approved_at"].isoformat() if isinstance(rec.get("dept_approved_at"), datetime) else ""})
    elif rec["status"] == "rejected" and rec.get("dept_rejection_reason"):
        timeline.append({"step": "Dept Head Rejected", "done": True, "date": "", "reason": rec["dept_rejection_reason"]})
    else:
        timeline.append({"step": "Dept Head Review", "done": False, "date": ""})
    if rec["status"] == "hod_approved":
        timeline.append({"step": "HOD Approved", "done": True, "date": rec["hod_approved_at"].isoformat() if isinstance(rec.get("hod_approved_at"), datetime) else ""})
        timeline.append({"step": "Pass Generated", "done": True, "date": ""})
    elif rec["status"] == "rejected" and rec.get("hod_rejection_reason"):
        timeline.append({"step": "HOD Rejected", "done": True, "date": "", "reason": rec["hod_rejection_reason"]})
    else:
        timeline.append({"step": "HOD Review", "done": False, "date": ""})
        timeline.append({"step": "Pass Generation", "done": False, "date": ""})
    return jsonify(timeline=timeline), 200

@student_bp.route("/od-pass/<rid>", methods=["GET"])
@student_required
def od_pass_details(rid, **kwargs):
    db = _db()
    od_pass = db.od_passes.find_one({"od_record_id": ObjectId(rid)})
    if not od_pass:
        od_pass = db.od_passes.find_one({"_id": ObjectId(rid)})
    if not od_pass:
        return jsonify(msg="Pass not found"), 404
    student = db.students.find_one({"_id": od_pass["student_id"]})
    return jsonify(pass_data={
        "pass_id": od_pass["pass_id"], "student_name": student["name"] if student else "",
        "roll_no": student["roll_no"] if student else "",
        "department": student.get("department", "") if student else "",
        "year": student.get("year", "") if student else "",
        "od_type": od_pass.get("od_type", ""), "event_name": od_pass.get("event_name", ""),
        "reason": od_pass.get("reason", ""),
        "od_date": od_pass["od_date"].strftime("%Y-%m-%d") if isinstance(od_pass.get("od_date"), datetime) else "",
        "start_time": od_pass.get("start_time", ""), "end_time": od_pass.get("end_time", ""),
        "hod_name": od_pass.get("hod_name", ""),
        "approved_at": od_pass["approved_at"].isoformat() if isinstance(od_pass.get("approved_at"), datetime) else "",
        "is_valid": od_pass.get("is_valid", True),
    }), 200

@student_bp.route("/od-pass/<rid>/download", methods=["GET"])
@student_required
def download_pass(rid, **kwargs):
    db = _db()
    od_pass = db.od_passes.find_one({"od_record_id": ObjectId(rid)})
    if not od_pass:
        od_pass = db.od_passes.find_one({"_id": ObjectId(rid)})
    if not od_pass:
        return jsonify(msg="Pass not found"), 404
    student = db.students.find_one({"_id": od_pass["student_id"]})
    pdf_data = {
        "pass_id": od_pass["pass_id"], "student_name": student["name"] if student else "",
        "roll_no": student["roll_no"] if student else "",
        "department": student.get("department", "") if student else "",
        "year": student.get("year", "") if student else "",
        "od_type": od_pass.get("od_type", ""), "event_name": od_pass.get("event_name", ""),
        "reason": od_pass.get("reason", ""),
        "od_date": od_pass["od_date"].strftime("%Y-%m-%d") if isinstance(od_pass.get("od_date"), datetime) else "",
        "start_time": od_pass.get("start_time", ""), "end_time": od_pass.get("end_time", ""),
        "hod_name": od_pass.get("hod_name", ""),
        "approved_at": od_pass["approved_at"].strftime("%Y-%m-%d %H:%M") if isinstance(od_pass.get("approved_at"), datetime) else "",
    }
    pdf_bytes = generate_od_pass_pdf(pdf_data)
    return send_file(io.BytesIO(pdf_bytes), mimetype="application/pdf",
                     as_attachment=True, download_name=f"{od_pass['pass_id']}.pdf")
