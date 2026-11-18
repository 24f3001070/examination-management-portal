from flask import flash, redirect, render_template, url_for
from flask_login import current_user
from flask_security import roles_required

from app.extensions import db
from app.forms import ActionForm
from app.models import Booking, Evaluation


def register_result_routes(app):
    @app.get("/student/results")
    @roles_required("student")
    def student_results():
        student = current_user.student_profile
        if student is None:
            flash("Student profile was not found.", "error")
            return redirect(url_for("home"))

        evaluations = db.session.scalars(
            db.select(Evaluation)
            .join(Evaluation.booking)
            .where(
                Booking.student_id == student.id,
                Evaluation.status == "Published",
            )
            .order_by(Evaluation.evaluated_at.desc(), Evaluation.id.desc())
        ).all()
        return render_template("student/results.html", evaluations=evaluations)

    @app.get("/admin/evaluations")
    @roles_required("admin")
    def manage_evaluations():
        evaluations = db.session.scalars(
            db.select(Evaluation).order_by(
                Evaluation.evaluated_at.desc(), Evaluation.id.desc()
            )
        ).all()
        return render_template(
            "admin/evaluations.html",
            evaluations=evaluations,
            action_form=ActionForm(),
        )

    @app.post("/admin/evaluations/<int:evaluation_id>/publish")
    @roles_required("admin")
    def publish_evaluation(evaluation_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The result publication request could not be validated.", "error")
            return redirect(url_for("manage_evaluations"))

        evaluation = db.session.get(Evaluation, evaluation_id)
        if (
            evaluation is None
            or evaluation.status != "Submitted"
            or evaluation.booking.status != "Completed"
        ):
            flash("Only submitted evaluations for completed examinations can be published.", "error")
            return redirect(url_for("manage_evaluations"))

        evaluation.status = "Published"
        db.session.commit()
        flash("Evaluation published to the student.", "success")
        return redirect(url_for("manage_evaluations"))
