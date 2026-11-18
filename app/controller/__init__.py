from app.controller.auth import register_auth_routes
from app.controller.courses import register_courses_routes
from app.controller.dashboard import register_dashboard_routes
from app.controller.examiner_bookings import register_examiner_booking_routes
from app.controller.examiner_evaluations import register_examiner_evaluation_routes
from app.controller.examinations import register_examinations_routes
from app.controller.exam_phase import register_exam_phase_hooks
from app.controller.examiner_slots import register_examiner_slot_routes
from app.controller.people import register_people_routes
from app.controller.records import register_records_routes
from app.controller.rubrics import register_rubrics_routes
from app.controller.scheduling import register_scheduling_routes
from app.controller.slot_times import register_slot_times_routes
from app.controller.student_profile import register_student_profile_routes
from app.controller.student_examinations import register_student_examination_routes
from app.controller.student_bookings import register_student_booking_routes
from app.controller.student_dashboard import register_student_dashboard_routes
from app.controller.student_history import register_student_history_routes
from app.controller.results import register_result_routes


def register_controllers(app, user_datastore):
    register_exam_phase_hooks(app)
    register_auth_routes(app, user_datastore)
    register_dashboard_routes(app)
    register_examiner_booking_routes(app)
    register_examiner_evaluation_routes(app)
    register_courses_routes(app)
    register_examinations_routes(app)
    register_slot_times_routes(app)
    register_examiner_slot_routes(app)
    register_rubrics_routes(app)
    register_people_routes(app, user_datastore)
    register_scheduling_routes(app)
    register_records_routes(app)
    register_student_profile_routes(app)
    register_student_examination_routes(app)
    register_student_booking_routes(app)
    register_student_dashboard_routes(app)
    register_student_history_routes(app)
    register_result_routes(app)
