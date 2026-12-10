from django.contrib import admin
from .models import ChatSession, ChatTurn


class ChatTurnInline(admin.TabularInline):
    model = ChatTurn
    extra = 0
    readonly_fields = ('state', 'bot_prompt', 'patient_reply', 'created_at')


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ('visit', 'current_state', 'input_channel', 'is_complete', 'updated_at')
    inlines = [ChatTurnInline]
