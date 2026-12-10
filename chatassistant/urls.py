from django.urls import path
from . import views

app_name = 'chatassistant'

urlpatterns = [
    path('<int:visit_id>/', views.chat_view, name='chat'),
    path('<int:visit_id>/message/', views.chat_message, name='chat_message'),
]
