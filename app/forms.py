from flask_security import RegisterFormV2
from wtforms import SelectField, StringField
from wtforms.validators import DataRequired

from app.models import StudentProfile


class EMPRegisterForm(RegisterFormV2):
    name = StringField("Full name", validators=[DataRequired()])
    account_type = SelectField(
        "Account type",
        choices=[("student", "Student"), ("examiner", "Examiner")],
        validators=[DataRequired()],
    )
    student_number = StringField("Student number")
    department = StringField("Department")

    def validate(self, **kwargs):
        valid = super().validate(**kwargs)

        if self.account_type.data == "student":
            student_number = (self.student_number.data or "").strip()
            if not student_number:
                self.student_number.errors.append("Student number is required.")
                valid = False
            elif StudentProfile.query.filter_by(
                student_number=student_number
            ).first():
                self.student_number.errors.append("Student number is already registered.")
                valid = False

        if self.account_type.data == "examiner" and not (self.department.data or "").strip():
            self.department.errors.append("Department is required.")
            valid = False

        return valid
