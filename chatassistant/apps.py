from django.apps import AppConfig


class ChatassistantConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'chatassistant'
    verbose_name = 'AI Chat Assistant (rule-based FSM)'
