"""
visits.services
================
Auto-assignment of a doctor when a receptionist starts a visit and picks a
department. Picks whichever doctor in that department currently has the
fewest active (not completed/cancelled) visits today — a simple load-balance
across "multiple doctors in the department" rather than always the first one.
"""
from django.conf import settings
from django.db.models import Count, Q

from .models import Visit


def assign_doctor(department):
    """Return the least-busy doctor in `department`, or None if the
    department has no doctors. 'Busy' = active visits today."""
    if department is None:
        return None

    User = settings.AUTH_USER_MODEL
    from django.apps import apps
    UserModel = apps.get_model(User)

    active_statuses = [
        Visit.Status.WAITING, Visit.Status.INTAKE_IN_PROGRESS,
        Visit.Status.READY_FOR_DOCTOR, Visit.Status.IN_CONSULTATION,
    ]

    doctors = (
        UserModel.objects.filter(role='doctor', department=department, is_active=True)
        .annotate(
            active_visit_count=Count(
                'doctor_visits',
                filter=Q(doctor_visits__status__in=active_statuses) & Q(doctor_visits__created_at__date=_today()),
            )
        )
        .order_by('active_visit_count', 'id')
    )
    return doctors.first()


def _today():
    from django.utils import timezone
    return timezone.localdate()


def start_visit_with_department(patient, department, receptionist, doctor=None):
    """Create (or reuse today's open) Visit for `patient`, tag it with
    `department`, and assign a doctor in that department — either the one
    the receptionist explicitly picked, or (if none given) the least-busy
    doctor in the department."""
    existing = Visit.objects.today().filter(patient=patient).exclude(
        status__in=[Visit.Status.COMPLETED, Visit.Status.CANCELLED]
    ).first()

    visit = existing or Visit.objects.create(
        patient=patient,
        language=patient.preferred_language,
        intake_mode=Visit.IntakeMode.RECEPTIONIST,
        receptionist=receptionist,
    )

    visit.department = department
    visit.receptionist = receptionist
    if visit.intake_mode != Visit.IntakeMode.RECEPTIONIST:
        visit.intake_mode = Visit.IntakeMode.RECEPTIONIST

    visit.doctor = doctor or assign_doctor(department)

    if visit.status == Visit.Status.WAITING:
        visit.status = Visit.Status.INTAKE_IN_PROGRESS

    visit.save()
    return visit, visit.doctor
