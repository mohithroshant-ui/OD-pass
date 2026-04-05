"""
Notification model helpers
"""
from datetime import datetime
from bson import ObjectId


def create_notification_doc(user_id, message, action_url="",
                            notification_type="info"):
    return {
        "user_id": ObjectId(user_id),
        "message": message,
        "action_url": action_url,
        "is_read": False,
        "notification_type": notification_type,
        "created_at": datetime.utcnow(),
    }
