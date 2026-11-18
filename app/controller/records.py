from flask import render_template, request
from flask_security import roles_required
from sqlalchemy import func, or_

from app.extensions import db
from app.models import Booking, BookingHistory, Exam, ExaminerProfile, StudentProfile, User


def register_records_routes(app):
    @app.get("/admin/search")
    @roles_required("admin")
    def search_admin_records():
        query = request.args.get("q", "").strip()
        students = []
        examiners = []
        examinations = []
        bookings = []
        if query:
            pattern = f"%{query}%"
            students_stmt = (
                db.select(StudentProfile)
                .join(StudentProfile.user)
                .where(
                    or_(
                        User.name.ilike(pattern),
                        User.email.ilike(pattern),
                        StudentProfile.student_number.ilike(pattern),
                    )
                )
            )
            examiners_stmt = (
                db.select(ExaminerProfile)
                .join(ExaminerProfile.user)
                .where(or_(User.name.ilike(pattern), User.email.ilike(pattern)))
            )
            examinations_stmt = db.select(Exam).where(
                or_(Exam.name.ilike(pattern), Exam.exam_type.ilike(pattern))
            )
            bookings_stmt = (
                db.select(Booking)
                .join(Booking.student)
                .join(StudentProfile.user)
                .join(Booking.exam)
                .where(
                    or_(
                        User.name.ilike(pattern),
                        User.email.ilike(pattern),
                        Exam.name.ilike(pattern),
                    )
                )
            )
            if query.isdigit():
                record_id = int(query)
                students_stmt = db.select(StudentProfile).join(StudentProfile.user).where(
                    or_(
                        User.name.ilike(pattern),
                        User.email.ilike(pattern),
                        StudentProfile.student_number.ilike(pattern),
                        StudentProfile.id == record_id,
                        User.id == record_id,
                    )
                )
                examiners_stmt = db.select(ExaminerProfile).join(ExaminerProfile.user).where(
                    or_(
                        User.name.ilike(pattern),
                        User.email.ilike(pattern),
                        ExaminerProfile.id == record_id,
                        User.id == record_id,
                    )
                )
                examinations_stmt = db.select(Exam).where(
                    or_(Exam.name.ilike(pattern), Exam.exam_type.ilike(pattern), Exam.id == record_id)
                )
                bookings_stmt = (
                    db.select(Booking)
                    .join(Booking.student)
                    .join(StudentProfile.user)
                    .join(Booking.exam)
                    .where(
                        or_(
                            User.name.ilike(pattern),
                            User.email.ilike(pattern),
                            Exam.name.ilike(pattern),
                            Booking.id == record_id,
                        )
                    )
                )
            students = db.session.scalars(students_stmt.order_by(User.name)).all()
            examiners = db.session.scalars(examiners_stmt.order_by(User.name)).all()
            examinations = db.session.scalars(examinations_stmt.order_by(Exam.id)).all()
            bookings = db.session.scalars(bookings_stmt.order_by(Booking.id)).all()
        return render_template(
            "admin/search.html",
            query=query,
            students=students,
            examiners=examiners,
            examinations=examinations,
            bookings=bookings,
        )

    @app.get("/admin/history")
    @roles_required("admin")
    def admin_history():
        examinations = db.session.scalars(
            db.select(Exam).order_by(Exam.created_at.desc(), Exam.id.desc())
        ).all()
        bookings = db.session.scalars(
            db.select(Booking).order_by(Booking.booking_date.desc(), Booking.id.desc())
        ).all()
        histories = db.session.scalars(
            db.select(BookingHistory).order_by(
                BookingHistory.timestamp.desc(), BookingHistory.id.desc()
            )
        ).all()
        return render_template(
            "admin/history.html",
            examinations=examinations,
            bookings=bookings,
            histories=histories,
        )
