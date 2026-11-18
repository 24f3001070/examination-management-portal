from flask import render_template
from flask_security import roles_required
from sqlalchemy import func

from app.extensions import db
from app.models import Booking, Course, Exam, ExaminerProfile, Slot, StudentProfile


def register_dashboard_routes(app):
    @app.get("/admin/dashboard")
    @roles_required("admin")
    def admin_dashboard():
        counts = {
            "courses": db.session.scalar(db.select(func.count(Course.id))) or 0,
            "examinations": db.session.scalar(db.select(func.count(Exam.id))) or 0,
            "examiners": db.session.scalar(db.select(func.count(ExaminerProfile.id))) or 0,
            "students": db.session.scalar(db.select(func.count(StudentProfile.id))) or 0,
            "slots": db.session.scalar(db.select(func.count(Slot.id))) or 0,
            "bookings": db.session.scalar(db.select(func.count(Booking.id))) or 0,
        }
        return render_template("admin/admin_dashboard.html", counts=counts)
