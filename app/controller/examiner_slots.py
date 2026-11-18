from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user
from flask_security import roles_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.forms import ActionForm
from app.models import Booking, Exam, ExamSlotTime, ExaminerProfile, Slot
from app.utils.clock import app_now


def register_examiner_slot_routes(app):
    @app.get("/examiner/slots")
    @roles_required("examiner")
    def manage_examiner_slots():
        examiner = current_user.examiner_profile
        if examiner is None or examiner.status != "Approved" or not current_user.active:
            flash("Your examiner account is awaiting admin approval.", "warning")
            return redirect(url_for("home"))

        examinations = db.session.scalars(
            db.select(Exam)
            .join(Exam.examiners)
            .where(ExaminerProfile.id == examiner.id)
            .order_by(Exam.id.desc())
        ).all()
        slot_times_by_exam = {}
        slots_by_exam = {}
        for exam in examinations:
            slot_times_by_exam[exam.id] = db.session.scalars(
                db.select(ExamSlotTime)
                .where(ExamSlotTime.exam_id == exam.id)
                .order_by(ExamSlotTime.date, ExamSlotTime.start_time)
            ).all()
            slots_by_exam[exam.id] = db.session.scalars(
                db.select(Slot)
                .where(Slot.examiner_id == examiner.id, Slot.exam_id == exam.id)
                .order_by(Slot.time_slot_id)
            ).all()
        return render_template(
            "examiner/slots.html",
            examinations=examinations,
            slot_times_by_exam=slot_times_by_exam,
            slots_by_exam=slots_by_exam,
            now=app_now(),
            action_form=ActionForm(),
        )

    @app.post("/examiner/examinations/<int:exam_id>/slots")
    @roles_required("examiner")
    def create_examiner_slot(exam_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The slot request could not be validated.", "error")
            return redirect(url_for("manage_examiner_slots"))

        examiner = current_user.examiner_profile
        exam = db.session.get(Exam, exam_id)
        now = app_now()
        if examiner is None or examiner.status != "Approved" or not current_user.active:
            flash("Your examiner account is awaiting admin approval.", "warning")
            return redirect(url_for("home"))
        if exam is None or examiner not in exam.examiners:
            flash("You are not assigned to that examination.", "error")
            return redirect(url_for("manage_examiner_slots"))
        if (
            exam.status != "Slot Creation"
            or now < exam.slot_creation_start
            or now > exam.slot_creation_end
        ):
            flash("Slots can only be created during the examination's slot creation period.", "error")
            return redirect(url_for("manage_examiner_slots"))

        slot_time_id = request.form.get("slot_time_id", type=int)
        slot_time = db.session.scalar(
            db.select(ExamSlotTime).where(
                ExamSlotTime.id == slot_time_id,
                ExamSlotTime.exam_id == exam.id,
            )
        )
        if slot_time is None:
            flash("Select a valid slot time for this examination.", "error")
            return redirect(url_for("manage_examiner_slots"))

        db.session.add(
            Slot(exam=exam, examiner=examiner, time_slot=slot_time)
        )
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("You already have a slot at that time.", "error")
            return redirect(url_for("manage_examiner_slots"))
        flash("Examination slot created.", "success")
        return redirect(url_for("manage_examiner_slots"))

    @app.post("/examiner/slots/<int:slot_id>/update")
    @roles_required("examiner")
    def update_examiner_slot(slot_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The slot update could not be validated.", "error")
            return redirect(url_for("manage_examiner_slots"))

        examiner = current_user.examiner_profile
        slot = db.session.get(Slot, slot_id)
        if examiner is None or examiner.status != "Approved" or not current_user.active:
            flash("Your examiner account is awaiting admin approval.", "warning")
            return redirect(url_for("home"))
        if slot is None or slot.examiner_id != examiner.id:
            flash("Slot not found.", "error")
            return redirect(url_for("manage_examiner_slots"))
        if (
            app_now() >= slot.exam.slot_booking_start
            or slot.exam.status in ("Booking Open", "Completed")
        ):
            flash("Slots can only be changed before student booking starts.", "error")
            return redirect(url_for("manage_examiner_slots"))
        if slot.status != "Available" or db.session.scalar(
            db.select(Booking.id).where(Booking.slot_id == slot.id)
        ):
            flash("A slot with booking history cannot be changed.", "error")
            return redirect(url_for("manage_examiner_slots"))

        slot_time_id = request.form.get("slot_time_id", type=int)
        slot_time = db.session.scalar(
            db.select(ExamSlotTime).where(
                ExamSlotTime.id == slot_time_id,
                ExamSlotTime.exam_id == slot.exam_id,
            )
        )
        if slot_time is None:
            flash("Select a valid slot time for this examination.", "error")
            return redirect(url_for("manage_examiner_slots"))

        slot.time_slot = slot_time
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("You already have a slot at that time.", "error")
            return redirect(url_for("manage_examiner_slots"))
        flash("Examination slot updated.", "success")
        return redirect(url_for("manage_examiner_slots"))

    @app.post("/examiner/slots/<int:slot_id>/delete")
    @roles_required("examiner")
    def delete_examiner_slot(slot_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The slot removal could not be validated.", "error")
            return redirect(url_for("manage_examiner_slots"))

        examiner = current_user.examiner_profile
        slot = db.session.get(Slot, slot_id)
        if examiner is None or examiner.status != "Approved" or not current_user.active:
            flash("Your examiner account is awaiting admin approval.", "warning")
            return redirect(url_for("home"))
        if slot is None or slot.examiner_id != examiner.id:
            flash("Slot not found.", "error")
            return redirect(url_for("manage_examiner_slots"))
        if (
            app_now() >= slot.exam.slot_booking_start
            or slot.exam.status in ("Booking Open", "Completed")
        ):
            flash("Slots can only be removed before student booking starts.", "error")
            return redirect(url_for("manage_examiner_slots"))
        if slot.status != "Available" or db.session.scalar(
            db.select(Booking.id).where(Booking.slot_id == slot.id)
        ):
            flash("A slot with booking history cannot be removed.", "error")
            return redirect(url_for("manage_examiner_slots"))

        db.session.delete(slot)
        db.session.commit()
        flash("Examination slot removed.", "success")
        return redirect(url_for("manage_examiner_slots"))
