from flask import flash, redirect, render_template, url_for
from flask_login import current_user
from flask_security import roles_required

from app.extensions import db
from app.models import Booking, Slot


def register_examiner_booking_routes(app):
    @app.get("/examiner/bookings")
    @roles_required("examiner")
    def examiner_bookings():
        examiner = current_user.examiner_profile
        if examiner is None or examiner.status != "Approved" or not current_user.active:
            flash("Your examiner account is awaiting admin approval.", "warning")
            return redirect(url_for("home"))

        bookings = db.session.scalars(
            db.select(Booking)
            .join(Booking.slot)
            .where(
                Slot.examiner_id == examiner.id,
                Booking.status.in_(("Booked", "Completed")),
            )
            .order_by(Booking.booking_date.desc(), Booking.id.desc())
        ).all()
        return render_template("examiner/bookings.html", bookings=bookings)
