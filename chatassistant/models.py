"""
chatassistant.models
=====================
One ChatSession per Visit. collected_data is the FSM's working memory —
bot_logic.py reads/writes it turn by turn until intake is complete, at which
point views.py copies it onto the Visit's CaseSheet.
"""
from django.db import models


class ChatSession(models.Model):
    class InputChannel(models.TextChoices):
        TYPED = 'typed', 'Typed'
        VOICE = 'voice', 'Voice (Web Speech API)'

    visit = models.OneToOneField('visits.Visit', on_delete=models.CASCADE, related_name='chat_session')
    current_state = models.CharField(max_length=50, default='ASK_CHIEF_COMPLAINT')
    collected_data = models.JSONField(default=dict, blank=True)
    input_channel = models.CharField(max_length=10, choices=InputChannel.choices, default=InputChannel.TYPED)
    is_complete = models.BooleanField(default=False)
    started_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"ChatSession({self.visit}) @ {self.current_state}"


class ChatTurn(models.Model):
    """Transcript log — lets the doctor (or a judge) see exactly why the bot
    asked what it asked, i.e. the 'deterministic, explainable AI' pitch point
    (Blueprint Section 7)."""
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name='turns')
    state = models.CharField(max_length=50)
    bot_prompt = models.TextField()
    patient_reply = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
