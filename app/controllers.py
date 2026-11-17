from flask import flash, redirect, render_template, url_for
from flask_login import current_user
from flask_security import auth_required, hash_password, roles_required

from app.extensions import db
from app.forms import EMPRegisterForm
from app.models import ExaminerProfile, StudentProfile


def register_controllers(app, user_datastore):
    @app.get("/")
    def home():
        return render_template("base.html")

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

    @app.get("/admin/dashboard")
    @roles_required("admin")
    def admin_dashboard():
        return render_template("admin/admin_dashboard.html")

    @app.get("/examiner/dashboard")
    @roles_required("examiner")
    def examiner_dashboard():
        return render_template("examiner/examiner_dashboard.html")

    @app.get("/student/dashboard")
    @roles_required("student")
    def student_dashboard():
        return render_template("student/student_dashboard.html")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        form = EMPRegisterForm()
        if form.validate_on_submit():
            account_type = form.account_type.data
            role = user_datastore.find_or_create_role(account_type)
            user = user_datastore.create_user(
                name=form.name.data.strip(),
                email=form.email.data.strip(),
                password=hash_password(form.password.data),
                roles=[role],
            )

            if account_type == "student":
                db.session.add(
                    StudentProfile(
                        user=user,
                        student_number=form.student_number.data.strip(),
                        department=(form.department.data or "").strip() or None,
                    )
                )
            elif account_type == "examiner":
                db.session.add(
                    ExaminerProfile(
                        user=user,
                        department=form.department.data.strip(),
                    )
                )

            db.session.commit()
            flash("Your account has been created. You can now log in.", "success")
            return redirect(url_for("security.login"))

        return render_template("auth/register.html", register_user_form=form)

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("404.html"), 404
