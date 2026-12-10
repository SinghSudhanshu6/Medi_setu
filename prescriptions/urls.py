from django.urls import path
from . import views

app_name = 'prescriptions'

urlpatterns = [
    path('<int:visit_id>/new/', views.create_prescription, name='create'),
    path('<int:visit_id>/pdf/', views.prescription_pdf, name='pdf'),
    path('test/<int:test_id>/update-status/', views.update_test_status, name='update_test_status'),
]
