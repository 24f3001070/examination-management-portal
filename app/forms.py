from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField


class EMPRegisterForm(FlaskForm):
    name = StringField("Full name")
    account_type = SelectField(
        "Account type",
        choices=[("", "Select account type"), ("student", "Student"), ("examiner", "Examiner")],
    )
    email = StringField("Email address")
    password = PasswordField("Password")
    contact = StringField("Contact number")
    student_number = StringField("Student number")
    department = StringField("Department")


class ActionForm(FlaskForm):
    pass
