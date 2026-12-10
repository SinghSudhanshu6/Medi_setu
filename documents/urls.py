from django.urls import path
from . import views

app_name = 'documents'

urlpatterns = [
    path('<int:visit_id>/upload/', views.upload_document, name='upload'),
    path('<int:visit_id>/timeline/', views.document_timeline, name='timeline'),
    path('<int:doc_id>/reprocess/', views.reprocess_document, name='reprocess'),
    path('<int:doc_id>/delete/', views.delete_document, name='delete'),
]
