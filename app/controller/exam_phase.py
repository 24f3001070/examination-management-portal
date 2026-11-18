from datetime import datetime

from flask import request

from app.extensions import db
from app.models import Exam, ExamSlotTime, ExamStatusOverride
from app.utils.clock import app_now


def _scheduled_status(exam, now, exam_end):
    if exam_end is not None and now >= exam_end:
        return "Completed"
    if now < exam.slot_creation_start:
        return "Draft"
    if now < exam.slot_booking_start:
        return "Slot Creation"
    if now < exam.slot_booking_end:
        return "Booking Open"
    return "Closed"


def register_exam_phase_hooks(app):
    @app.before_request
    def synchronize_exam_phases():
        if request.endpoint == "static":
            return None

        exams = db.session.scalars(db.select(Exam)).all()
        if not exams:
            return None

        exam_ids = [exam.id for exam in exams]
        exam_end_times = {}
        for exam_id, slot_date, end_time in db.session.execute(
            db.select(ExamSlotTime.exam_id, ExamSlotTime.date, ExamSlotTime.end_time)
            .where(ExamSlotTime.exam_id.in_(exam_ids))
        ).all():
            exam_end = datetime.combine(slot_date, end_time)
            if exam_id not in exam_end_times or exam_end > exam_end_times[exam_id]:
                exam_end_times[exam_id] = exam_end

        overrides = {
            override.exam_id: override
            for override in db.session.scalars(
                db.select(ExamStatusOverride).where(
                    ExamStatusOverride.exam_id.in_(exam_ids)
                )
            ).all()
        }
        now = app_now()
        changed = False
        for exam in exams:
            exam_end = exam_end_times.get(exam.id)
            override = overrides.get(exam.id)
            scheduled_status = _scheduled_status(exam, now, exam_end)

            if (
                exam_end is not None
                and now >= exam_end
                and (override is None or override.changed_at <= exam_end)
            ):
                if override is not None:
                    db.session.delete(override)
                    changed = True
                status = "Completed"
            elif override is not None:
                boundaries = [
                    exam.slot_creation_start,
                    exam.slot_booking_start,
                    exam.slot_booking_end,
                ]
                if exam_end is not None:
                    boundaries.append(exam_end)
                next_boundary = min(
                    (boundary for boundary in boundaries if boundary > override.changed_at),
                    default=None,
                )
                if next_boundary is None or now < next_boundary:
                    status = override.status
                else:
                    db.session.delete(override)
                    changed = True
                    status = scheduled_status
            else:
                status = scheduled_status

            if exam.status != status:
                exam.status = status
                changed = True

        if changed:
            db.session.commit()
        return None
