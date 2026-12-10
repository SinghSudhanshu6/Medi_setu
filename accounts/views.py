"""
accounts.views
==============
'Arrive & identify' step of the patient journey (Blueprint Section 3):
self-register / log in, pick language, see the read-aloud consent screen,
then land on the role-appropriate dashboard.
"""
from django.contrib.auth import login as auth_login, logout as auth_logout, authenticate, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from django.contrib import messages
from django.conf import settings
from django.utils import translation

from .forms import PatientSelfRegisterForm, StaffCreateForm, ReceptionistPatientRegisterForm, SetOwnPasswordForm
from .decorators import role_required
from .credentials import generate_username, generate_temp_password, build_qr_login_url, generate_qr_png
from .models import User, PatientLoginQRToken


def patient_register(request):
    """Patient self-registration — one of the three intake paths that all
    converge on the same CaseSheet (Blueprint Section 2).

    This page is reached before anyone is logged in, so there's no
    User.preferred_language yet to auto-activate — the only way a patient
    sees it in their own language is the same explicit switcher used on
    the login page (sets the LANGUAGE_COOKIE via django's set_language),
    so it's included here too."""
    if request.method == 'POST':
        form = PatientSelfRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Keep the account's saved language and the page-language
            # cookie in sync, so the very next request (the consent
            # screen) renders in the language they just picked even if
            # they never touched the switcher above.
            if user.preferred_language:
                translation.activate(user.preferred_language)
            auth_login(request, user)
            response = redirect('accounts:consent_screen')
            if user.preferred_language:
                response.set_cookie(settings.LANGUAGE_COOKIE_NAME, user.preferred_language)
            messages.success(request, "Welcome to MediSetu. Please review the consent screen next.")
            return response
    else:
        form = PatientSelfRegisterForm()
    return render(request, 'accounts/register.html', {
        'form': form, 'languages': User.Language.choices,
        'current_language': request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, request.LANGUAGE_CODE),
    })


def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)

            # Sync language: if the login page's language switcher set the
            # language cookie this visit (Django stores the choice in a
            # cookie, not the session, from django.views.i18n.set_language),
            # remember it on the profile so it follows the user next time;
            # otherwise fall back to whatever they'd saved before and
            # activate it for this response.
            cookie_lang = request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME)
            response = redirect('accounts:dashboard_router')
            if cookie_lang and cookie_lang != user.preferred_language:
                user.preferred_language = cookie_lang
                user.save(update_fields=['preferred_language'])
            elif not cookie_lang:
                translation.activate(user.preferred_language)
                response.set_cookie(settings.LANGUAGE_COOKIE_NAME, user.preferred_language)
            return response
    else:
        form = AuthenticationForm()
    return render(request, 'accounts/login.html', {
        'form': form, 'languages': User.Language.choices,
        'current_language': request.COOKIES.get(settings.LANGUAGE_COOKIE_NAME, request.LANGUAGE_CODE),
    })


@role_required(User.Role.RECEPTIONIST, User.Role.ADMIN)
def receptionist_register_patient(request):
    """Receptionist-assisted registration for walk-in patients who have no
    phone/app or can't fill the self-register form themselves (Blueprint
    Section 3, 'receptionist-assisted' intake path). Issues a temporary
    username/password the patient must change on first login."""
    if request.method == 'POST':
        form = ReceptionistPatientRegisterForm(request.POST)
        if form.is_valid():
            username = generate_username(User)
            temp_password = generate_temp_password()

            patient = User.objects.create_user(
                username=username,
                password=temp_password,
                first_name=form.cleaned_data['first_name'],
                last_name=form.cleaned_data['last_name'],
                phone_number=form.cleaned_data['phone_number'],
                date_of_birth=form.cleaned_data['date_of_birth'],
                preferred_language=form.cleaned_data['preferred_language'],
                is_low_literacy_mode=form.cleaned_data['is_low_literacy_mode'],
                role=User.Role.PATIENT,
                must_change_password=True,
                registered_by=request.user,
            )
            qr_token = PatientLoginQRToken.objects.create(user=patient)

            messages.success(request, f"Patient {patient.get_full_name()} registered.")
            return render(request, 'accounts/credentials_slip.html', {
                'patient': patient, 'username': username, 'temp_password': temp_password,
                'qr_token': qr_token,
            })
    else:
        form = ReceptionistPatientRegisterForm()
    return render(request, 'accounts/receptionist_register_patient.html', {'form': form})


def qr_login_image(request, token_id):
    """PNG for the QR printed on the token slip — encodes the one-time
    qr_login URL, not the credentials themselves."""
    qr_token = get_object_or_404(PatientLoginQRToken, id=token_id)
    url = build_qr_login_url(request, qr_token)
    png_bytes = generate_qr_png(url)
    return HttpResponse(png_bytes, content_type='image/png')


def qr_login(request, token):
    """Scanning the token-slip QR lands here: logs the patient straight in
    (no typing the temp username/password on a shared kiosk) and sends them
    to set their own password, same as any other must_change_password login."""
    qr_token = get_object_or_404(PatientLoginQRToken, token=token)
    if not qr_token.is_valid:
        messages.error(request, "This QR code has expired or already been used. Please log in with your username and password, or ask reception for a new slip.")
        return redirect('accounts:login')

    if request.user.is_authenticated and request.user != qr_token.user:
        auth_logout(request)

    user = qr_token.user
    qr_token.mark_used()
    user.backend = 'django.contrib.auth.backends.ModelBackend'
    auth_login(request, user)
    messages.success(request, "Logged in. Please set your own password to continue.")
    return redirect('accounts:change_password')


@login_required
def profile(request):
    """Show account details; passwords are never displayed."""
    return render(request, 'accounts/profile.html', {'profile_user': request.user})


@login_required
def change_password(request):
    """Reachable voluntarily from the patient dashboard, and forced by
    ForcePasswordChangeMiddleware for receptionist-issued temp passwords."""
    forced = request.user.must_change_password
    if request.method == 'POST':
        form = SetOwnPasswordForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            user.must_change_password = False
            user.save(update_fields=['must_change_password'])
            update_session_auth_hash(request, user)  # keep the user logged in
            messages.success(request, "Password updated.")
            return redirect('accounts:dashboard_router')
    else:
        form = SetOwnPasswordForm(request.user)
    return render(request, 'accounts/change_password.html', {'form': form, 'forced': forced})


@login_required
def consent_screen(request):
    """Read-aloud, plain-language consent screen (low-literacy support).
    On accept, this is what QRAccessGrant later formalises as a scoped,
    time-limited data-access consent (Blueprint Section 2 & 4).

    Only the receptionist has the authority to start a visit (Blueprint
    Section 3/9 role mapping) — a patient accepting consent here does not
    create one. This just records consent and drops them on their
    dashboard, which tells them to check in at reception."""
    if request.method == 'POST':
        messages.success(request, "Consent recorded. Please check in at the reception desk to start today's visit.")
        return redirect('visits:patient_dashboard')
    return render(request, 'accounts/consent.html')


@login_required
def dashboard_router(request):
    """Sends every role to its own dashboard (Blueprint Section 9: team role mapping
    maps 1:1 onto these five dashboards)."""
    role_redirect = {
        User.Role.PATIENT: 'visits:patient_dashboard',
        User.Role.RECEPTIONIST: 'visits:reception_queue',
        User.Role.DOCTOR: 'visits:doctor_queue',
        User.Role.PHARMACIST: 'pharmacy:queue',
        User.Role.ADMIN: 'accounts:admin_dashboard',
    }
    target = role_redirect.get(request.user.role, 'accounts:login')
    return redirect(target)


@login_required
def admin_dashboard(request):
    """Admin dashboard — system-wide view (Blueprint Section 5 architecture diagram)."""
    from visits.models import Visit
    from documents.models import PatientDocument
    from qraccess.models import QRAccessGrant

    context = {
        'total_visits_today': Visit.objects.today().count(),
        'priority_visits_today': Visit.objects.today().filter(casesheet__is_priority=True).count(),
        'total_documents': PatientDocument.objects.count(),
        'active_grants': QRAccessGrant.objects.active().count(),
        'total_users': User.objects.count(),
        'total_patients': User.objects.filter(role=User.Role.PATIENT).count(),
        'total_doctors': User.objects.filter(role=User.Role.DOCTOR).count(),
        'total_receptionists': User.objects.filter(role=User.Role.RECEPTIONIST).count(),
        'total_pharmacists': User.objects.filter(role=User.Role.PHARMACIST).count(),
        'recent_users': User.objects.order_by('-date_joined')[:5],
    }
    return render(request, 'accounts/admin_dashboard.html', context)


@staff_member_required
def staff_create(request):
    if request.method == 'POST':
        form = StaffCreateForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Staff account created.")
            return redirect('accounts:staff_create')
    else:
        form = StaffCreateForm()
    return render(request, 'accounts/staff_create.html', {'form': form})
