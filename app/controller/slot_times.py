from datetime import datetime

from flask import flash, redirect, render_template, request, url_for
from flask_security import roles_required
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.forms import ActionForm
from app.models import Exam, ExamSlotTime, Slot


def register_slot_times_routes(app):
    @app.route("/admin/examinations/<int:exam_id>/slot-times", methods=["GET", "POST"])
    @roles_required("admin")
    def manage_exam_slot_times(exam_id):
        exam = db.session.get(Exam, exam_id)
        if exam is None:
            return render_template("404.html"), 404
        if request.method == "POST":
            form = ActionForm()
            if not form.validate_on_submit():
                flash("The slot time form could not be validated.", "error")
                return redirect(url_for("manage_exam_slot_times", exam_id=exam.id))
            try:
                slot_date = datetime.strptime(request.form.get("date", ""), "%Y-%m-%d").date()
                start_time = datetime.strptime(request.form.get("start_time", ""), "%H:%M").time()
                end_time = datetime.strptime(request.form.get("end_time", ""), "%H:%M").time()
            except ValueError:
                flash("Enter a valid date and start and end times.", "error")
                return redirect(url_for("manage_exam_slot_times", exam_id=exam.id))
            if end_time <= start_time:
                flash("The slot end time must be after its start time.", "error")
                return redirect(url_for("manage_exam_slot_times", exam_id=exam.id))

            db.session.add(
                ExamSlotTime(
                    exam=exam,
                    date=slot_date,
                    start_time=start_time,
                    end_time=end_time,
                )
            )
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("That slot time already exists for this examination.", "error")
                return redirect(url_for("manage_exam_slot_times", exam_id=exam.id))
            flash("Examination slot time added.", "success")
            return redirect(url_for("manage_exam_slot_times", exam_id=exam.id))

        slot_times = db.session.scalars(
            db.select(ExamSlotTime)
            .where(ExamSlotTime.exam_id == exam.id)
            .order_by(ExamSlotTime.date, ExamSlotTime.start_time)
        ).all()
        return render_template(
            "admin/slot_times.html",
            exam=exam,
            slot_times=slot_times,
            action_form=ActionForm(),
        )

    @app.post("/admin/slot-times/<int:slot_time_id>/delete")
    @roles_required("admin")
    def delete_exam_slot_time(slot_time_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The delete request could not be validated.", "error")
            return redirect(url_for("manage_examinations"))
        slot_time = db.session.get(ExamSlotTime, slot_time_id)
        if slot_time is None:
            flash("Slot time not found.", "error")
            return redirect(url_for("manage_examinations"))
        exam_id = slot_time.exam_id
        if db.session.scalar(
            db.select(func.count(Slot.id)).where(Slot.time_slot_id == slot_time.id)
        ):
            flash("Slot times already used by examiner slots cannot be removed.", "error")
        else:
            db.session.delete(slot_time)
            db.session.commit()
            flash("Slot time removed.", "success")
        return redirect(url_for("manage_exam_slot_times", exam_id=exam_id))
