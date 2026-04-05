"""
Notification helper.
"""
from datetime import datetime
from bson import ObjectId


def send_notification(db, user_id, message, action_url="",
                      notification_type="info"):
    """Create a notification document for a user."""
    db.notifications.insert_one({
        "user_id": ObjectId(user_id),
        "message": message,
        "action_url": action_url,
        "is_read": False,
        "notification_type": notification_type,
        "created_at": datetime.utcnow(),
    })
