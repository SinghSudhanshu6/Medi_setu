from django.urls import path
from . import views

app_name = 'casesheet'

urlpatterns = [
    path('<int:visit_id>/edit/', views.edit_casesheet, name='edit'),
    path('<int:visit_id>/finalize/', views.finalize_casesheet, name='finalize'),
    path('<int:visit_id>/regenerate-summary/', views.regenerate_summary, name='regenerate_summary'),
]
