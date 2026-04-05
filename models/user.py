"""
User model helpers
"""
from datetime import datetime
from bson import ObjectId
import bcrypt


def create_user_doc(name, email, password, role, department,
                    staff_id=None, roll_no=None, created_by=None,
                    academic_year=None):
    """Return a dict ready for insertion into the users collection."""
    hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())
    return {
        "name": name,
        "email": email,
        "password": hashed,
        "role": role,
        "department": department,
        "staff_id": staff_id,
        "roll_no": roll_no,
        "is_active": True,
        "is_first_login": True,
        "academic_year": academic_year or "",
        "created_at": datetime.utcnow(),
        "created_by": ObjectId(created_by) if created_by else None,
    }


def verify_password(plain, hashed):
    if isinstance(hashed, str):
        hashed = hashed.encode("utf-8")
    return bcrypt.checkpw(plain.encode("utf-8"), hashed)


def hash_password(plain):
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt())
