from datetime import datetime

from flask import render_template, request
from flask_login import current_user
from flask_security import roles_required
from sqlalchemy import or_

from app.extensions import db
from app.forms import ActionForm
from app.models import Booking, Course, Exam, ExaminerProfile, Slot, User
from app.utils.clock import app_now


def register_student_examination_routes(app):
    @app.get("/student/examinations")
    @roles_required("student")
    def student_examinations():
        query = request.args.get("q", "").strip()
        exam_type = request.args.get("exam_type", "").strip()
        course_id = request.args.get("course_id", type=int)
        allowed_types = ("Viva", "Practical", "Project Demo", "Assessment")

        statement = (
            db.select(Exam)
            .join(Exam.course)
            .where(
                Course.status == "Active",
                Exam.status.in_(("Slot Creation", "Booking Open")),
            )
        )
        if query:
            pattern = f"%{query}%"
            statement = statement.where(
                or_(
                    Exam.name.ilike(pattern),
                    Exam.description.ilike(pattern),
                    Course.code.ilike(pattern),
                    Course.name.ilike(pattern),
                )
            )
        if exam_type in allowed_types:
            statement = statement.where(Exam.exam_type == exam_type)
        else:
            exam_type = ""
        if course_id is not None:
            statement = statement.where(Course.id == course_id)

        examinations = db.session.scalars(
            statement.order_by(Course.code, Exam.name, Exam.id)
        ).all()
        courses = db.session.scalars(
            db.select(Course)
            .where(Course.status == "Active")
            .order_by(Course.code)
        ).all()
        return render_template(
            "student/examinations.html",
            examinations=examinations,
            courses=courses,
            query=query,
            exam_type=exam_type,
            course_id=course_id,
            exam_types=allowed_types,
        )

    @app.get("/student/examinations/<int:exam_id>")
    @roles_required("student")
    def student_examination_detail(exam_id):
        exam = db.session.get(Exam, exam_id)
        if exam is None or exam.course.status != "Active":
            return render_template("404.html"), 404

        now = app_now()
        student = current_user.student_profile
        current_booking = None
        if student is not None:
            current_booking = db.session.scalar(
                db.select(Booking).where(
                    Booking.student_id == student.id,
                    Booking.exam_id == exam.id,
                    Booking.status.in_(("Booked", "Completed")),
                )
            )
        if exam.status not in ("Slot Creation", "Booking Open") and current_booking is None:
            return render_template("404.html"), 404

        booking_window_open = (
            exam.status == "Booking Open"
            and exam.slot_booking_start <= now <= exam.slot_booking_end
        )
        can_cancel_booking = (
            current_booking is not None
            and current_booking.status == "Booked"
            and now < exam.slot_booking_end
        )
        available_slots = []
        if booking_window_open and current_booking is None:
            active_booking_exists = db.select(Booking.id).where(
                Booking.slot_id == Slot.id,
                Booking.status.in_(("Booked", "Completed")),
            ).exists()
            possible_slots = db.session.scalars(
                db.select(Slot)
                .join(Slot.examiner)
                .join(ExaminerProfile.user)
                .join(Slot.time_slot)
                .where(
                    Slot.exam_id == exam.id,
                    Slot.status == "Available",
                    ExaminerProfile.status == "Approved",
                    User.active.is_(True),
                    ~active_booking_exists,
                )
                .order_by(Slot.time_slot_id, Slot.examiner_id)
            ).all()
            available_slots = [
                slot
                for slot in possible_slots
                if datetime.combine(slot.time_slot.date, slot.time_slot.start_time) >= now
            ]

        return render_template(
            "student/examination_detail.html",
            exam=exam,
            available_slots=available_slots,
            booking_window_open=booking_window_open,
            current_booking=current_booking,
            can_cancel_booking=can_cancel_booking,
            action_form=ActionForm(),
        )
