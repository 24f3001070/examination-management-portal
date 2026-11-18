from flask import flash, redirect, render_template, request, url_for
from flask_security import roles_required
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.forms import ActionForm
from app.models import EvaluationScore, Exam, Rubric


def register_rubrics_routes(app):
    @app.route("/admin/examinations/<int:exam_id>/rubrics", methods=["GET", "POST"])
    @roles_required("admin")
    def manage_rubrics(exam_id):
        exam = db.session.get(Exam, exam_id)
        if exam is None:
            return render_template("404.html"), 404
        if request.method == "POST":
            form = ActionForm()
            if not form.validate_on_submit():
                flash("The rubric form could not be validated.", "error")
                return redirect(url_for("manage_rubrics", exam_id=exam.id))

            criterion = request.form.get("criterion_name", "").strip()
            try:
                max_marks = float(request.form.get("max_marks", ""))
                weightage = float(request.form.get("weightage", ""))
            except (TypeError, ValueError):
                max_marks = 0
                weightage = -1

            if not criterion or max_marks <= 0 or not 0 <= weightage <= 100:
                flash("Enter a criterion, positive marks, and weightage from 0 to 100.", "error")
                return redirect(url_for("manage_rubrics", exam_id=exam.id))

            rubric = Rubric(
                exam=exam,
                criterion_name=criterion,
                max_marks=max_marks,
                weightage=weightage,
                description=request.form.get("description", "").strip() or None,
            )
            db.session.add(rubric)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("That criterion already exists for this examination.", "error")
                return redirect(url_for("manage_rubrics", exam_id=exam.id))
            flash("Rubric criterion created.", "success")
            return redirect(url_for("manage_rubrics", exam_id=exam.id))

        rubrics = db.session.scalars(
            db.select(Rubric).where(Rubric.exam_id == exam.id).order_by(Rubric.id)
        ).all()
        return render_template(
            "admin/rubrics.html",
            exam=exam,
            rubrics=rubrics,
            action_form=ActionForm(),
        )

    @app.route("/admin/rubrics/<int:rubric_id>/edit", methods=["GET", "POST"])
    @roles_required("admin")
    def edit_rubric(rubric_id):
        rubric = db.session.get(Rubric, rubric_id)
        if rubric is None:
            return render_template("404.html"), 404
        if request.method == "POST":
            form = ActionForm()
            if not form.validate_on_submit():
                flash("The rubric form could not be validated.", "error")
                return redirect(url_for("edit_rubric", rubric_id=rubric.id))

            criterion = request.form.get("criterion_name", "").strip()
            try:
                max_marks = float(request.form.get("max_marks", ""))
                weightage = float(request.form.get("weightage", ""))
            except (TypeError, ValueError):
                max_marks = 0
                weightage = -1
            duplicate = db.session.scalar(
                db.select(Rubric.id).where(
                    Rubric.exam_id == rubric.exam_id,
                    Rubric.criterion_name == criterion,
                    Rubric.id != rubric.id,
                )
            )
            if not criterion or max_marks <= 0 or not 0 <= weightage <= 100 or duplicate:
                flash("Enter a unique criterion, positive marks, and weightage from 0 to 100.", "error")
                return redirect(url_for("edit_rubric", rubric_id=rubric.id))

            rubric.criterion_name = criterion
            rubric.max_marks = max_marks
            rubric.weightage = weightage
            rubric.description = request.form.get("description", "").strip() or None
            db.session.commit()
            flash("Rubric criterion updated.", "success")
            return redirect(url_for("manage_rubrics", exam_id=rubric.exam_id))

        return render_template("admin/rubric_form.html", rubric=rubric, action_form=ActionForm())

    @app.post("/admin/rubrics/<int:rubric_id>/delete")
    @roles_required("admin")
    def delete_rubric(rubric_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The delete request could not be validated.", "error")
            return redirect(url_for("manage_examinations"))

        rubric = db.session.get(Rubric, rubric_id)
        if rubric is None:
            flash("Rubric criterion not found.", "error")
            return redirect(url_for("manage_examinations"))
        exam_id = rubric.exam_id
        if db.session.scalar(
            db.select(func.count(EvaluationScore.id)).where(
                EvaluationScore.rubric_id == rubric.id
            )
        ):
            flash("Rubric criteria used in evaluations cannot be removed.", "error")
        else:
            db.session.delete(rubric)
            db.session.commit()
            flash("Rubric criterion removed.", "success")
        return redirect(url_for("manage_rubrics", exam_id=exam_id))
