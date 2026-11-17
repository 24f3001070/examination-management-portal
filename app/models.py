import hashlib
import hmac
import secrets
from datetime import datetime

from app.extensions import db


_PASSWORD_SCRYPT_N = 2**14
_PASSWORD_SCRYPT_R = 8
_PASSWORD_SCRYPT_P = 1
_PASSWORD_SCRYPT_KEY_LENGTH = 64
_PASSWORD_SALT_LENGTH = 16


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    email = db.Column(db.String(150), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False)
    contact = db.Column(db.String(20))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        db.CheckConstraint(
            "role IN ('admin', 'examiner', 'student')", name="ck_users_role"
        ),
    )

    def set_password(self, password):
        salt = secrets.token_bytes(_PASSWORD_SALT_LENGTH)
        derived_key = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=_PASSWORD_SCRYPT_N,
            r=_PASSWORD_SCRYPT_R,
            p=_PASSWORD_SCRYPT_P,
            dklen=_PASSWORD_SCRYPT_KEY_LENGTH,
        )
        self.password_hash = f"scrypt${salt.hex()}${derived_key.hex()}"

    def check_password(self, password):
        try:
            algorithm, salt_hex, expected_hex = self.password_hash.split("$", 2)
            if algorithm != "scrypt":
                return False
            salt = bytes.fromhex(salt_hex)
            expected_key = bytes.fromhex(expected_hex)
        except (AttributeError, ValueError):
            return False

        actual_key = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=_PASSWORD_SCRYPT_N,
            r=_PASSWORD_SCRYPT_R,
            p=_PASSWORD_SCRYPT_P,
            dklen=_PASSWORD_SCRYPT_KEY_LENGTH,
        )
        return hmac.compare_digest(actual_key, expected_key)


class ExaminerProfile(db.Model):
    __tablename__ = "examiner_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    department = db.Column(db.String(100), nullable=False)
    status = db.Column(db.String(12), nullable=False, default="Pending")

    user = db.relationship(
        "User", backref=db.backref("examiner_profile", uselist=False)
    )
    examinations = db.relationship(
        "Exam",
        secondary="exam_examiners",
        back_populates="examiners",
    )

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('Pending', 'Approved', 'Deactivated')",
            name="ck_examiner_profiles_status",
        ),
    )


class StudentProfile(db.Model):
    __tablename__ = "student_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, unique=True,
    )
    student_number = db.Column(db.String(30), nullable=False, unique=True)
    department = db.Column(db.String(100))

    user = db.relationship(
        "User", backref=db.backref("student_profile", uselist=False)
    )


class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False, unique=True)
    name = db.Column(db.String(150), nullable=False, index=True)
    description = db.Column(db.Text)
    status = db.Column(db.String(10), nullable=False, default="Active")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('Active', 'Inactive')", name="ck_courses_status"
        ),
    )


class Exam(db.Model):
    __tablename__ = "examinations"

    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    name = db.Column(db.String(150), nullable=False, index=True)
    exam_type = db.Column(db.String(20), nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False)
    max_marks = db.Column(db.Float, nullable=False)
    slot_creation_start = db.Column(db.DateTime, nullable=False)
    slot_creation_end = db.Column(db.DateTime, nullable=False)
    slot_booking_start = db.Column(db.DateTime, nullable=False)
    slot_booking_end = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(15), nullable=False, default="Draft")
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    course = db.relationship("Course", backref="examinations")
    examiners = db.relationship(
        "ExaminerProfile",
        secondary="exam_examiners",
        back_populates="examinations",
    )
    slot_times = db.relationship("ExamSlotTime", back_populates="exam")

    __table_args__ = (
        db.CheckConstraint(
            "exam_type IN ('Viva', 'Practical', 'Project Demo', 'Assessment')",
            name="ck_examinations_type",
        ),
        db.CheckConstraint(
            "status IN ('Draft', 'Slot Creation', 'Booking Open', 'Closed', 'Completed')",
            name="ck_examinations_status",
        ),
        db.CheckConstraint("duration_minutes > 0", name="ck_examinations_duration"),
        db.CheckConstraint("max_marks > 0", name="ck_examinations_max_marks"),
        db.CheckConstraint(
            "slot_creation_end >= slot_creation_start",
            name="ck_examinations_creation_window",
        ),
        db.CheckConstraint(
            "slot_booking_end >= slot_booking_start",
            name="ck_examinations_booking_window",
        ),
    )


class ExamExaminer(db.Model):
    __tablename__ = "exam_examiners"

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    examiner_id = db.Column(
        db.Integer, db.ForeignKey("examiner_profiles.id", ondelete="RESTRICT"),
        nullable=False, index=True,
    )

    __table_args__ = (
        db.UniqueConstraint("exam_id", "examiner_id", name="uq_exam_examiner"),
    )


class Rubric(db.Model):
    __tablename__ = "rubrics"

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    criterion_name = db.Column(db.String(150), nullable=False)
    max_marks = db.Column(db.Float, nullable=False)
    weightage = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text)

    exam = db.relationship(
        "Exam", backref="rubrics"
    )

    __table_args__ = (
        db.CheckConstraint("max_marks > 0", name="ck_rubrics_max_marks"),
        db.CheckConstraint(
            "weightage >= 0 AND weightage <= 100", name="ck_rubrics_weightage"
        ),
        db.UniqueConstraint("exam_id", "criterion_name", name="uq_rubric_exam_criterion"),
    )


class ExamSlotTime(db.Model):
    __tablename__ = "exam_slot_times"

    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    exam = db.relationship("Exam", back_populates="slot_times")

    __table_args__ = (
        db.CheckConstraint("end_time > start_time", name="ck_exam_slot_times_time_order"),
        db.UniqueConstraint(
            "exam_id", "date", "start_time", "end_time",
            name="uq_exam_slot_time",
        ),
        db.UniqueConstraint("id", "exam_id", name="uq_exam_slot_times_id_exam"),
    )


class Slot(db.Model):
    __tablename__ = "slots"

    id = db.Column(db.Integer, primary_key=True)
    time_slot_id = db.Column(db.Integer, nullable=False, index=True)
    exam_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    examiner_id = db.Column(
        db.Integer, db.ForeignKey("examiner_profiles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status = db.Column(db.String(10), nullable=False, default="Available")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    exam = db.relationship("Exam", backref="slots", foreign_keys=[exam_id])
    time_slot = db.relationship("ExamSlotTime", foreign_keys=[time_slot_id])
    examiner = db.relationship("ExaminerProfile", backref="slots")

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('Available', 'Cancelled', 'Completed')",
            name="ck_slots_status",
        ),
        db.UniqueConstraint("time_slot_id", "examiner_id", name="uq_slot_time_examiner"),
        db.ForeignKeyConstraint(
            ["time_slot_id", "exam_id"],
            ["exam_slot_times.id", "exam_slot_times.exam_id"],
            name="fk_slot_exam_time_exam",
            ondelete="RESTRICT",
        ),
        db.ForeignKeyConstraint(
            ["exam_id", "examiner_id"],
            ["exam_examiners.exam_id", "exam_examiners.examiner_id"],
            name="fk_slot_examiner_assignment",
            ondelete="RESTRICT",
        ),
        db.UniqueConstraint("id", "exam_id", name="uq_slots_id_exam"),
    )


class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("student_profiles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    slot_id = db.Column(
        db.Integer, db.ForeignKey("slots.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    exam_id = db.Column(
        db.Integer, db.ForeignKey("examinations.id", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    booking_date = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    status = db.Column(db.String(10), nullable=False, default="Booked")

    student = db.relationship("StudentProfile", backref="bookings")
    slot = db.relationship("Slot", backref="bookings", foreign_keys=[slot_id])
    exam = db.relationship("Exam", backref="bookings", foreign_keys=[exam_id])

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('Booked', 'Cancelled', 'Completed')",
            name="ck_bookings_status",
        ),
        db.ForeignKeyConstraint(
            ["slot_id", "exam_id"], ["slots.id", "slots.exam_id"],
            name="fk_booking_slot_exam", ondelete="RESTRICT",
        ),
        db.Index(
            "uq_bookings_active_student_exam",
            "student_id",
            "exam_id",
            unique=True,
            sqlite_where=db.text("status IN ('Booked', 'Completed')"),
        ),
        db.Index(
            "uq_bookings_active_slot",
            "slot_id",
            unique=True,
            sqlite_where=db.text("status IN ('Booked', 'Completed')"),
        ),
    )


class BookingHistory(db.Model):
    __tablename__ = "booking_history"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(
        db.Integer, db.ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    action = db.Column(db.String(12), nullable=False)
    from_slot_id = db.Column(db.Integer, db.ForeignKey("slots.id", ondelete="RESTRICT"))
    to_slot_id = db.Column(db.Integer, db.ForeignKey("slots.id", ondelete="RESTRICT"))
    performed_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    booking = db.relationship("Booking", backref="history")

    __table_args__ = (
        db.CheckConstraint(
            "action IN ('Booked', 'Cancelled', 'Rescheduled', 'Completed')",
            name="ck_booking_history_action",
        ),
    )


class Evaluation(db.Model):
    __tablename__ = "evaluations"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(
        db.Integer, db.ForeignKey("bookings.id", ondelete="RESTRICT"), nullable=False, unique=True
    )
    examiner_id = db.Column(
        db.Integer, db.ForeignKey("examiner_profiles.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    total_marks = db.Column(db.Float, nullable=False)
    remarks = db.Column(db.Text)
    status = db.Column(db.String(10), nullable=False, default="Submitted")
    evaluated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    booking = db.relationship(
        "Booking", backref=db.backref("evaluation", uselist=False)
    )
    examiner = db.relationship("ExaminerProfile", backref="evaluations")

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('Submitted', 'Published')", name="ck_evaluations_status"
        ),
        db.CheckConstraint("total_marks >= 0", name="ck_evaluations_total_marks"),
    )


class EvaluationScore(db.Model):
    __tablename__ = "evaluation_scores"

    id = db.Column(db.Integer, primary_key=True)
    evaluation_id = db.Column(
        db.Integer, db.ForeignKey("evaluations.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    rubric_id = db.Column(
        db.Integer, db.ForeignKey("rubrics.id", ondelete="RESTRICT"), nullable=False
    )
    marks = db.Column(db.Float, nullable=False)

    evaluation = db.relationship(
        "Evaluation", backref=db.backref("scores", cascade="all, delete-orphan")
    )
    rubric = db.relationship("Rubric")

    __table_args__ = (
        db.UniqueConstraint("evaluation_id", "rubric_id", name="uq_evaluation_rubric"),
        db.CheckConstraint("marks >= 0", name="ck_evaluation_scores_marks"),
    )
