"""
OD Pass model helpers
"""
from datetime import datetime
from bson import ObjectId


def create_od_pass_doc(pass_id, student_id, od_record_id, od_type,
                       od_date, start_time, end_time, hod_name,
                       hod_letter_path=None, event_name=None,
                       reason=None, academic_year=""):
    return {
        "pass_id": pass_id,                         # OD-2026-CS-0045
        "student_id": ObjectId(student_id),
        "od_record_id": ObjectId(od_record_id),
        "od_type": od_type,
        "event_name": event_name,
        "reason": reason,
        "od_date": od_date,
        "start_time": start_time,
        "end_time": end_time,
        "hod_name": hod_name,
        "hod_letter_path": hod_letter_path,
        "approved_at": datetime.utcnow(),
        "is_valid": True,
        "academic_year": academic_year,
        "created_at": datetime.utcnow(),
    }
