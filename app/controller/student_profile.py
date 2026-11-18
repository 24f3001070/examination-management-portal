from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user
from flask_security import roles_required

from app.extensions import db
from app.forms import ActionForm


def register_student_profile_routes(app):
    @app.route("/student/profile", methods=["GET", "POST"])
    @roles_required("student")
    def student_profile():
        profile = current_user.student_profile
        if profile is None:
            flash("Student profile was not found.", "error")
            return redirect(url_for("home"))

        if request.method == "POST":
            form = ActionForm()
            if not form.validate_on_submit():
                flash("The profile update could not be validated.", "error")
                return redirect(url_for("student_profile"))

            name = request.form.get("name", "").strip()
            contact = request.form.get("contact", "").strip()
            department = request.form.get("department", "").strip()
            if not name:
                flash("Name is required.", "error")
                return redirect(url_for("student_profile"))
            if len(contact) != 10 or not contact.isdigit():
                flash("Contact number must be exactly 10 digits.", "error")
                return redirect(url_for("student_profile"))

            current_user.name = name
            current_user.contact = contact
            profile.department = department or None
            db.session.commit()
            flash("Profile updated.", "success")
            return redirect(url_for("student_profile"))

        return render_template(
            "student/profile.html",
            action_form=ActionForm(),
        )
