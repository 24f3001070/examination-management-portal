from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user
from flask_security import roles_required
from sqlalchemy import func

from app.controller.helpers import _has_active_bookings
from app.extensions import db
from app.forms import ActionForm
from app.models import Booking, BookingHistory, ExaminerProfile, Slot, User


def register_scheduling_routes(app):
    @app.get("/admin/slots")
    @roles_required("admin")
    def manage_slots():
        slots = db.session.scalars(
            db.select(Slot).order_by(Slot.exam_id, Slot.time_slot_id, Slot.examiner_id)
        ).all()
        booked_slot_ids = set(
            db.session.scalars(
                db.select(Booking.slot_id).where(Booking.status == "Booked")
            ).all()
        )
        completed_slot_ids = set(
            db.session.scalars(
                db.select(Booking.slot_id).where(Booking.status == "Completed")
            ).all()
        )
        displayed_status = {
            slot.id: (
                "Booked"
                if slot.id in booked_slot_ids
                else "Completed"
                if slot.id in completed_slot_ids
                else slot.status
            )
            for slot in slots
        }
        return render_template(
            "admin/slots.html",
            slots=slots,
            displayed_status=displayed_status,
            action_form=ActionForm(),
        )

    @app.post("/admin/slots/<int:slot_id>/status")
    @roles_required("admin")
    def update_slot_status(slot_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The slot update could not be validated.", "error")
            return redirect(url_for("manage_slots"))
        slot = db.session.get(Slot, slot_id)
        status = request.form.get("status")
        if slot is None or status not in ("Available", "Cancelled"):
            flash("The slot status could not be updated.", "error")
            return redirect(url_for("manage_slots"))
        if _has_active_bookings(slot.id):
            flash("A booked or completed slot cannot be changed.", "error")
            return redirect(url_for("manage_slots"))
        if status == "Available" and (
            slot.examiner.status != "Approved"
            or not slot.examiner.user.active
            or slot.exam.status not in ("Slot Creation", "Booking Open")
        ):
            flash("This slot cannot be reopened in the current examination state.", "error")
            return redirect(url_for("manage_slots"))
        slot.status = status
        db.session.commit()
        flash("Slot status updated.", "success")
        return redirect(url_for("manage_slots"))

    @app.get("/admin/bookings")
    @roles_required("admin")
    def manage_bookings():
        bookings = db.session.scalars(
            db.select(Booking).order_by(Booking.booking_date.desc(), Booking.id.desc())
        ).all()
        slots_by_booking = {}
        for booking in bookings:
            possible_slots = db.session.scalars(
                db.select(Slot)
                .join(Slot.examiner)
                .join(ExaminerProfile.user)
                .where(
                    Slot.exam_id == booking.exam_id,
                    Slot.status == "Available",
                    Slot.id != booking.slot_id,
                    ExaminerProfile.status == "Approved",
                    User.active.is_(True),
                )
                .order_by(Slot.time_slot_id, Slot.examiner_id)
            ).all()
            slots_by_booking[booking.id] = [
                slot for slot in possible_slots if not _has_active_bookings(slot.id)
            ]
        return render_template(
            "admin/bookings.html",
            bookings=bookings,
            slots_by_booking=slots_by_booking,
            action_form=ActionForm(),
        )

    @app.post("/admin/bookings/<int:booking_id>/reschedule")
    @roles_required("admin")
    def reschedule_booking(booking_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The reschedule request could not be validated.", "error")
            return redirect(url_for("manage_bookings"))

        booking = db.session.get(Booking, booking_id)
        new_slot_id = request.form.get("slot_id", type=int)
        new_slot = db.session.get(Slot, new_slot_id)
        if booking is None or booking.status != "Booked":
            flash("Only active bookings can be rescheduled.", "error")
            return redirect(url_for("manage_bookings"))
        if (
            new_slot is None
            or new_slot.exam_id != booking.exam_id
            or new_slot.status != "Available"
            or new_slot.examiner.status != "Approved"
            or not new_slot.examiner.user.active
            or _has_active_bookings(new_slot.id)
        ):
            flash("Select an available slot for the same examination.", "error")
            return redirect(url_for("manage_bookings"))

        old_slot_id = booking.slot_id
        old_slot = booking.slot
        old_slot.status = "Available"
        new_slot.status = "Booked"
        booking.slot_id = new_slot.id
        db.session.add(
            BookingHistory(
                booking=booking,
                action="Rescheduled",
                from_slot_id=old_slot_id,
                to_slot_id=new_slot.id,
                performed_by=current_user.id,
            )
        )
        db.session.commit()
        flash("Booking rescheduled and its examiner assignment updated.", "success")
        return redirect(url_for("manage_bookings"))

    @app.post("/admin/bookings/<int:booking_id>/status")
    @roles_required("admin")
    def update_booking_status(booking_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The booking update could not be validated.", "error")
            return redirect(url_for("manage_bookings"))

        booking = db.session.get(Booking, booking_id)
        status = request.form.get("status")
        if booking is None or booking.status != "Booked" or status not in ("Cancelled", "Completed"):
            flash("The booking status could not be updated.", "error")
            return redirect(url_for("manage_bookings"))

        booking.status = status
        booking.slot.status = "Completed" if status == "Completed" else "Available"
        db.session.add(
            BookingHistory(
                booking=booking,
                action=status,
                from_slot_id=booking.slot_id,
                performed_by=current_user.id,
            )
        )
        db.session.commit()
        flash("Booking status updated.", "success")
        return redirect(url_for("manage_bookings"))
