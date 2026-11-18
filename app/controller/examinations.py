from flask import flash, redirect, render_template, request, url_for
from flask_security import roles_required
from sqlalchemy import func

from app.controller.helpers import _apply_examination_form
from app.extensions import db
from app.forms import ActionForm
from app.models import (
    Booking,
    Course,
    Exam,
    ExamExaminer,
    ExaminerProfile,
    ExamSlotTime,
    ExamStatusOverride,
    Rubric,
    Slot,
    User,
)
from app.utils.clock import app_now


def register_examinations_routes(app):
    @app.get("/admin/examinations")
    @roles_required("admin")
    def manage_examinations():
        examinations = db.session.scalars(
            db.select(Exam).order_by(Exam.id.desc())
        ).all()
        return render_template(
            "admin/examinations.html",
            examinations=examinations,
            action_form=ActionForm(),
        )

    @app.route("/admin/examinations/new", methods=["GET", "POST"])
    @roles_required("admin")
    def create_examination():
        form = ActionForm()
        if request.method == "POST":
            if not form.validate_on_submit():
                flash("The examination form could not be validated.", "error")
                return redirect(url_for("create_examination"))

            exam = Exam()
            error = _apply_examination_form(exam)
            if error:
                flash(error, "error")
                return redirect(url_for("create_examination"))

            db.session.add(exam)
            db.session.commit()
            flash("Examination created.", "success")
            return redirect(url_for("manage_examinations"))

        courses = db.session.scalars(
            db.select(Course).where(Course.status == "Active").order_by(Course.code)
        ).all()
        examiners = db.session.scalars(
            db.select(ExaminerProfile)
            .join(ExaminerProfile.user)
            .where(ExaminerProfile.status == "Approved", User.active.is_(True))
            .order_by(User.name)
        ).all()
        return render_template(
            "admin/examination_form.html",
            exam=None,
            courses=courses,
            examiners=examiners,
            action_form=form,
        )

    @app.route("/admin/examinations/<int:exam_id>/edit", methods=["GET", "POST"])
    @roles_required("admin")
    def edit_examination(exam_id):
        exam = db.session.get(Exam, exam_id)
        if exam is None:
            return render_template("404.html"), 404
        form = ActionForm()
        if request.method == "POST":
            if not form.validate_on_submit():
                flash("The examination form could not be validated.", "error")
                return redirect(url_for("edit_examination", exam_id=exam.id))

            error = _apply_examination_form(exam)
            if error:
                flash(error, "error")
                return redirect(url_for("edit_examination", exam_id=exam.id))

            db.session.commit()
            flash("Examination updated.", "success")
            return redirect(url_for("manage_examinations"))

        courses = db.session.scalars(
            db.select(Course)
            .where(or_(Course.status == "Active", Course.id == exam.course_id))
            .order_by(Course.code)
        ).all()
        examiners = db.session.scalars(
            db.select(ExaminerProfile)
            .join(ExaminerProfile.user)
            .where(ExaminerProfile.status == "Approved", User.active.is_(True))
            .order_by(User.name)
        ).all()
        return render_template(
            "admin/examination_form.html",
            exam=exam,
            courses=courses,
            examiners=examiners,
            action_form=form,
        )

    @app.post("/admin/examinations/<int:exam_id>/status")
    @roles_required("admin")
    def update_examination_status(exam_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The examination status request could not be validated.", "error")
            return redirect(url_for("manage_examinations"))

        exam = db.session.get(Exam, exam_id)
        status = request.form.get("status")
        allowed_statuses = ("Draft", "Slot Creation", "Booking Open", "Closed", "Completed")
        if exam is None or status not in allowed_statuses:
            flash("The examination status could not be updated.", "error")
        else:
            exam.status = status
            override = db.session.get(ExamStatusOverride, exam.id)
            if override is None:
                override = ExamStatusOverride(exam_id=exam.id, status=status)
                db.session.add(override)
            override.status = status
            override.changed_at = app_now()
            db.session.commit()
            flash("Examination status updated.", "success")
        return redirect(url_for("manage_examinations"))

    @app.post("/admin/examinations/<int:exam_id>/delete")
    @roles_required("admin")
    def delete_examination(exam_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The delete request could not be validated.", "error")
            return redirect(url_for("manage_examinations"))

        exam = db.session.get(Exam, exam_id)
        if exam is None:
            flash("Examination not found.", "error")
            return redirect(url_for("manage_examinations"))
        if db.session.scalar(
            db.select(func.count(Booking.id)).where(Booking.exam_id == exam.id)
        ):
            flash("Examinations with bookings cannot be removed; close or complete them instead.", "error")
            return redirect(url_for("manage_examinations"))

        db.session.execute(db.delete(Slot).where(Slot.exam_id == exam.id))
        db.session.execute(db.delete(ExamSlotTime).where(ExamSlotTime.exam_id == exam.id))
        db.session.execute(db.delete(Rubric).where(Rubric.exam_id == exam.id))
        db.session.execute(db.delete(ExamExaminer).where(ExamExaminer.exam_id == exam.id))
        db.session.delete(exam)
        db.session.commit()
        flash("Examination removed.", "success")
        return redirect(url_for("manage_examinations"))
