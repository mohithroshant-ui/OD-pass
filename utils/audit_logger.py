"""
Audit logger utility.
"""
from datetime import datetime
from flask import request


def log_action(db, user_id, user_role, action,
               target_collection, target_id, details=""):
    """Insert an audit log entry."""
    db.audit_logs.insert_one({
        "user_id": user_id,
        "user_role": user_role,
        "action": action,
        "target_collection": target_collection,
        "target_id": target_id,
        "details": details,
        "ip_address": request.remote_addr if request else "",
        "timestamp": datetime.utcnow(),
    })
