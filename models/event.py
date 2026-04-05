"""
Event model helpers
"""
from datetime import datetime
from bson import ObjectId
from config import get_current_academic_year


def create_event_doc(event_name, description, venue, event_date,
                     start_time, end_time, event_head_id, department):
    return {
        "event_name": event_name,
        "description": description,
        "venue": venue,
        "event_date": event_date,       # datetime object
        "start_time": start_time,
        "end_time": end_time,
        "event_head_id": ObjectId(event_head_id),
        "department": department,
        "status": "draft",
        "rejection_reason": None,
        "academic_year": get_current_academic_year(),
        "created_at": datetime.utcnow(),
    }
