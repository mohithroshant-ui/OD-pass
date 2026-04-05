"""
HOD routes – final approval, analytics, audit log, export.
"""
import io, os
from flask import Blueprint, request, jsonify, current_app, send_file
from bson import ObjectId
from datetime import datetime, timedelta
from middleware.auth_middleware import hod_required
from middleware.conflict_check import check_conflict
from utils.audit_logger import log_action
from utils.notification_helper import send_notification
from utils.pass_generator import generate_pass_id
from utils.pdf_generator import generate_od_pass_pdf
from models.od_pass import create_od_pass_doc
from config import (get_current_academic_year, ALLOWED_LETTER_EXTENSIONS,
                    MAX_LETTER_SIZE, HOD_LETTER_FOLDER)

hod_bp = Blueprint("hod", __name__)


def _db():
    return current_app.config["db"]


def _enrich(db, rec):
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
        rec["department"] = ""

    if rec.get("event_id"):
        event = db.events.find_one({"_id": rec["event_id"]})
        rec["event_name"] = event["event_name"] if event else ""
    else:
        rec["event_name"] = ""

    if rec.get("dept_head_id"):
        dh = db.users.find_one({"_id": rec["dept_head_id"]})
        rec["dept_head_name"] = dh["name"] if dh else ""
        rec["dept_head_id"] = str(rec["dept_head_id"])

    # Check conflicts
    if rec.get("student_id") and rec.get("od_date"):
        sid = rec["student_id"] if isinstance(rec["student_id"], ObjectId) else ObjectId(rec["student_id"])
        has_conflict, conflict_details = check_conflict(
            db, sid, rec["od_date"], exclude_id=rec["_id"])
        rec["has_conflict"] = has_conflict
        rec["conflict_details"] = conflict_details
    else:
        rec["has_conflict"] = False
        rec["conflict_details"] = []

    rec["student_id"] = str(rec.get("student_id", ""))
    rec["event_id"] = str(rec["event_id"]) if rec.get("event_id") else None
    rec["od_date"] = rec["od_date"].strftime("%Y-%m-%d") if isinstance(rec.get("od_date"), datetime) else str(rec.get("od_date", ""))
    rec["created_at"] = rec["created_at"].isoformat() if isinstance(rec.get("created_at"), datetime) else ""
    for k in ("hod_id",):
        if rec.get(k):
            rec[k] = str(rec[k])
    if isinstance(rec.get("dept_approved_at"), datetime):
        rec["dept_approved_at"] = rec["dept_approved_at"].isoformat()
    if isinstance(rec.get("hod_approved_at"), datetime):
        rec["hod_approved_at"] = rec["hod_approved_at"].isoformat()
    return rec


# ── Pending ────────────────────────────────────────────
@hod_bp.route("/pending", methods=["GET"])
@hod_required
def pending(**kwargs):
    db = _db()
    ay = request.args.get("academic_year", get_current_academic_year())
    recs = list(db.od_records.find({"status": "dept_approved", "academic_year": ay})
                .sort("dept_approved_at", -1))
    out = [_enrich(db, r) for r in recs]
    return jsonify(records=out), 200


# ── Approve single ─────────────────────────────────────
@hod_bp.route("/approve/<rid>", methods=["POST"])
@hod_required
def approve(rid, **kwargs):
    db = _db()
    user = kwargs["current_user"]
    rec = db.od_records.find_one({"_id": ObjectId(rid)})
    if not rec:
        return jsonify(msg="OD record not found"), 404
    if rec["status"] != "dept_approved":
        return jsonify(msg="OD must be dept-approved first"), 400

    now = datetime.utcnow()
    db.od_records.update_one(
        {"_id": ObjectId(rid)},
        {"$set": {
            "status": "hod_approved",
            "hod_id": user["_id"],
            "hod_approved_at": now,
        }}
    )

    # Generate pass
    student = db.students.find_one({"_id": rec["student_id"]})
    dept = student["department"] if student else "GEN"
    year_num = now.year
    pass_id = generate_pass_id(db, dept, year_num)

    event_name = None
    reason = rec.get("reason")
    if rec.get("event_id"):
        event = db.events.find_one({"_id": rec["event_id"]})
        event_name = event["event_name"] if event else None

    pass_doc = create_od_pass_doc(
        pass_id=pass_id,
        student_id=rec["student_id"],
        od_record_id=rec["_id"],
        od_type=rec["od_type"],
        od_date=rec["od_date"],
        start_time=rec["start_time"],
        end_time=rec["end_time"],
        hod_name=user["name"],
        hod_letter_path=rec.get("hod_letter_path"),
        event_name=event_name,
        reason=reason,
        academic_year=rec.get("academic_year", ""),
    )
    db.od_passes.insert_one(pass_doc)

    # Notify student
    if student:
        send_notification(db, student["user_id"],
                          f"Your OD has been approved! Pass ID: {pass_id}",
                          "/student/dashboard", "pass_generated")

    log_action(db, user["_id"], user["role"], "hod_approve",
               "od_records", ObjectId(rid),
               f"HOD approved – pass {pass_id}")

    return jsonify(msg="OD approved, pass generated", pass_id=pass_id), 200


# ── Bulk Approve ────────────────────────────────────────
@hod_bp.route("/approve/bulk", methods=["POST"])
@hod_required
def bulk_approve(**kwargs):
    data = request.get_json(silent=True) or {}
    ids = data.get("ids", [])
    if not ids:
        return jsonify(msg="No IDs provided"), 400
    db = _db()
    user = kwargs["current_user"]
    count = 0
    passes = []
    for rid in ids:
        rec = db.od_records.find_one({"_id": ObjectId(rid), "status": "dept_approved"})
        if not rec:
            continue
        now = datetime.utcnow()
        db.od_records.update_one(
            {"_id": ObjectId(rid)},
            {"$set": {"status": "hod_approved", "hod_id": user["_id"],
                      "hod_approved_at": now}}
        )
        student = db.students.find_one({"_id": rec["student_id"]})
        dept = student["department"] if student else "GEN"
        pass_id = generate_pass_id(db, dept, now.year)
        event_name = None
        if rec.get("event_id"):
            event = db.events.find_one({"_id": rec["event_id"]})
            event_name = event["event_name"] if event else None
        pass_doc = create_od_pass_doc(
            pass_id=pass_id, student_id=rec["student_id"],
            od_record_id=rec["_id"], od_type=rec["od_type"],
            od_date=rec["od_date"], start_time=rec["start_time"],
            end_time=rec["end_time"], hod_name=user["name"],
            event_name=event_name, reason=rec.get("reason"),
            academic_year=rec.get("academic_year", ""),
        )
        db.od_passes.insert_one(pass_doc)
        if student:
            send_notification(db, student["user_id"],
                              f"OD approved! Pass: {pass_id}",
                              "/student/dashboard", "pass_generated")
        passes.append(pass_id)
        count += 1

    log_action(db, user["_id"], user["role"], "bulk_hod_approve",
               "od_records", None, f"Bulk approved {count}")
    return jsonify(msg=f"Approved {count}", passes=passes), 200


# ── Reject ──────────────────────────────────────────────
@hod_bp.route("/reject/<rid>", methods=["POST"])
@hod_required
def reject(rid, **kwargs):
    data = request.get_json(silent=True) or {}
    reason = data.get("reason", "").strip()
    if not reason:
        return jsonify(msg="Rejection reason required"), 400

    db = _db()
    user = kwargs["current_user"]
    rec = db.od_records.find_one({"_id": ObjectId(rid)})
    if not rec:
        return jsonify(msg="Not found"), 404

    db.od_records.update_one(
        {"_id": ObjectId(rid)},
        {"$set": {"status": "rejected", "hod_rejection_reason": reason,
                  "hod_id": user["_id"]}}
    )

    student = db.students.find_one({"_id": rec["student_id"]})
    if student:
        send_notification(db, student["user_id"],
                          f"OD rejected by HOD: {reason}",
                          "/student/dashboard", "rejection")
    if rec.get("event_id"):
        event = db.events.find_one({"_id": rec["event_id"]})
        if event:
            send_notification(db, event["event_head_id"],
                              f"Event OD rejected by HOD: {reason}",
                              "/event-head/dashboard", "rejection")

    log_action(db, user["_id"], user["role"], "hod_reject",
               "od_records", ObjectId(rid), f"Rejected: {reason}")
    return jsonify(msg="OD rejected"), 200


# ── Upload HOD Letter ───────────────────────────────────
@hod_bp.route("/upload-letter/<rid>", methods=["POST"])
@hod_required
def upload_letter(rid, **kwargs):
    if "file" not in request.files:
        return jsonify(msg="No file"), 400
    file = request.files["file"]
    ext = file.filename.rsplit(".", 1)[-1].lower() if file.filename else ""
    if ext not in ALLOWED_LETTER_EXTENSIONS:
        return jsonify(msg="PDF only"), 400

    file.seek(0, 2)
    if file.tell() > MAX_LETTER_SIZE:
        return jsonify(msg="Max 10 MB"), 400
    file.seek(0)

    os.makedirs(HOD_LETTER_FOLDER, exist_ok=True)
    fname = f"letter_{rid}_{int(datetime.utcnow().timestamp())}.pdf"
    path = os.path.join(HOD_LETTER_FOLDER, fname)
    file.save(path)

    db = _db()
    db.od_records.update_one({"_id": ObjectId(rid)},
                             {"$set": {"hod_letter_path": fname}})
    return jsonify(msg="Letter uploaded", filename=fname), 200


# ── Analytics ───────────────────────────────────────────
@hod_bp.route("/analytics", methods=["GET"])
@hod_required
def analytics(**kwargs):
    db = _db()
    ay = request.args.get("academic_year", get_current_academic_year())

    # OD per department
    pipeline_dept = [
        {"$match": {"academic_year": ay}},
        {"$lookup": {"from": "students", "localField": "student_id",
                     "foreignField": "_id", "as": "student"}},
        {"$unwind": "$student"},
        {"$group": {"_id": "$student.department", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
    ]
    dept_data = list(db.od_records.aggregate(pipeline_dept))

    # Event vs Individual ratio
    event_count = db.od_records.count_documents({"academic_year": ay, "od_type": "event"})
    indiv_count = db.od_records.count_documents({"academic_year": ay, "od_type": "individual"})

    # 6-month trend
    now = datetime.utcnow()
    months = []
    for i in range(5, -1, -1):
        d = now - timedelta(days=30 * i)
        start = datetime(d.year, d.month, 1)
        if d.month == 12:
            end = datetime(d.year + 1, 1, 1)
        else:
            end = datetime(d.year, d.month + 1, 1)
        cnt = db.od_records.count_documents({
            "academic_year": ay,
            "created_at": {"$gte": start, "$lt": end}
        })
        months.append({"month": start.strftime("%b %Y"), "count": cnt})

    # Top 5 frequent OD students
    pipeline_top = [
        {"$match": {"academic_year": ay}},
        {"$group": {"_id": "$student_id", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}},
        {"$limit": 5},
    ]
    top = list(db.od_records.aggregate(pipeline_top))
    top_students = []
    for t in top:
        s = db.students.find_one({"_id": t["_id"]})
        top_students.append({
            "name": s["name"] if s else "Unknown",
            "roll_no": s["roll_no"] if s else "",
            "department": s.get("department", "") if s else "",
            "count": t["count"],
        })

    return jsonify(
        department_data=[{"department": d["_id"], "count": d["count"]} for d in dept_data],
        event_vs_individual={"event": event_count, "individual": indiv_count},
        monthly_trend=months,
        top_students=top_students,
    ), 200


# ── Audit Logs ──────────────────────────────────────────
@hod_bp.route("/audit-logs", methods=["GET"])
@hod_required
def audit_logs(**kwargs):
    db = _db()
    page = int(request.args.get("page", 1))
    per_page = 20
    query = {}

    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    role_filter = request.args.get("role")
    action_filter = request.args.get("action")

    if date_from:
        query.setdefault("timestamp", {})["$gte"] = datetime.fromisoformat(date_from)
    if date_to:
        query.setdefault("timestamp", {})["$lte"] = datetime.fromisoformat(date_to)
    if role_filter:
        query["user_role"] = role_filter
    if action_filter:
        query["action"] = {"$regex": action_filter, "$options": "i"}

    total = db.audit_logs.count_documents(query)
    logs = list(db.audit_logs.find(query)
                .sort("timestamp", -1)
                .skip((page - 1) * per_page).limit(per_page))
    for l in logs:
        l["_id"] = str(l["_id"])
        l["user_id"] = str(l.get("user_id", ""))
        l["target_id"] = str(l["target_id"]) if l.get("target_id") else None
        l["timestamp"] = l["timestamp"].isoformat() if isinstance(l.get("timestamp"), datetime) else ""
        # Get user name
        if l["user_id"]:
            u = db.users.find_one({"_id": ObjectId(l["user_id"])}, {"name": 1})
            l["user_name"] = u["name"] if u else "Unknown"
        else:
            l["user_name"] = "System"

    return jsonify(logs=logs, total=total, page=page,
                   pages=(total + per_page - 1) // per_page), 200


# ── Export ──────────────────────────────────────────────
@hod_bp.route("/export", methods=["GET"])
@hod_required
def export(**kwargs):
    db = _db()
    fmt = request.args.get("format", "excel")
    ay = request.args.get("academic_year", get_current_academic_year())
    dept = request.args.get("department")
    od_type = request.args.get("od_type")
    status = request.args.get("status")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    query = {"academic_year": ay}
    if dept:
        dept_students = [s["_id"] for s in db.students.find({"department": dept}, {"_id": 1})]
        query["student_id"] = {"$in": dept_students}
    if od_type:
        query["od_type"] = od_type
    if status:
        query["status"] = status
    if date_from:
        query.setdefault("od_date", {})["$gte"] = datetime.fromisoformat(date_from)
    if date_to:
        query.setdefault("od_date", {})["$lte"] = datetime.fromisoformat(date_to)

    records = list(db.od_records.find(query).sort("od_date", -1))

    rows = []
    for r in records:
        s = db.students.find_one({"_id": r.get("student_id")})
        event_name = ""
        if r.get("event_id"):
            ev = db.events.find_one({"_id": r["event_id"]})
            event_name = ev["event_name"] if ev else ""
        rows.append({
            "Roll No": s["roll_no"] if s else "",
            "Name": s["name"] if s else "",
            "Department": s.get("department", "") if s else "",
            "OD Type": r.get("od_type", ""),
            "Event/Reason": event_name or r.get("reason", ""),
            "Date": r["od_date"].strftime("%Y-%m-%d") if isinstance(r.get("od_date"), datetime) else "",
            "Start": r.get("start_time", ""),
            "End": r.get("end_time", ""),
            "Status": r.get("status", ""),
        })

    if fmt == "pdf":
        # Simple PDF table
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet

        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4)
        styles = getSampleStyleSheet()
        elements = [Paragraph("PassProof OD Report", styles["Title"]),
                    Spacer(1, 12)]

        if rows:
            headers = list(rows[0].keys())
            data = [headers] + [[str(r.get(h, "")) for h in headers] for r in rows]
            t = Table(data, repeatRows=1)
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0A0F1E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
            ]))
            elements.append(t)
        doc.build(elements)
        buf.seek(0)
        return send_file(buf, mimetype="application/pdf",
                         as_attachment=True, download_name="od_report.pdf")

    # Default: Excel
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "OD Records"
    if rows:
        headers = list(rows[0].keys())
        ws.append(headers)
        for r in rows:
            ws.append([r.get(h, "") for h in headers])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf,
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                     as_attachment=True, download_name="od_report.xlsx")


@hod_bp.route("/approved", methods=["GET"])
@hod_required
def approved_list(**kwargs):
    db = _db()
    ay = request.args.get("academic_year", get_current_academic_year())
    recs = list(db.od_records.find({"status": "hod_approved", "academic_year": ay})
                .sort("hod_approved_at", -1))
    return jsonify(records=[_enrich(db, r) for r in recs]), 200


@hod_bp.route("/stats", methods=["GET"])
@hod_required
def stats(**kwargs):
    db = _db()
    ay = request.args.get("academic_year", get_current_academic_year())
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0)
    pending = db.od_records.count_documents({"status": "dept_approved", "academic_year": ay})
    approved_today = db.od_records.count_documents({
        "status": "hod_approved", "hod_approved_at": {"$gte": today_start}
    })
    total_month = db.od_records.count_documents({
        "academic_year": ay,
        "created_at": {"$gte": datetime(datetime.utcnow().year, datetime.utcnow().month, 1)}
    })
    depts = len(db.students.distinct("department"))
    return jsonify(pending=pending, approved_today=approved_today,
                   total_month=total_month, departments=depts), 200
