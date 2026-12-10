from django.urls import path
from django.contrib.auth.views import LogoutView
from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.patient_register, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('dashboard/', views.dashboard_router, name='dashboard_router'),
    path('consent/', views.consent_screen, name='consent_screen'),
    path('staff/new/', views.staff_create, name='staff_create'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('receptionist/register-patient/', views.receptionist_register_patient, name='receptionist_register_patient'),
    path('profile/', views.profile, name='profile'),
    path('change-password/', views.change_password, name='change_password'),
    path('qr-login/<uuid:token>/', views.qr_login, name='qr_login'),
    path('qr-login/<int:token_id>/qr.png', views.qr_login_image, name='qr_login_image'),
]
