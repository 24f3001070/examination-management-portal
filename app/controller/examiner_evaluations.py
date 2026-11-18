from math import isfinite

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user
from flask_security import roles_required

from app.extensions import db
from app.forms import ActionForm
from app.models import Booking, Evaluation, EvaluationScore, Rubric


def register_examiner_evaluation_routes(app):
    @app.route("/examiner/bookings/<int:booking_id>/evaluate", methods=["GET", "POST"])
    @roles_required("examiner")
    def evaluate_booking(booking_id):
        examiner = current_user.examiner_profile
        if examiner is None or examiner.status != "Approved" or not current_user.active:
            flash("Your examiner account is awaiting admin approval.", "warning")
            return redirect(url_for("home"))

        booking = db.session.get(Booking, booking_id)
        if (
            booking is None
            or booking.slot.examiner_id != examiner.id
            or booking.status != "Completed"
        ):
            return render_template("404.html"), 404

        rubrics = db.session.scalars(
            db.select(Rubric)
            .where(Rubric.exam_id == booking.exam_id)
            .order_by(Rubric.id)
        ).all()
        if not rubrics:
            flash("This examination has no rubric criteria yet.", "error")
            return redirect(url_for("examiner_bookings"))

        evaluation = booking.evaluation
        if evaluation is not None and evaluation.status == "Published":
            flash("Published evaluations cannot be changed.", "error")
            return redirect(url_for("examiner_bookings"))

        score_values = {
            score.rubric_id: score.marks for score in evaluation.scores
        } if evaluation else {}
        errors = {}
        if request.method == "POST":
            form = ActionForm()
            if not form.validate_on_submit():
                errors["form"] = "The evaluation could not be validated."
            else:
                total_weightage = sum(rubric.weightage for rubric in rubrics)
                if total_weightage <= 0:
                    errors["form"] = "At least one rubric criterion must have positive weightage."
                score_values = {}
                for rubric in rubrics:
                    raw_value = request.form.get(f"score_{rubric.id}", "").strip()
                    try:
                        score = float(raw_value)
                    except (TypeError, ValueError):
                        errors[rubric.id] = "Enter a valid mark."
                        continue
                    if not isfinite(score) or score < 0 or score > rubric.max_marks:
                        errors[rubric.id] = f"Enter a mark from 0 to {rubric.max_marks:g}."
                        continue
                    score_values[rubric.id] = score

                if not errors and len(score_values) == len(rubrics):
                    remarks = request.form.get("remarks", "").strip() or None
                    total_marks = sum(
                        score_values[rubric.id] / rubric.max_marks * rubric.weightage
                        for rubric in rubrics
                    ) / total_weightage * booking.exam.max_marks
                    if evaluation is None:
                        evaluation = Evaluation(
                            booking=booking,
                            examiner=examiner,
                            total_marks=total_marks,
                            remarks=remarks,
                            status="Submitted",
                        )
                        db.session.add(evaluation)
                        db.session.flush()
                    else:
                        evaluation.total_marks = total_marks
                        evaluation.remarks = remarks
                        db.session.execute(
                            db.delete(EvaluationScore).where(
                                EvaluationScore.evaluation_id == evaluation.id
                            )
                        )

                    db.session.add_all(
                        EvaluationScore(
                            evaluation=evaluation,
                            rubric=rubric,
                            marks=score_values[rubric.id],
                        )
                        for rubric in rubrics
                    )
                    db.session.commit()
                    flash("Evaluation submitted.", "success")
                    return redirect(url_for("examiner_bookings"))

        return render_template(
            "examiner/evaluate.html",
            booking=booking,
            rubrics=rubrics,
            evaluation=evaluation,
            score_values=score_values,
            errors=errors,
            action_form=ActionForm(),
        )
