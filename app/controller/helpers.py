from datetime import datetime

from flask import request
from sqlalchemy import func

from app.extensions import db
from app.models import Booking, Course, Exam, ExaminerProfile, Slot, User


def _parse_datetime(value):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError:
        return None

def _has_active_bookings(slot_id):
    return db.session.scalar(
        db.select(func.count(Booking.id)).where(
            Booking.slot_id == slot_id,
            Booking.status.in_(("Booked", "Completed")),
        )
    ) > 0

def _apply_examination_form(exam):
    course_id = request.form.get("course_id", type=int)
    course = db.session.get(Course, course_id)
    name = request.form.get("name", "").strip()
    exam_type = request.form.get("exam_type", "")
    duration = request.form.get("duration_minutes", type=int)
    max_marks_raw = request.form.get("max_marks", "")
    creation_start = _parse_datetime(request.form.get("slot_creation_start", ""))
    creation_end = _parse_datetime(request.form.get("slot_creation_end", ""))
    booking_start = _parse_datetime(request.form.get("slot_booking_start", ""))
    booking_end = _parse_datetime(request.form.get("slot_booking_end", ""))
    examiner_ids = request.form.getlist("examiner_ids", type=int)
    examiner_ids = list(dict.fromkeys(examiner_ids))
    examiners = []
    try:
        max_marks = float(max_marks_raw)
    except (TypeError, ValueError):
        max_marks = 0

    exam_types = ("Viva", "Practical", "Project Demo", "Assessment")
    if not course:
        return "Select a valid course."
    if course.status != "Active" and (not exam.id or course.id != exam.course_id):
        return "Select an active course."
    if not name or exam_type not in exam_types:
        return "Enter an examination name and valid type."
    if not duration or duration <= 0 or max_marks <= 0:
        return "Duration and maximum marks must be greater than zero."
    if not all((creation_start, creation_end, booking_start, booking_end)):
        return "Enter all four timeline dates and times."
    if not creation_start <= creation_end <= booking_start <= booking_end:
        return "Set the timeline in order: slot creation, then student booking."
    if not examiner_ids:
        return "Assign at least one approved examiner."
    if examiner_ids:
        examiners = db.session.scalars(
            db.select(ExaminerProfile)
            .join(ExaminerProfile.user)
            .where(
                ExaminerProfile.id.in_(examiner_ids),
                ExaminerProfile.status == "Approved",
                User.active.is_(True),
            )
        ).all()
    if len(examiners) != len(examiner_ids):
        return "Only active, approved examiners can be assigned."

    if exam.id:
        selected_ids = {examiner.id for examiner in examiners}
        existing_ids = {examiner.id for examiner in exam.examiners}
        removed_ids = existing_ids - selected_ids
        if removed_ids and db.session.scalar(
            db.select(func.count(Slot.id)).where(
                Slot.exam_id == exam.id,
                Slot.examiner_id.in_(removed_ids),
            )
        ):
            return "An examiner with existing slots cannot be unassigned."

    exam.course = course
    exam.name = name
    exam.exam_type = exam_type
    exam.duration_minutes = duration
    exam.max_marks = max_marks
    exam.slot_creation_start = creation_start
    exam.slot_creation_end = creation_end
    exam.slot_booking_start = booking_start
    exam.slot_booking_end = booking_end
    exam.description = request.form.get("description", "").strip() or None
    exam.examiners = examiners
    return None
