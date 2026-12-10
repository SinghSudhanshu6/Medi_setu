from django.urls import path
from . import views

app_name = 'pharmacy'

urlpatterns = [
    path('queue/', views.queue, name='queue'),
    path('patient/<int:patient_id>/dispense/', views.dispense_patient, name='dispense_patient'),
    path('<int:item_id>/dispense/', views.dispense, name='dispense'),
]
