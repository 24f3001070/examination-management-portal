from flask import flash, redirect, render_template, request, url_for
from flask_security import roles_required
from sqlalchemy import func

from app.extensions import db
from app.forms import ActionForm
from app.models import Course, Exam


def register_courses_routes(app):
    @app.route("/admin/courses", methods=["GET", "POST"])
    @roles_required("admin")
    def manage_courses():
        if request.method == "POST":
            form = ActionForm()
            if not form.validate_on_submit():
                flash("The course form could not be validated.", "error")
                return redirect(url_for("manage_courses"))

            code = request.form.get("code", "").strip()
            name = request.form.get("name", "").strip()
            status = request.form.get("status", "Active")
            if not code or not name or status not in ("Active", "Inactive"):
                flash("Course code, name, and a valid status are required.", "error")
                return redirect(url_for("manage_courses"))
            if db.session.scalar(db.select(Course.id).where(Course.code == code)):
                flash("A course with that code already exists.", "error")
                return redirect(url_for("manage_courses"))

            db.session.add(
                Course(
                    code=code,
                    name=name,
                    description=request.form.get("description", "").strip() or None,
                    status=status,
                )
            )
            db.session.commit()
            flash("Course created.", "success")
            return redirect(url_for("manage_courses"))

        courses = db.session.scalars(
            db.select(Course).order_by(Course.code)
        ).all()
        return render_template(
            "admin/courses.html", courses=courses, action_form=ActionForm()
        )

    @app.route("/admin/courses/<int:course_id>/edit", methods=["GET", "POST"])
    @roles_required("admin")
    def edit_course(course_id):
        course = db.session.get(Course, course_id)
        if course is None:
            return render_template("404.html"), 404
        if request.method == "POST":
            form = ActionForm()
            if not form.validate_on_submit():
                flash("The course form could not be validated.", "error")
                return redirect(url_for("edit_course", course_id=course.id))

            code = request.form.get("code", "").strip()
            name = request.form.get("name", "").strip()
            status = request.form.get("status", "Active")
            duplicate = db.session.scalar(
                db.select(Course.id).where(Course.code == code, Course.id != course.id)
            )
            if not code or not name or status not in ("Active", "Inactive") or duplicate:
                flash("Enter a unique course code, name, and valid status.", "error")
                return redirect(url_for("edit_course", course_id=course.id))

            course.code = code
            course.name = name
            course.description = request.form.get("description", "").strip() or None
            course.status = status
            db.session.commit()
            flash("Course updated.", "success")
            return redirect(url_for("manage_courses"))

        return render_template(
            "admin/course_form.html", course=course, action_form=ActionForm()
        )

    @app.post("/admin/courses/<int:course_id>/delete")
    @roles_required("admin")
    def delete_course(course_id):
        form = ActionForm()
        if not form.validate_on_submit():
            flash("The delete request could not be validated.", "error")
            return redirect(url_for("manage_courses"))

        course = db.session.get(Course, course_id)
        if course is None:
            flash("Course not found.", "error")
        elif db.session.scalar(
            db.select(func.count(Exam.id)).where(Exam.course_id == course.id)
        ):
            flash("Courses with examinations cannot be removed.", "error")
        else:
            db.session.delete(course)
            db.session.commit()
            flash("Course removed.", "success")
        return redirect(url_for("manage_courses"))
