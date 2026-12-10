"""
visits.views
============
Reception queue and doctor queue both call Visit.objects.priority_first(),
so a red-flagged CaseSheet (chest pain + breathlessness etc.) jumps the
queue automatically — the live demo moment for Blueprint Section 4/10.
"""
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.contrib import messages

from accounts.models import User, Department
from accounts.decorators import role_required
from .models import Visit
from .services import start_visit_with_department, assign_doctor


@login_required
def patient_dashboard(request):
    """Only the receptionist has the authority to start a visit
    (start_visit_for_patient, below) — this view never creates one. If the
    patient's preferred_language has changed since the receptionist opened
    today's visit (e.g. they switch it on this dashboard), keep the AI chat
    assistant in sync with it rather than the stale value frozen in at
    check-in."""
    visit = Visit.objects.today().filter(patient=request.user).exclude(
        status=Visit.Status.CANCELLED
    ).order_by('-created_at').first()
    if visit and visit.language != request.user.preferred_language:
        visit.language = request.user.preferred_language
        visit.save(update_fields=['language'])
    casesheet = getattr(visit, 'casesheet', None) if visit else None
    return render(request, 'visits/patient_dashboard.html', {'visit': visit, 'casesheet': casesheet})


@login_required
def reception_queue(request):
    """Receptionist-assisted intake path + live waiting-room queue view.

    Two lists:
    - ``awaiting_checkin`` — patients who registered today (self-signup on
      their own phone, or a receptionist filling in a walk-in) but don't
      have a visit started for them yet. Without this, a self-registered
      patient is invisible here until someone thinks to search for them by
      name.
    - ``visits`` — everyone with an active visit today, in *any* stage
      (waiting, intake, ready, in consultation, diagnosed) — not just
      status=waiting — so a patient stays visible through their whole
      visit. They drop off both lists the moment the visit is completed
      (or cancelled)."""
    today = timezone.localdate()
    active_statuses = [
        Visit.Status.WAITING, Visit.Status.INTAKE_IN_PROGRESS,
        Visit.Status.READY_FOR_DOCTOR, Visit.Status.IN_CONSULTATION,
        Visit.Status.DIAGNOSED,
    ]
    visits = Visit.objects.today().filter(status__in=active_statuses).priority_first()

    checked_in_patient_ids = Visit.objects.today().filter(
        status__in=active_statuses
    ).values_list('patient_id', flat=True)
    awaiting_checkin = User.objects.filter(
        role=User.Role.PATIENT, date_joined__date=today,
    ).exclude(id__in=checked_in_patient_ids).order_by('-date_joined')

    today_registrations = Visit.objects.today().count()
    completed_today = Visit.objects.today().filter(status=Visit.Status.COMPLETED).count()
    return render(request, 'visits/reception_queue.html', {
        'visits': visits, 'awaiting_checkin': awaiting_checkin,
        'today_registrations': today_registrations, 'completed_today': completed_today,
    })


@role_required(User.Role.RECEPTIONIST, User.Role.ADMIN)
def patient_search(request):
    """Receptionist searches existing patients by name/phone/username
    before deciding whether to register a new one or start a visit for an
    existing one. With no search yet, show a handful of the most recently
    registered patients so a returning-patient visit can be started in one
    click without having to type anything."""
    query = request.GET.get('q', '').strip()
    results = []
    recent_patients = []
    if query:
        results = User.objects.filter(role=User.Role.PATIENT).filter(
            Q(first_name__icontains=query) | Q(last_name__icontains=query) |
            Q(phone_number__icontains=query) | Q(username__icontains=query)
        ).order_by('first_name')[:25]
    else:
        recent_patients = User.objects.filter(role=User.Role.PATIENT).order_by('-date_joined')[:6]
    return render(request, 'visits/patient_search.html', {
        'query': query, 'results': results, 'recent_patients': recent_patients,
    })


@role_required(User.Role.RECEPTIONIST, User.Role.ADMIN)
def start_visit_for_patient(request, patient_id):
    """Receptionist's 'Start Visit' authority: pick a department for a
    patient (new registration or found via search), see who's assigned in
    that department, optionally override the doctor, then start the visit.
    Lands on the visit detail page — filling the case sheet from there is
    optional, not forced."""
    from django.db.models import Count, Q as _Q
    patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
    departments = Department.objects.filter(is_active=True).annotate(
        doctor_count=Count('doctors', filter=_Q(doctors__role=User.Role.DOCTOR, doctors__is_active=True))
    ).prefetch_related('doctors')

    active_statuses = [
        Visit.Status.WAITING, Visit.Status.INTAKE_IN_PROGRESS,
        Visit.Status.READY_FOR_DOCTOR, Visit.Status.IN_CONSULTATION,
    ]
    today = timezone.localdate()
    departments_data = []
    for dept in departments:
        doctors = dept.doctors.filter(role=User.Role.DOCTOR, is_active=True).annotate(
            active_visit_count=Count(
                'doctor_visits',
                filter=_Q(doctor_visits__status__in=active_statuses) & _Q(doctor_visits__created_at__date=today),
            )
        ).order_by('active_visit_count', 'id')
        suggested = doctors.first()
        departments_data.append({
            'department': dept,
            'doctors': doctors,
            'suggested_id': suggested.id if suggested else None,
        })

    if request.method == 'POST':
        department_id = request.POST.get('department')
        doctor_id = request.POST.get('doctor')
        department = get_object_or_404(Department, id=department_id) if department_id else None

        if department and not department.doctors.filter(role=User.Role.DOCTOR, is_active=True).exists():
            messages.error(request, f"No doctors are set up in {department.name} yet. Ask an admin to assign one.")
            return render(request, 'visits/start_visit.html', {
                'patient': patient, 'departments_data': departments_data,
            })

        doctor = None
        if doctor_id:
            doctor = get_object_or_404(User, id=doctor_id, role=User.Role.DOCTOR, department=department)

        visit, assigned_doctor = start_visit_with_department(patient, department, request.user, doctor=doctor)
        if assigned_doctor:
            messages.success(
                request,
                f"Visit #{visit.token_number} started for {patient.get_full_name()} — "
                f"routed to Dr. {assigned_doctor.get_full_name()} ({department.name}). "
                f"You can fill the case sheet now or leave it for later."
            )
        else:
            messages.warning(request, f"Visit #{visit.token_number} started, but no department/doctor was assigned.")
        return redirect('visits:visit_detail', visit_id=visit.id)

    return render(request, 'visits/start_visit.html', {
        'patient': patient, 'departments_data': departments_data,
    })


@login_required
def doctor_queue(request):
    """Doctor opens a visit and sees a ready, editable history instead of
    starting from zero (Blueprint Section 3, 'Consult' step)."""
    visits = Visit.objects.today().filter(
        status=Visit.Status.READY_FOR_DOCTOR
    ).priority_first()
    in_progress = Visit.objects.today().filter(status=Visit.Status.IN_CONSULTATION, doctor=request.user)
    consulted_today = Visit.objects.today().filter(
        doctor=request.user, status__in=[Visit.Status.DIAGNOSED, Visit.Status.COMPLETED]
    ).count()
    priority_count = visits.filter(casesheet__is_priority=True).count()
    return render(request, 'visits/doctor_queue.html', {
        'visits': visits, 'in_progress': in_progress,
        'consulted_today': consulted_today, 'priority_count': priority_count,
    })


@login_required
def visit_detail(request, visit_id):
    visit = get_object_or_404(Visit, id=visit_id)
    casesheet = getattr(visit, 'casesheet', None)
    documents = visit.documents.all() if hasattr(visit, 'documents') else []

    # Patient fills the case sheet in their own preferred language
    # (casesheet.content_language); show it here in whoever is *viewing*
    # it's preferred language instead, so a doctor never has to read a
    # different patient's case sheet in a language they don't know.
    casesheet_fields = None
    casesheet_translated = False
    casesheet_source_language = casesheet_target_language = None
    show_original = request.GET.get('lang') == 'original'
    if casesheet:
        from casesheet.translation import get_display_fields, language_name
        casesheet_source_language = casesheet.content_language
        casesheet_target_language = getattr(request.user, 'preferred_language', 'en') or 'en'
        if show_original:
            casesheet_fields = {f: getattr(casesheet, f) for f in [
                'chief_complaint', 'symptoms', 'duration', 'allergies',
                'current_medications', 'past_history', 'lifestyle',
            ]}
        else:
            casesheet_fields, casesheet_translated = get_display_fields(casesheet, casesheet_target_language)
        casesheet_source_language_name = language_name(casesheet_source_language)
        casesheet_target_language_name = language_name(casesheet_target_language)
    else:
        casesheet_source_language_name = casesheet_target_language_name = None

    return render(request, 'visits/visit_detail.html', {
        'visit': visit, 'casesheet': casesheet, 'documents': documents,
        'casesheet_fields': casesheet_fields,
        'casesheet_translated': casesheet_translated,
        'casesheet_showing_original': show_original,
        'casesheet_source_language_name': casesheet_source_language_name,
        'casesheet_target_language_name': casesheet_target_language_name,
    })


@login_required
def begin_consultation(request, visit_id):
    visit = get_object_or_404(Visit, id=visit_id)
    visit.doctor = request.user
    visit.status = Visit.Status.IN_CONSULTATION
    visit.consultation_started_at = timezone.now()
    visit.save()
    return redirect('visits:visit_detail', visit_id=visit.id)


@login_required
def complete_visit(request, visit_id):
    visit = get_object_or_404(Visit, id=visit_id)
    visit.status = Visit.Status.COMPLETED
    visit.completed_at = timezone.now()
    visit.save()
    messages.success(request, f"Visit #{visit.token_number} marked complete.")
    return redirect('visits:doctor_queue')