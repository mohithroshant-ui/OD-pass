"""
Event Head routes – event CRUD, student management, submission.
"""
from flask import Blueprint, request, jsonify, current_app
from bson import ObjectId
from datetime import datetime
from middleware.auth_middleware import event_head_required
from middleware.conflict_check import check_conflict
from models.od_record import create_od_record_doc
from models.event import create_event_doc
from utils.audit_logger import log_action
from utils.notification_helper import send_notification
from config import get_current_academic_year

event_head_bp = Blueprint("event_head", __name__)

def _db():
    return current_app.config["db"]

@event_head_bp.route("/events", methods=["GET"])
@event_head_required
def list_events(**kwargs):
    db = _db()
    user = kwargs["current_user"]
    ay = request.args.get("academic_year", get_current_academic_year())
    status = request.args.get("status")
    query = {"event_head_id": user["_id"], "academic_year": ay}
    if status:
        query["status"] = status
    events = list(db.events.find(query).sort("created_at", -1))
    out = []
    for e in events:
        e["_id"] = str(e["_id"])
        e["event_head_id"] = str(e["event_head_id"])
        e["event_date"] = e["event_date"].strftime("%Y-%m-%d") if isinstance(e.get("event_date"), datetime) else str(e.get("event_date", ""))
        e["created_at"] = e["created_at"].isoformat() if isinstance(e.get("created_at"), datetime) else ""
        e["student_count"] = db.od_records.count_documents({"event_id": ObjectId(e["_id"]), "od_type": "event"})
        out.append(e)
    return jsonify(events=out), 200

@event_head_bp.route("/events", methods=["POST"])
@event_head_required
def create_event(**kwargs):
    data = request.get_json(silent=True) or {}
    required = ["event_name", "venue", "event_date", "start_time", "end_time"]
    for f in required:
        if not data.get(f):
            return jsonify(msg=f"'{f}' is required"), 400
    db = _db()
    user = kwargs["current_user"]
    try:
        event_date = datetime.strptime(data["event_date"], "%Y-%m-%d")
    except ValueError:
        return jsonify(msg="Invalid date format (YYYY-MM-DD)"), 400
    doc = create_event_doc(
        event_name=data["event_name"], description=data.get("description", ""),
        venue=data["venue"], event_date=event_date,
        start_time=data["start_time"], end_time=data["end_time"],
        event_head_id=str(user["_id"]), department=user.get("department", ""),
    )
    result = db.events.insert_one(doc)
    log_action(db, user["_id"], user["role"], "create_event", "events", result.inserted_id, f"Created: {data['event_name']}")
    return jsonify(msg="Event created", event_id=str(result.inserted_id)), 201

@event_head_bp.route("/events/<eid>", methods=["PUT"])
@event_head_required
def edit_event(eid, **kwargs):
    db = _db()
    event = db.events.find_one({"_id": ObjectId(eid)})
    if not event:
        return jsonify(msg="Event not found"), 404
    if event["status"] != "draft":
        return jsonify(msg="Can only edit draft events"), 400
    data = request.get_json(silent=True) or {}
    updates = {}
    for f in ("event_name", "description", "venue", "start_time", "end_time"):
        if data.get(f):
            updates[f] = data[f]
    if data.get("event_date"):
        updates["event_date"] = datetime.strptime(data["event_date"], "%Y-%m-%d")
    if updates:
        db.events.update_one({"_id": ObjectId(eid)}, {"$set": updates})
    return jsonify(msg="Event updated"), 200

@event_head_bp.route("/events/<eid>/students", methods=["POST"])
@event_head_required
def add_student(eid, **kwargs):
    db = _db()
    event = db.events.find_one({"_id": ObjectId(eid)})
    if not event:
        return jsonify(msg="Event not found"), 404
    if event["status"] not in ("draft",):
        return jsonify(msg="Cannot add students after submission"), 400
    data = request.get_json(silent=True) or {}
    roll_no = data.get("roll_no", "").strip()
    if not roll_no:
        return jsonify(msg="roll_no required"), 400
    student = db.students.find_one({"roll_no": roll_no})
    if not student:
        return jsonify(msg=f"Student '{roll_no}' not found"), 404
    has_conflict, details = check_conflict(db, student["_id"], event["event_date"])
    if has_conflict:
        return jsonify(msg="Conflict: student already has OD on this date", conflict=details), 409
    existing = db.od_records.find_one({"student_id": student["_id"], "event_id": ObjectId(eid), "od_type": "event", "status": {"$nin": ["rejected"]}})
    if existing:
        return jsonify(msg="Student already added"), 409
    doc = create_od_record_doc(od_type="event", student_id=str(student["_id"]), od_date=event["event_date"], start_time=event["start_time"], end_time=event["end_time"], event_id=str(event["_id"]))
    doc["status"] = "draft"
    db.od_records.insert_one(doc)
    return jsonify(msg="Student added", student={"name": student["name"], "roll_no": student["roll_no"], "department": student.get("department", ""), "year": student.get("year", "")}), 201

@event_head_bp.route("/events/<eid>/students/remove/<sid>", methods=["POST"])
@event_head_required
def remove_student(eid, sid, **kwargs):
    db = _db()
    event = db.events.find_one({"_id": ObjectId(eid)})
    if not event:
        return jsonify(msg="Event not found"), 404
    if event["status"] != "draft":
        return jsonify(msg="Cannot remove after submission"), 400
    db.od_records.delete_one({"event_id": ObjectId(eid), "student_id": ObjectId(sid), "od_type": "event"})
    return jsonify(msg="Student removed"), 200

@event_head_bp.route("/events/<eid>/submit", methods=["POST"])
@event_head_required
def submit_event(eid, **kwargs):
    db = _db()
    user = kwargs["current_user"]
    event = db.events.find_one({"_id": ObjectId(eid)})
    if not event:
        return jsonify(msg="Event not found"), 404
    if event["status"] not in ("draft", "rejected"):
        return jsonify(msg="Can only submit draft or rejected events"), 400
    db.events.update_one({"_id": ObjectId(eid)}, {"$set": {"status": "submitted"}})
    db.od_records.update_many({"event_id": ObjectId(eid), "od_type": "event", "status": "draft"}, {"$set": {"status": "pending"}})
    dept_head = db.users.find_one({"role": "dept_head", "department": user.get("department", "")})
    if dept_head:
        send_notification(db, dept_head["_id"], f"New event OD: {event['event_name']}", "/dept-head/dashboard", "submission")
    log_action(db, user["_id"], user["role"], "submit_event", "events", ObjectId(eid), f"Submitted: {event['event_name']}")
    return jsonify(msg="Event submitted"), 200

@event_head_bp.route("/events/<eid>/status", methods=["GET"])
@event_head_required
def event_status(eid, **kwargs):
    db = _db()
    records = list(db.od_records.find({"event_id": ObjectId(eid), "od_type": "event"}))
    out = []
    for r in records:
        s = db.students.find_one({"_id": r["student_id"]})
        out.append({"od_id": str(r["_id"]), "student_id": str(r["student_id"]), "student_name": s["name"] if s else "Unknown", "roll_no": s["roll_no"] if s else "", "department": s.get("department", "") if s else "", "year": s.get("year", "") if s else "", "status": r["status"], "dept_rejection_reason": r.get("dept_rejection_reason", ""), "hod_rejection_reason": r.get("hod_rejection_reason", "")})
    return jsonify(students=out), 200

@event_head_bp.route("/events/<eid>/resubmit", methods=["POST"])
@event_head_required
def resubmit(eid, **kwargs):
    db = _db()
    user = kwargs["current_user"]
    event = db.events.find_one({"_id": ObjectId(eid)})
    if not event:
        return jsonify(msg="Event not found"), 404
    if event["status"] != "rejected":
        return jsonify(msg="Can only resubmit rejected events"), 400
    db.events.update_one({"_id": ObjectId(eid)}, {"$set": {"status": "submitted", "rejection_reason": None}})
    db.od_records.update_many({"event_id": ObjectId(eid), "od_type": "event", "status": "rejected"}, {"$set": {"status": "pending", "dept_rejection_reason": None, "hod_rejection_reason": None}})
    dept_head = db.users.find_one({"role": "dept_head", "department": user.get("department", "")})
    if dept_head:
        send_notification(db, dept_head["_id"], f"Event re-submitted: {event['event_name']}", "/dept-head/dashboard", "submission")
    log_action(db, user["_id"], user["role"], "resubmit_event", "events", ObjectId(eid), "Resubmitted")
    return jsonify(msg="Event resubmitted"), 200
