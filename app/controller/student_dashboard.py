from datetime import datetime

from flask import flash, redirect, render_template, url_for
from flask_login import current_user
from flask_security import roles_required

from app.extensions import db
from app.forms import ActionForm
from app.models import Booking
from app.utils.clock import app_now


def register_student_dashboard_routes(app):
    @app.get("/student/dashboard")
    @roles_required("student")
    def student_dashboard():
        student = current_user.student_profile
        if student is None:
            flash("Student profile was not found.", "error")
            return redirect(url_for("home"))

        now = app_now()
        bookings = db.session.scalars(
            db.select(Booking).where(
                Booking.student_id == student.id,
                Booking.status == "Booked",
            )
        ).all()
        upcoming_bookings = []
        for booking in bookings:
            slot_start = datetime.combine(
                booking.slot.time_slot.date,
                booking.slot.time_slot.start_time,
            )
            if slot_start >= now:
                upcoming_bookings.append(
                    {
                        "booking": booking,
                        "slot_start": slot_start,
                        "can_cancel": now < booking.exam.slot_booking_end,
                    }
                )
        upcoming_bookings.sort(key=lambda item: item["slot_start"])
        return render_template(
            "student/student_dashboard.html",
            upcoming_bookings=upcoming_bookings,
            action_form=ActionForm(),
        )
