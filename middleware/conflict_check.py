"""
OD Conflict checker.
"""
from bson import ObjectId


def check_conflict(db, student_id, od_date, exclude_id=None):
    """
    Return (has_conflict: bool, details: list[dict]).
    A conflict exists when the student already has a non-rejected OD
    on the same date.
    """
    query = {
        "student_id": ObjectId(student_id),
        "od_date": od_date,
        "status": {"$nin": ["rejected"]},
    }
    if exclude_id:
        query["_id"] = {"$ne": ObjectId(exclude_id)}

    conflicts = list(db.od_records.find(query))
    if conflicts:
        details = []
        for c in conflicts:
            details.append({
                "od_id": str(c["_id"]),
                "od_type": c.get("od_type", ""),
                "status": c.get("status", ""),
                "start_time": c.get("start_time", ""),
                "end_time": c.get("end_time", ""),
            })
        return True, details
    return False, []
