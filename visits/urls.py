from django.urls import path
from . import views

app_name = 'visits'

urlpatterns = [
    path('patient/', views.patient_dashboard, name='patient_dashboard'),
    path('reception/', views.reception_queue, name='reception_queue'),
    path('reception/search/', views.patient_search, name='patient_search'),
    path('reception/<int:patient_id>/start/', views.start_visit_for_patient, name='start_visit_for_patient'),
    path('doctor/', views.doctor_queue, name='doctor_queue'),
    path('<int:visit_id>/', views.visit_detail, name='visit_detail'),
    path('<int:visit_id>/begin-consultation/', views.begin_consultation, name='begin_consultation'),
    path('<int:visit_id>/complete/', views.complete_visit, name='complete_visit'),
]
