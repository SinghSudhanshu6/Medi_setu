"""
chatassistant.views
====================
Renders the chat widget (voice + typed, Blueprint Section 4 Priority 4:
"Add browser Web Speech API voice input as an alternate channel into the
same bot_logic.py flow") and exposes a small JSON endpoint the widget polls
turn by turn. On completion, writes collected_data onto the visit's
CaseSheet, runs red-flag detection, regenerates the Module C structured
summary, and marks the visit READY_FOR_DOCTOR.
"""
import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404
from django.views.decorators.http import require_POST

from visits.models import Visit
from casesheet.models import CaseSheet
from . import bot_logic
from .models import ChatSession, ChatTurn


@login_required
def chat_view(request, visit_id):
    visit = get_object_or_404(Visit, id=visit_id)
    # Defensive sync: Visit.language is normally kept current by
    # visits.patient_dashboard, but re-check here too in case this view is
    # ever reached without going through that flow (e.g. a bookmarked/shared
    # link), so the assistant never asks its questions in the wrong
    # language for the patient currently logged in.
    if visit.patient_id == request.user.id and visit.language != request.user.preferred_language:
        visit.language = request.user.preferred_language
        visit.save(update_fields=['language'])
    session, created = ChatSession.objects.get_or_create(
        visit=visit, defaults={'current_state': bot_logic.initial_state()}
    )
    if created:
        ChatTurn.objects.create(
            session=session, state=session.current_state,
            bot_prompt=bot_logic.prompt_for(session.current_state, session.collected_data, language=visit.language),
        )
    visit.intake_mode = Visit.IntakeMode.AI_CHAT
    visit.status = Visit.Status.INTAKE_IN_PROGRESS
    visit.save(update_fields=['intake_mode', 'status'])

    turns = session.turns.all()
    return render(request, 'chatassistant/chat.html', {
        'visit': visit, 'session': session, 'turns': turns,
        'is_complete': session.is_complete,
    })


@require_POST
@login_required
def chat_message(request, visit_id):
    """AJAX endpoint. Body: {"answer": "<patient reply, typed or ASR transcript>",
    "channel": "typed"|"voice"}. Returns the next bot prompt as JSON."""
    visit = get_object_or_404(Visit, id=visit_id)
    session = get_object_or_404(ChatSession, visit=visit)

    if session.is_complete:
        return JsonResponse({'is_complete': True, 'prompt': bot_logic.prompt_for('DONE', session.collected_data, language=visit.language)})

    body = json.loads(request.body or '{}')
    answer = (body.get('answer') or '').strip()
    channel = body.get('channel', 'typed')
    if channel == 'voice':
        session.input_channel = ChatSession.InputChannel.VOICE

    if not answer:
        return JsonResponse({'error': "I didn't catch that — could you repeat it?"}, status=400)

    prior_state = session.current_state
    result = bot_logic.get_next_step(prior_state, answer, session.collected_data, language=visit.language)

    ChatTurn.objects.filter(session=session, state=prior_state, patient_reply='').update(patient_reply=answer)
    session.current_state = result['state']
    session.collected_data = result['collected_data']
    session.is_complete = result['is_complete']
    session.save()

    if not session.is_complete:
        ChatTurn.objects.create(session=session, state=session.current_state, bot_prompt=result['prompt'])
    else:
        _finalize_intake(visit, session)

    return JsonResponse({
        'prompt': result['prompt'],
        'is_complete': session.is_complete,
        'state': session.current_state,
    })


def _finalize_intake(visit, session):
    """Copies the FSM's collected_data onto the CaseSheet, runs red-flag
    detection, regenerates the Module C summary, and pushes the visit into
    the doctor's queue."""
    data = session.collected_data
    casesheet, _ = CaseSheet.objects.get_or_create(
        visit=visit, defaults={'content_language': visit.language}
    )
    casesheet.chief_complaint = data.get('chief_complaint', '')
    casesheet.duration = data.get('duration', '')
    casesheet.allergies = data.get('allergies', '')
    casesheet.current_medications = data.get('current_medications', '')
    casesheet.past_history = data.get('past_history', '')
    casesheet.lifestyle = data.get('lifestyle', '')

    symptom_detail = data.get('symptom_detail', {})
    if symptom_detail:
        casesheet.symptoms = "; ".join(f"{k}: {v}" for k, v in symptom_detail.items())

    casesheet.source_mode = 'ai_chat'

    is_priority, reason = bot_logic.check_red_flags(data)
    casesheet.is_priority = is_priority
    casesheet.red_flag_reasons = reason
    casesheet.save()
    casesheet.generate_structured_summary()

    visit.status = Visit.Status.READY_FOR_DOCTOR
    visit.save(update_fields=['status'])