"""
Usage: python manage.py seed_demo

Creates one account per role so the whole 'live demo flow' in Blueprint
Section 10, Slide 5 can be run immediately after `migrate`:
patient login -> voice/touch interview -> document scan -> doctor dashboard.
"""
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

User = get_user_model()

DEMO_DEPARTMENTS = [
    'General Medicine', 'Orthopedics', 'Pediatrics', 'Dermatology',
    'Cardiology', 'ENT',
]

DEMO_USERS = [
    ('demo_patient', 'patient', 'Ramesh', 'Kumar', None),
    ('demo_reception', 'receptionist', 'Sunita', 'Rao', None),
    # General Medicine
    ('demo_doctor', 'doctor', 'Anjali', 'Verma', 'General Medicine'),
    ('demo_doctor2', 'doctor', 'Rohit', 'Shetty', 'General Medicine'),
    # Orthopedics
    ('demo_doctor_ortho', 'doctor', 'Kavita', 'Nair', 'Orthopedics'),
    ('demo_doctor_ortho2', 'doctor', 'Arjun', 'Mehta', 'Orthopedics'),
    # Pediatrics
    ('demo_doctor_pedia1', 'doctor', 'Priya', 'Iyer', 'Pediatrics'),
    ('demo_doctor_pedia2', 'doctor', 'Sanjay', 'Gupta', 'Pediatrics'),
    # Dermatology
    ('demo_doctor_derma1', 'doctor', 'Neha', 'Joshi', 'Dermatology'),
    ('demo_doctor_derma2', 'doctor', 'Karan', 'Malhotra', 'Dermatology'),
    # Cardiology
    ('demo_doctor_cardio1', 'doctor', 'Ravi', 'Desai', 'Cardiology'),
    ('demo_doctor_cardio2', 'doctor', 'Meera', 'Pillai', 'Cardiology'),
    # ENT
    ('demo_doctor_ent1', 'doctor', 'Ajay', 'Kapoor', 'ENT'),
    ('demo_doctor_ent2', 'doctor', 'Divya', 'Menon', 'ENT'),
    ('demo_pharmacist', 'pharmacist', 'Vikram', 'Singh', None),
]

DEMO_PASSWORD = 'medisetu2026'


class Command(BaseCommand):
    help = "Seed departments (with at least 2 doctors each) plus a demo login per role (patient/receptionist/pharmacist) and a superuser."

    def handle(self, *args, **options):
        from accounts.models import Department

        departments = {}
        for name in DEMO_DEPARTMENTS:
            dept, created = Department.objects.get_or_create(name=name)
            departments[name] = dept
            if created:
                self.stdout.write(self.style.SUCCESS(f"created department: {name}"))

        for username, role, first, last, dept_name in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={'role': role, 'first_name': first, 'last_name': last, 'phone_number': '9999999999'},
            )
            user.set_password(DEMO_PASSWORD)
            user.role = role
            user.department = departments.get(dept_name) if dept_name else None
            user.save()
            status = 'created' if created else 'reset password for'
            dept_note = f" [{dept_name}]" if dept_name else ""
            self.stdout.write(self.style.SUCCESS(f"{status}: {username} / {DEMO_PASSWORD} ({role}){dept_note}"))

        if not User.objects.filter(is_superuser=True).exists():
            User.objects.create_superuser('admin', 'admin@medisetu.local', DEMO_PASSWORD)
            self.stdout.write(self.style.SUCCESS(f"created superuser: admin / {DEMO_PASSWORD}"))

        self.stdout.write(self.style.SUCCESS(
            "\nDemo flow (patient-led): log in as demo_patient -> Start visit -> Talk to MediSetu "
            "(try 'chest pain' as the chief complaint to see the adaptive branch + red-flag "
            "detection) -> Scan a document -> log in as demo_doctor -> open the visit."
            "\n\nDemo flow (receptionist-led): log in as demo_reception -> 'Start Visit (find "
            "patient)' -> search 'Ramesh' or register a new walk-in -> pick a department -> "
            "MediSetu auto-assigns the least-busy doctor in that department -> case sheet opens."
        ))
