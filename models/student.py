"""
Student model helpers
"""
from datetime import datetime
from bson import ObjectId


def create_student_doc(name, roll_no, department, year, dob, user_id):
    return {
        "name": name,
        "roll_no": roll_no,
        "department": department,
        "year": year,
        "dob": dob,           # stored as DDMMYYYY string
        "user_id": ObjectId(user_id),
        "created_at": datetime.utcnow(),
    }
