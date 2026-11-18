from email_validator import EmailNotValidError, validate_email
from flask import flash, redirect, render_template, request, url_for
from flask_security import hash_password, roles_required

from app.extensions import db
from app.forms import ActionForm
from app.models import ExaminerProfile, StudentProfile, User


def register_people_routes(app, user_datastore):
    @app.get("/admin/manage_examiners")
    @roles_required("admin")
    def manage_examiners():
        examiners = db.session.scalars(
            db.select(ExaminerProfile)
            .order_by(ExaminerProfile.status, ExaminerProfile.id)
        ).all()
        return render_template(
            "admin/manage_examiners.html",
            examiners=examiners,
            action_form=ActionForm(),
        )

    @app.post("/admin/examiners/<int:examiner_id>/status")
    @roles_required("admin")
    def update_examiner_status(examiner_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The examiner update could not be validated.", "error")
            return redirect(url_for("manage_examiners"))

        examiner = db.session.get(ExaminerProfile, examiner_id)
        status = request.form.get("status")
        if examiner is None or status not in ("Approved", "Deactivated"):
            flash("The examiner status could not be updated.", "error")
            return redirect(url_for("manage_examiners"))

        examiner.status = status
        examiner.user.active = status == "Approved"
        db.session.commit()
        flash("Examiner status updated.", "success")
        return redirect(url_for("manage_examiners"))

    @app.route("/admin/examiners/new", methods=["GET", "POST"])
    @roles_required("admin")
    def add_examiner():
        form = ActionForm()
        if request.method == "POST":
            if not form.validate_on_submit():
                flash("The examiner form could not be validated.", "error")
                return redirect(url_for("add_examiner"))

            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()
            contact = request.form.get("contact", "").strip()
            department = request.form.get("department", "").strip()
            password = request.form.get("password", "")
            try:
                email = validate_email(email, check_deliverability=False).normalized
            except EmailNotValidError:
                flash("Enter a valid email address.", "error")
                return redirect(url_for("add_examiner"))

            if not all((name, contact, department, password)):
                flash("All examiner fields are required.", "error")
                return redirect(url_for("add_examiner"))
            if len(contact) != 10 or not contact.isdigit():
                flash("Contact number must be exactly 10 digits.", "error")
                return redirect(url_for("add_examiner"))
            if db.session.scalar(db.select(User.id).where(User.email == email)):
                flash("An account with that email already exists.", "error")
                return redirect(url_for("add_examiner"))

            examiner_role = user_datastore.find_or_create_role("examiner")
            user = user_datastore.create_user(
                name=name,
                email=email,
                contact=contact,
                password=hash_password(password),
                active=False,
                roles=[examiner_role],
            )
            db.session.add(
                ExaminerProfile(user=user, department=department, status="Pending")
            )
            db.session.commit()
            flash("Examiner added and awaiting approval.", "success")
            return redirect(url_for("manage_examiners"))

        return render_template("admin/examiner_form.html", action_form=form)

    @app.get("/admin/students")
    @roles_required("admin")
    def manage_students():
        students = db.session.scalars(
            db.select(StudentProfile)
            .join(StudentProfile.user)
            .order_by(User.name)
        ).all()
        return render_template(
            "admin/students.html", students=students, action_form=ActionForm()
        )

    @app.post("/admin/students/<int:student_id>/status")
    @roles_required("admin")
    def update_student_status(student_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The student update could not be validated.", "error")
            return redirect(url_for("manage_students"))
        student = db.session.get(StudentProfile, student_id)
        active_value = request.form.get("active")
        if student is None or active_value not in ("true", "false"):
            flash("The student status could not be updated.", "error")
            return redirect(url_for("manage_students"))
        student.user.active = active_value == "true"
        db.session.commit()
        flash("Student account status updated.", "success")
        return redirect(url_for("manage_students"))
