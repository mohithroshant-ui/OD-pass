"""
PassProof – Smart OD Management System
Main application entry point.
"""
import os
from flask import Flask, jsonify, render_template, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from pymongo import MongoClient
from datetime import datetime

import config

# ── Blueprint imports ────────────────────────────────────
from routes.auth import auth_bp
from routes.admin import admin_bp
from routes.hod import hod_bp
from routes.dept_head import dept_head_bp
from routes.event_head import event_head_bp
from routes.faculty import faculty_bp
from routes.student import student_bp

def create_app():
    app = Flask(__name__, static_folder="static", template_folder="templates")

    # ── Config ───────────────────────────────────────────
    app.config["SECRET_KEY"] = config.JWT_SECRET_KEY
    app.config["JWT_SECRET_KEY"] = config.JWT_SECRET_KEY
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = config.JWT_ACCESS_TOKEN_EXPIRES
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024   # 16 MB global

    # ── MongoDB ──────────────────────────────────────────
    client = MongoClient(config.MONGO_URI)
    db = client[config.DB_NAME]
    app.config["db"] = db

    # ── JWT ──────────────────────────────────────────────
    jwt = JWTManager(app)

    @jwt.token_in_blocklist_loader
    def check_blocklist(jwt_header, jwt_payload):
        jti = jwt_payload["jti"]
        return db.token_blocklist.find_one({"jti": jti}) is not None

    # ── CORS ─────────────────────────────────────────────
    CORS(app)

    # ── Ensure upload dirs ───────────────────────────────
    os.makedirs(config.OD_DOCUMENT_FOLDER, exist_ok=True)
    os.makedirs(config.HOD_LETTER_FOLDER, exist_ok=True)

    # ── Register Blueprints ──────────────────────────────
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")
    app.register_blueprint(hod_bp, url_prefix="/api/hod")
    app.register_blueprint(dept_head_bp, url_prefix="/api/dept-head")
    app.register_blueprint(event_head_bp, url_prefix="/api/event-head")
    app.register_blueprint(faculty_bp, url_prefix="/api/faculty")
    app.register_blueprint(student_bp, url_prefix="/api/student")

    # ── Notification API (inline) ────────────────────────
    from flask_jwt_extended import jwt_required, get_jwt_identity
    from bson import ObjectId

    @app.route("/api/notifications", methods=["GET"])
    @jwt_required()
    def get_notifications():
        uid = get_jwt_identity()
        notifs = list(db.notifications.find(
            {"user_id": ObjectId(uid), "is_read": False}
        ).sort("created_at", -1).limit(10))
        for n in notifs:
            n["_id"] = str(n["_id"])
            n["user_id"] = str(n["user_id"])
            n["created_at"] = n["created_at"].isoformat() if isinstance(n.get("created_at"), datetime) else ""
        return jsonify(notifications=notifs), 200

    @app.route("/api/notifications/all", methods=["GET"])
    @jwt_required()
    def all_notifications():
        uid = get_jwt_identity()
        page = int(request.args.get("page", 1)) if hasattr(request, 'args') else 1
        from flask import request as req
        page = int(req.args.get("page", 1))
        notifs = list(db.notifications.find({"user_id": ObjectId(uid)})
                      .sort("created_at", -1).skip((page-1)*20).limit(20))
        for n in notifs:
            n["_id"] = str(n["_id"])
            n["user_id"] = str(n["user_id"])
            n["created_at"] = n["created_at"].isoformat() if isinstance(n.get("created_at"), datetime) else ""
        total = db.notifications.count_documents({"user_id": ObjectId(uid)})
        return jsonify(notifications=notifs, total=total), 200

    @app.route("/api/notifications/mark-read", methods=["POST"])
    @jwt_required()
    def mark_read():
        uid = get_jwt_identity()
        db.notifications.update_many(
            {"user_id": ObjectId(uid), "is_read": False},
            {"$set": {"is_read": True}}
        )
        return jsonify(msg="All marked as read"), 200

    # ── Serve uploaded files ─────────────────────────────
    @app.route("/uploads/<path:filename>")
    def uploaded_file(filename):
        return send_from_directory(config.UPLOAD_FOLDER, filename)

    # ── Page routes ──────────────────────────────────────
    @app.route("/")
    def index():
        return render_template("login.html")

    @app.route("/login")
    def login_page():
        return render_template("login.html")

    @app.route("/change-password")
    def change_password_page():
        return render_template("change_password.html")

    @app.route("/admin/dashboard")
    def admin_dashboard():
        return render_template("admin/dashboard.html")

    @app.route("/hod/dashboard")
    def hod_dashboard():
        return render_template("hod/dashboard.html")

    @app.route("/hod/analytics")
    def hod_analytics():
        return render_template("hod/analytics.html")

    @app.route("/hod/audit-log")
    def hod_audit():
        return render_template("hod/audit_log.html")

    @app.route("/hod/export")
    def hod_export():
        return render_template("hod/export.html")

    @app.route("/dept-head/dashboard")
    def dept_head_dashboard():
        return render_template("dept_head/dashboard.html")

    @app.route("/event-head/dashboard")
    def event_head_dashboard():
        return render_template("event_head/dashboard.html")

    @app.route("/event-head/manage-students/<eid>")
    def manage_students(eid):
        return render_template("event_head/manage_students.html", event_id=eid)

    @app.route("/faculty/dashboard")
    def faculty_dashboard():
        return render_template("faculty/dashboard.html")

    @app.route("/student/dashboard")
    def student_dashboard():
        return render_template("student/dashboard.html")

    # ── Error Handlers ───────────────────────────────────
    @app.errorhandler(404)
    def not_found(e):
        return jsonify(msg="Not found"), 404

    @app.errorhandler(401)
    def unauthorized(e):
        return jsonify(msg="Unauthorized"), 401

    @app.errorhandler(403)
    def forbidden(e):
        return jsonify(msg="Forbidden"), 403

    @app.errorhandler(500)
    def server_error(e):
        return jsonify(msg="Internal server error"), 500

    # ── Seed admin on first run ──────────────────────────
    with app.app_context():
        if db.users.count_documents({"role": "admin"}) == 0:
            from models.user import create_user_doc
            admin_doc = create_user_doc(
                name="Admin",
                email="admin@passproof.com",
                password="admin123",
                role="admin",
                department="Administration",
            )
            admin_doc["is_first_login"] = False
            db.users.insert_one(admin_doc)
            print("[OK] Default admin created: admin@passproof.com / admin123")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
