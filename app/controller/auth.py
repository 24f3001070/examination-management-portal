from email_validator import EmailNotValidError, validate_email
from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user
from flask_security import auth_required, hash_password, roles_required
from sqlalchemy import func

from app.extensions import db
from app.forms import ActionForm, EMPRegisterForm
from app.models import Booking, Evaluation, Exam, ExaminerProfile, Slot, StudentProfile


def register_auth_routes(app, user_datastore):
    @app.get("/")
    def home():
        return redirect(url_for("security.login"))

    @app.get("/post-login")
    @auth_required()
    def post_login_redirect():
        if current_user.has_role("admin"):
            return redirect(url_for("admin_dashboard"))
        if current_user.has_role("examiner"):
            return redirect(url_for("examiner_dashboard"))
        if current_user.has_role("student"):
            return redirect(url_for("student_dashboard"))
        return redirect(url_for("home"))

    @app.get("/examiner/dashboard")
    @roles_required("examiner")
    def examiner_dashboard():
        if (
            current_user.examiner_profile is None
            or current_user.examiner_profile.status != "Approved"
            or not current_user.active
        ):
            flash("Your examiner account is awaiting admin approval.", "warning")
            return redirect(url_for("home"))

        examiner = current_user.examiner_profile
        examinations = db.session.scalars(
            db.select(Exam)
            .join(Exam.examiners)
            .where(ExaminerProfile.id == examiner.id)
            .order_by(Exam.id.desc())
        ).all()
        slot_counts = dict(
            db.session.execute(
                db.select(Slot.exam_id, func.count(Slot.id))
                .where(Slot.examiner_id == examiner.id)
                .group_by(Slot.exam_id)
            ).all()
        )
        booked_counts = dict(
            db.session.execute(
                db.select(Slot.exam_id, func.count(Booking.id))
                .join(Booking, Booking.slot_id == Slot.id)
                .where(
                    Slot.examiner_id == examiner.id,
                    Booking.status == "Booked",
                )
                .group_by(Slot.exam_id)
            ).all()
        )
        pending_evaluation_counts = dict(
            db.session.execute(
                db.select(Slot.exam_id, func.count(Booking.id))
                .join(Booking, Booking.slot_id == Slot.id)
                .outerjoin(Evaluation, Evaluation.booking_id == Booking.id)
                .where(
                    Slot.examiner_id == examiner.id,
                    Booking.status == "Completed",
                    Evaluation.id.is_(None),
                )
                .group_by(Slot.exam_id)
            ).all()
        )
        examination_summary = [
            {
                "exam": exam,
                "slots_created": slot_counts.get(exam.id, 0),
                "students_booked": booked_counts.get(exam.id, 0),
                "pending_evaluations": pending_evaluation_counts.get(exam.id, 0),
            }
            for exam in examinations
        ]
        totals = {
            "examinations": len(examinations),
            "slots_created": sum(slot_counts.values()),
            "students_booked": sum(booked_counts.values()),
            "pending_evaluations": sum(pending_evaluation_counts.values()),
        }
        return render_template(
            "examiner/examiner_dashboard.html",
            examination_summary=examination_summary,
            totals=totals,
        )

    @app.route("/examiner/profile", methods=["GET", "POST"])
    @roles_required("examiner")
    def examiner_profile():
        profile = current_user.examiner_profile
        if profile is None or profile.status != "Approved" or not current_user.active:
            flash("Your examiner account is awaiting admin approval.", "warning")
            return redirect(url_for("home"))

        if request.method == "POST":
            form = ActionForm()
            if not form.validate_on_submit():
                flash("The profile update could not be validated.", "error")
                return redirect(url_for("examiner_profile"))

            name = request.form.get("name", "").strip()
            contact = request.form.get("contact", "").strip()
            department = request.form.get("department", "").strip()
            if not name or not department:
                flash("Name and department are required.", "error")
                return redirect(url_for("examiner_profile"))
            if len(contact) != 10 or not contact.isdigit():
                flash("Contact number must be exactly 10 digits.", "error")
                return redirect(url_for("examiner_profile"))

            current_user.name = name
            current_user.contact = contact
            profile.department = department
            db.session.commit()
            flash("Profile updated.", "success")
            return redirect(url_for("examiner_profile"))

        return render_template("examiner/profile.html", action_form=ActionForm())

    @app.get("/student/dashboard")
    @roles_required("student")
    def student_dashboard():
        return render_template("student/student_dashboard.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        form = EMPRegisterForm()
        if form.validate_on_submit():
            email = (form.email.data or "").strip()
            contact = (form.contact.data or "").strip()
            student_number = (form.student_number.data or "").strip()
            form_is_valid = True

            if form.account_type.data not in ("student", "examiner"):
                form.account_type.errors.append("Select an account type.")
                form_is_valid = False

            try:
                email = validate_email(email, check_deliverability=False).normalized
            except EmailNotValidError:
                form.email.errors.append("Enter a valid email address.")
                form_is_valid = False

            if len(contact) != 10 or not contact.isdigit():
                form.contact.errors.append("Contact number must be exactly 10 digits.")
                form_is_valid = False

            if form.account_type.data == "student" and db.session.scalar(
                db.select(StudentProfile.id).where(
                    StudentProfile.student_number == student_number
                )
            ):
                form.student_number.errors.append("Student number is already registered.")
                form_is_valid = False

            if not form_is_valid:
                return render_template("auth/register.html", register_user_form=form)

            account_type = form.account_type.data
            role = user_datastore.find_or_create_role(account_type)
            user = user_datastore.create_user(
                name=(form.name.data or "").strip(),
                email=email,
                password=hash_password(form.password.data),
                active=account_type != "examiner",
                contact=contact,
                roles=[role],
            )

            if account_type == "student":
                db.session.add(
                    StudentProfile(
                        user=user,
                        student_number=student_number,
                        department=(form.department.data or "").strip() or None,
                    )
                )
            elif account_type == "examiner":
                db.session.add(
                    ExaminerProfile(
                        user=user,
                        department=(form.department.data or "").strip(),
                    )
                )

            db.session.commit()
            flash("Your account has been created. You can now log in.", "success")
            return redirect(url_for("security.login"))

        return render_template("auth/register.html", register_user_form=form)

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("404.html"), 404
