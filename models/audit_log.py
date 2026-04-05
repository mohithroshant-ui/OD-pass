"""
Audit Log model helpers
"""
from datetime import datetime
from bson import ObjectId


def create_audit_log_doc(user_id, user_role, action,
                         target_collection, target_id,
                         details="", ip_address=""):
    return {
        "user_id": ObjectId(user_id),
        "user_role": user_role,
        "action": action,
        "target_collection": target_collection,
        "target_id": ObjectId(target_id) if target_id else None,
        "details": details,
        "ip_address": ip_address,
        "timestamp": datetime.utcnow(),
    }
