from datetime import datetime

from flask import flash, redirect, render_template, url_for
from flask_login import current_user
from flask_security import roles_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.forms import ActionForm
from app.models import Booking, BookingHistory, Course, Exam, Slot
from app.utils.clock import app_now


def register_student_booking_routes(app):
    @app.post("/student/slots/<int:slot_id>/book")
    @roles_required("student")
    def book_exam_slot(slot_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The booking request could not be validated.", "error")
            return redirect(url_for("student_examinations"))

        student = current_user.student_profile
        if student is None:
            flash("Student profile was not found.", "error")
            return redirect(url_for("home"))

        slot = db.session.get(Slot, slot_id)
        if slot is None:
            flash("That examination slot is unavailable.", "error")
            return redirect(url_for("student_examinations"))

        exam_id = slot.exam_id
        exam = db.session.scalar(
            db.select(Exam)
            .join(Exam.course)
            .where(
                Exam.id == exam_id,
                Course.status == "Active",
            )
        )
        now = app_now()
        if (
            exam is None
            or exam.status != "Booking Open"
            or not exam.slot_booking_start <= now <= exam.slot_booking_end
        ):
            flash("Booking for this examination is closed.", "error")
            if (
                exam is not None
                and exam.course.status == "Active"
                and exam.status in ("Slot Creation", "Booking Open")
            ):
                return redirect(url_for("student_examination_detail", exam_id=exam_id))
            return redirect(url_for("student_examinations"))
        if (
            slot.status != "Available"
            or slot.examiner.status != "Approved"
            or not slot.examiner.user.active
            or datetime.combine(slot.time_slot.date, slot.time_slot.start_time) < now
        ):
            flash("That examination slot is no longer available.", "error")
            return redirect(url_for("student_examination_detail", exam_id=exam_id))

        existing_booking = db.session.scalar(
            db.select(Booking.id).where(
                Booking.student_id == student.id,
                Booking.exam_id == exam.id,
                Booking.status.in_(("Booked", "Completed")),
            )
        )
        if existing_booking:
            flash("You already have an active booking for this examination.", "error")
            return redirect(url_for("student_examination_detail", exam_id=exam_id))

        occupied_slot = db.session.scalar(
            db.select(Booking.id).where(
                Booking.slot_id == slot.id,
                Booking.status.in_(("Booked", "Completed")),
            )
        )
        if occupied_slot:
            flash("That slot has already been booked.", "error")
            return redirect(url_for("student_examination_detail", exam_id=exam_id))

        booking = Booking(student=student, slot=slot, exam=exam, status="Booked")
        slot.status = "Booked"
        db.session.add(booking)
        try:
            db.session.flush()
            db.session.add(
                BookingHistory(
                    booking=booking,
                    action="Booked",
                    to_slot_id=slot.id,
                    performed_by=current_user.id,
                )
            )
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("The slot or examination was booked by another student just now.", "error")
            return redirect(url_for("student_examination_detail", exam_id=exam_id))

        flash("Examination slot booked.", "success")
        return redirect(url_for("student_examination_detail", exam_id=exam_id))

    @app.post("/student/bookings/<int:booking_id>/cancel")
    @roles_required("student")
    def cancel_student_booking(booking_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The cancellation request could not be validated.", "error")
            return redirect(url_for("student_examinations"))

        student = current_user.student_profile
        booking = db.session.get(Booking, booking_id)
        if student is None or booking is None or booking.student_id != student.id:
            return render_template("404.html"), 404
        if booking.status != "Booked":
            flash("Only active bookings can be cancelled.", "error")
            return redirect(url_for("student_examinations"))
        if app_now() >= booking.exam.slot_booking_end:
            flash("The cancellation deadline has passed.", "error")
            return redirect(url_for("student_examination_detail", exam_id=booking.exam_id))

        booking.status = "Cancelled"
        booking.slot.status = "Available"
        db.session.add(
            BookingHistory(
                booking=booking,
                action="Cancelled",
                from_slot_id=booking.slot_id,
                performed_by=current_user.id,
            )
        )
        exam_id = booking.exam_id
        db.session.commit()
        flash("Booking cancelled.", "success")
        return redirect(url_for("student_examinations"))
