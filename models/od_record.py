"""
OD Record model helpers
"""
from datetime import datetime
from bson import ObjectId
from config import get_current_academic_year


def create_od_record_doc(od_type, student_id, od_date, start_time, end_time,
                         event_id=None, reason=None, supporting_document=None):
    return {
        "od_type": od_type,                           # "event" or "individual"
        "student_id": ObjectId(student_id),
        "event_id": ObjectId(event_id) if event_id else None,
        "reason": reason,
        "od_date": od_date,                            # datetime
        "start_time": start_time,
        "end_time": end_time,
        "supporting_document": supporting_document,
        "status": "pending",
        "dept_head_id": None,
        "dept_approved_at": None,
        "dept_rejection_reason": None,
        "hod_id": None,
        "hod_approved_at": None,
        "hod_rejection_reason": None,
        "reapply_count": 0,
        "academic_year": get_current_academic_year(),
        "created_at": datetime.utcnow(),
    }
