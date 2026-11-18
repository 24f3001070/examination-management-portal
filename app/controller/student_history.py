from datetime import datetime

from flask import flash, redirect, render_template, url_for
from flask_login import current_user
from flask_security import roles_required

from app.extensions import db
from app.models import Booking, BookingHistory, Slot
from app.utils.clock import app_now


def register_student_history_routes(app):
    @app.get("/student/history")
    @roles_required("student")
    def student_history():
        student = current_user.student_profile
        if student is None:
            flash("Student profile was not found.", "error")
            return redirect(url_for("home"))

        now = app_now()
        all_bookings = db.session.scalars(
            db.select(Booking)
            .where(Booking.student_id == student.id)
            .order_by(Booking.booking_date.desc(), Booking.id.desc())
        ).all()
        historical_bookings = [
            booking
            for booking in all_bookings
            if booking.status in ("Cancelled", "Completed")
            or datetime.combine(
                booking.slot.time_slot.date,
                booking.slot.time_slot.start_time,
            ) < now
        ]
        historical_bookings.sort(
            key=lambda booking: (
                booking.slot.time_slot.date,
                booking.slot.time_slot.start_time,
                booking.id,
            ),
            reverse=True,
        )
        booking_history = db.session.scalars(
            db.select(BookingHistory)
            .join(BookingHistory.booking)
            .where(Booking.student_id == student.id)
            .order_by(BookingHistory.timestamp.desc(), BookingHistory.id.desc())
        ).all()
        slot_ids = {
            slot_id
            for history in booking_history
            for slot_id in (history.from_slot_id, history.to_slot_id)
            if slot_id is not None
        }
        history_slots = {}
        if slot_ids:
            history_slots = {
                slot.id: slot
                for slot in db.session.scalars(
                    db.select(Slot).where(Slot.id.in_(slot_ids))
                ).all()
            }

        return render_template(
            "student/history.html",
            historical_bookings=historical_bookings,
            booking_history=booking_history,
            history_slots=history_slots,
        )
