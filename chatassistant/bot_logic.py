"""
chatassistant.bot_logic
========================
The rule-based AI Chat Assistant's finite-state machine.

Blueprint Section 4 (Priority 2 — adaptive follow-up branches) and
Section 7 ("deterministic, explainable AI — not a black box"):

    "Extend STATES in bot_logic.py: when main_problem matches a small set
    (chest pain, fever, abdominal pain), branch into 2-3 extra ASK_ states
    (onset, character, radiation) before rejoining the main flow. No LLM
    needed — stay rule-based and deterministic, matching your existing
    design philosophy."

This module is intentionally framework-agnostic (no Django imports except
for reading RED_FLAG_RULES out of settings) so it can be unit-tested on its
own and so a real LLM call could later be swapped in behind the same
`get_next_step()` function without touching chatassistant.views or any
other app (see Anticipated Judge Questions, Section 11).

Design
------
STATES is a dict: state_name -> {
    'prompt': str | callable(data) -> str,
    'field': str | None,          # key in collected_data this state fills
    'next': str | callable(data) -> str,   # next state name
}

`branch_for_complaint()` implements the SOCRATES-style routing: once the
chief complaint is captured, it decides whether to detour into a symptom-
specific sub-flow before rejoining the common trunk at ASK_DURATION.
"""
from __future__ import annotations

from typing import Callable, Optional

TERMINAL_STATE = 'DONE'

# ---------------------------------------------------------------------------
# Adaptive branch definitions (Blueprint Section 4, Priority 2)
# ---------------------------------------------------------------------------
# Keyword -> ordered list of extra sub-states to insert before the trunk
# continues at ASK_DURATION. Each sub-state's answer is stored under
# collected_data['symptom_detail'][field_name]. Prompts are multilingual
# (en/hi/mr/bn) so the chat assistant asks its questions in whichever
# language the patient selected (Visit.language) — Blueprint Section 3/9,
# "in their own language".
BRANCHES = {
    'chest pain': {
        'label': 'chest_pain',
        'states': [
            ('ASK_CP_ONSET', {
                'en': "When did the chest pain start, and did it come on suddenly or gradually?",
                'hi': "\u0938\u0940\u0928\u0947 \u092e\u0947\u0902 \u0926\u0930\u094d\u0926 \u0915\u092c \u0936\u0941\u0930\u0942 \u0939\u0941\u0906, \u0914\u0930 \u0915\u094d\u092f\u093e \u092f\u0939 \u0905\u091a\u093e\u0928\u0915 \u0936\u0941\u0930\u0942 \u0939\u0941\u0906 \u092f\u093e \u0927\u0940\u0930\u0947-\u0927\u0940\u0930\u0947 \u092c\u0922\u093c\u093e?",
                'mr': "छातीत दुखणे कधी सुरू झाले आणि ते अचानक सुरू झाले की हळूहळू वाढले?",
                'bn': "বুকে ব্যথা কখন শুরু হয়েছে, এবং এটা কি হঠাৎ শুরু হয়েছে নাকি ধীরে ধীরে বেড়েছে?",
            }, 'onset'),
            ('ASK_CP_CHARACTER', {
                'en': "How would you describe the pain — sharp, dull, crushing, or burning?",
                'hi': "\u0926\u0930\u094d\u0926 \u0915\u0948\u0938\u093e \u0939\u0948 \u2014 \u0924\u0947\u091c\u093c, \u0939\u0932\u094d\u0915\u093e, \u0926\u092c\u093e\u0935 \u091c\u0948\u0938\u093e, \u092f\u093e \u091c\u0932\u0928 \u091c\u0948\u0938\u093e?",
                'mr': "वेदना कशा प्रकारच्या आहेत — तीक्ष्ण, हलक्या, दाबल्यासारख्या, की जळजळणाऱ्या?",
                'bn': "ব্যথাটা কেমন — তীক্ষ্ণ, মৃদু, চাপ দেওয়ার মতো, নাকি জ্বালাপোড়া?",
            }, 'character'),
            ('ASK_CP_RADIATION', {
                'en': "Does the pain spread to your arm, jaw, back, or stay in one place?",
                'hi': "\u0915\u094d\u092f\u093e \u0926\u0930\u094d\u0926 \u092c\u093e\u0902\u0939, \u091c\u092c\u0921\u093c\u0947 \u092f\u093e \u092a\u0940\u0920 \u0924\u0915 \u092b\u0948\u0932\u0924\u093e \u0939\u0948, \u092f\u093e \u090f\u0915 \u0939\u0940 \u091c\u0917\u0939 \u0930\u0939\u0924\u093e \u0939\u0948?",
                'mr': "वेदना हाता, जबडा, पाठीपर्यंत पसरतात की एकाच जागी राहतात?",
                'bn': "ব্যথা কি হাত, চোয়াল, পিঠ পর্যন্ত ছড়ায় নাকি একই জায়গায় থাকে?",
            }, 'radiation'),
            ('ASK_CP_ASSOCIATED', {
                'en': "Any breathlessness, sweating, or nausea along with the chest pain?",
                'hi': "\u0915\u094d\u092f\u093e \u0938\u0940\u0928\u0947 \u0915\u0947 \u0926\u0930\u094d\u0926 \u0915\u0947 \u0938\u093e\u0925 \u0938\u093e\u0902\u0938 \u0932\u0947\u0928\u0947 \u092e\u0947\u0902 \u0924\u0915\u0932\u0940\u092b\u093c, \u092a\u0938\u0940\u0928\u093e \u0906\u0928\u093e, \u092f\u093e \u091c\u0940 \u092e\u093f\u091a\u0932\u093e\u0928\u093e \u0939\u0948?",
                'mr': "छातीत दुखण्यासोबत श्वास घेण्यास त्रास, घाम येणे किंवा मळमळ होते का?",
                'bn': "বুকে ব্যথার সাথে শ্বাসকষ্ট, ঘাম, বা বমি বমি ভাব আছে কি?",
            }, 'associated_symptoms'),
        ],
    },
    'fever': {
        'label': 'fever',
        'states': [
            ('ASK_FEVER_PATTERN', {
                'en': "Is the fever continuous, or does it come and go (e.g. spikes in the evening)?",
                'hi': "\u0915\u094d\u092f\u093e \u092c\u0941\u0916\u093e\u0930 \u0932\u0917\u093e\u0924\u093e\u0930 \u0939\u0948 \u092f\u093e \u0906\u0924\u093e-\u091c\u093e\u0924\u093e \u0939\u0948 (\u091c\u0948\u0938\u0947 \u0936\u093e\u092e \u0915\u094b \u092c\u0922\u093c \u091c\u093e\u0924\u093e \u0939\u0948)?",
                'mr': "ताप सतत असतो की येतो-जातो (उदा. संध्याकाळी वाढतो)?",
                'bn': "জ্বর কি একটানা থাকে, নাকি আসে-যায় (যেমন সন্ধ্যায় বেড়ে যায়)?",
            }, 'pattern'),
            ('ASK_FEVER_ASSOCIATED', {
                'en': "Any chills, rash, body ache, or stiff neck along with the fever?",
                'hi': "\u0915\u094d\u092f\u093e \u092c\u0941\u0916\u093e\u0930 \u0915\u0947 \u0938\u093e\u0925 \u0920\u0902\u0921 \u0932\u0917\u0928\u093e, \u091a\u0915\u0924\u094d\u0924\u0947, \u0936\u0930\u0940\u0930 \u092e\u0947\u0902 \u0926\u0930\u094d\u0926, \u092f\u093e \u0917\u0930\u094d\u0926\u0928 \u0905\u0915\u0921\u093c\u0928\u093e \u0939\u0948?",
                'mr': "तापासोबत थंडी वाजणे, पुरळ, अंगदुखी किंवा मान आखडणे आहे का?",
                'bn': "জ্বরের সাথে ঠান্ডা লাগা, ফুসকুড়ি, গা ব্যথা, বা ঘাড় শক্ত হয়ে যাওয়া আছে কি?",
            }, 'associated_symptoms'),
        ],
    },
    'abdominal pain': {
        'label': 'abdominal_pain',
        'states': [
            ('ASK_ABD_LOCATION', {
                'en': "Which part of the abdomen hurts — upper, lower, left, right, or all over?",
                'hi': "\u092a\u0947\u091f \u0915\u0947 \u0915\u093f\u0938 \u0939\u093f\u0938\u094d\u0938\u0947 \u092e\u0947\u0902 \u0926\u0930\u094d\u0926 \u0939\u0948 \u2014 \u090a\u092a\u0930, \u0928\u0940\u091a\u0947, \u092c\u093e\u090f\u0902, \u0926\u093e\u090f\u0902, \u092f\u093e \u092a\u0942\u0930\u0947 \u092a\u0947\u091f \u092e\u0947\u0902?",
                'mr': "पोटाच्या कोणत्या भागात दुखते — वरच्या, खालच्या, डाव्या, उजव्या, की संपूर्ण पोटात?",
                'bn': "পেটের কোন অংশে ব্যথা — উপরে, নিচে, বামে, ডানে, নাকি পুরো পেটে?",
            }, 'location'),
            ('ASK_ABD_ONSET', {
                'en': "Did the pain start suddenly or build up gradually, and does anything make it worse?",
                'hi': "\u0915\u094d\u092f\u093e \u0926\u0930\u094d\u0926 \u0905\u091a\u093e\u0928\u0915 \u0936\u0941\u0930\u0942 \u0939\u0941\u0906 \u092f\u093e \u0927\u0940\u0930\u0947-\u0927\u0940\u0930\u0947 \u092c\u0922\u093c\u093e, \u0914\u0930 \u0915\u094d\u092f\u093e \u0915\u093f\u0938\u0940 \u091a\u0940\u091c\u093c \u0938\u0947 \u092f\u0939 \u092c\u0922\u093c \u091c\u093e\u0924\u093e \u0939\u0948?",
                'mr': "वेदना अचानक सुरू झाल्या की हळूहळू वाढल्या, आणि कशामुळे त्या वाढतात का?",
                'bn': "ব্যথা কি হঠাৎ শুরু হয়েছে নাকি ধীরে ধীরে বেড়েছে, এবং কিছুতে কি এটা বেড়ে যায়?",
            }, 'onset'),
            ('ASK_ABD_ASSOCIATED', {
                'en': "Any vomiting, blood in vomit/stool, or fever along with the pain?",
                'hi': "\u0915\u094d\u092f\u093e \u0926\u0930\u094d\u0926 \u0915\u0947 \u0938\u093e\u0925 \u0909\u0932\u094d\u091f\u0940, \u0909\u0932\u094d\u091f\u0940/\u092e\u0932 \u092e\u0947\u0902 \u0916\u0942\u0928, \u092f\u093e \u092c\u0941\u0916\u093e\u0930 \u0939\u0948?",
                'mr': "वेदनेसोबत उलटी, उलटी/मलामध्ये रक्त, किंवा ताप आहे का?",
                'bn': "ব্যথার সাথে বমি, বমি/মলে রক্ত, বা জ্বর আছে কি?",
            }, 'associated_symptoms'),
        ],
    },
}


def _matched_branch_key(chief_complaint: str) -> Optional[str]:
    text = (chief_complaint or '').lower()
    for keyword in BRANCHES:
        if keyword in text:
            return keyword
    return None


def _branch_queue(chief_complaint: str) -> list[tuple[str, str, str]]:
    key = _matched_branch_key(chief_complaint)
    return BRANCHES[key]['states'] if key else []


# ---------------------------------------------------------------------------
# Trunk states (Blueprint Section 2 — CaseSheet fields: chief complaint,
# symptoms, duration, allergies, meds, history, lifestyle)
# ---------------------------------------------------------------------------
TRUNK_ORDER = [
    'ASK_CHIEF_COMPLAINT',
    'BRANCH',                 # virtual — resolved dynamically, not shown to patient
    'ASK_DURATION',
    'ASK_ALLERGIES',
    'ASK_MEDICATIONS',
    'ASK_HISTORY',
    'ASK_LIFESTYLE',
    'DONE',
]

TRUNK_PROMPTS = {
    'en': {
        'ASK_CHIEF_COMPLAINT': "What's the main problem that brought you in today? You can speak or type.",
        'ASK_DURATION': "How long has this been going on?",
        'ASK_ALLERGIES': "Do you have any known allergies — medicines, food, or anything else?",
        'ASK_MEDICATIONS': "Are you currently taking any medicines regularly?",
        'ASK_HISTORY': "Any past medical conditions or surgeries we should know about (e.g. diabetes, BP, asthma)?",
        'ASK_LIFESTYLE': "Last one — do you smoke, drink alcohol, and what's your occupation?",
    },
    'hi': {
        'ASK_CHIEF_COMPLAINT': "\u0906\u091c \u0906\u092a\u0915\u094b \u092f\u0939\u093e\u0902 \u0932\u093e\u0928\u0947 \u0935\u093e\u0932\u0940 \u092e\u0941\u0916\u094d\u092f \u0938\u092e\u0938\u094d\u092f\u093e \u0915\u094d\u092f\u093e \u0939\u0948? \u0906\u092a \u092c\u094b\u0932\u0915\u0930 \u092f\u093e \u091f\u093e\u0907\u092a \u0915\u0930\u0915\u0947 \u092c\u0924\u093e \u0938\u0915\u0924\u0947 \u0939\u0948\u0902\u0964",
        'ASK_DURATION': "\u092f\u0939 \u0915\u092c \u0938\u0947 \u0939\u094b \u0930\u0939\u093e \u0939\u0948?",
        'ASK_ALLERGIES': "\u0915\u094d\u092f\u093e \u0906\u092a\u0915\u094b \u0915\u094b\u0908 \u090f\u0932\u0930\u094d\u091c\u0940 \u0939\u0948 \u2014 \u0926\u0935\u093e, \u0916\u093e\u0928\u093e, \u092f\u093e \u0915\u0941\u091b \u0914\u0930?",
        'ASK_MEDICATIONS': "\u0915\u094d\u092f\u093e \u0906\u092a \u0905\u092d\u0940 \u0915\u094b\u0908 \u0926\u0935\u093e \u0928\u093f\u092f\u092e\u093f\u0924 \u0930\u0942\u092a \u0938\u0947 \u0932\u0947 \u0930\u0939\u0947 \u0939\u0948\u0902?",
        'ASK_HISTORY': "\u0915\u094b\u0908 \u092a\u0941\u0930\u093e\u0928\u0940 \u092c\u0940\u092e\u093e\u0930\u0940 \u092f\u093e \u0938\u0930\u094d\u091c\u0930\u0940 (\u091c\u0948\u0938\u0947 \u0921\u093e\u092f\u0935\u093f\u091f\u0940\u091c\u093c, \u092c\u0940\u092a\u0940, \u0926\u092e\u093e) \u0939\u0941\u0908 \u0939\u094b?",
        'ASK_LIFESTYLE': "\u0906\u0916\u093f\u0930\u0940 \u0938\u0935\u093e\u0932 \u2014 \u0915\u094d\u092f\u093e \u0906\u092a \u0927\u0942\u0928\u094d\u0930\u092a\u093e\u0928/\u0936\u0930\u093e\u092c \u0915\u0930\u0924\u0947 \u0939\u0948\u0902, \u0914\u0930 \u0906\u092a\u0915\u093e \u0915\u093e\u092e-\u0927\u0902\u0927\u093e \u0915\u094d\u092f\u093e \u0939\u0948?",
    },
    'mr': {
        'ASK_CHIEF_COMPLAINT': "आज तुम्हाला इथे आणणारी मुख्य समस्या काय आहे? तुम्ही बोलून किंवा टाइप करून सांगू शकता.",
        'ASK_DURATION': "हे किती काळापासून होत आहे?",
        'ASK_ALLERGIES': "तुम्हाला कोणत्याही गोष्टींची अ‍ॅलर्जी आहे का — औषधे, अन्न किंवा इतर काही?",
        'ASK_MEDICATIONS': "तुम्ही सध्या नियमितपणे कोणतीही औषधे घेत आहात का?",
        'ASK_HISTORY': "काही जुने आजार किंवा शस्त्रक्रिया आहेत का ज्याबद्दल आम्हाला माहिती असावी (उदा. मधुमेह, बीपी, दमा)?",
        'ASK_LIFESTYLE': "शेवटचा प्रश्न — तुम्ही धूम्रपान करता का, दारू पिता का, आणि तुमचा व्यवसाय काय आहे?",
    },
    'bn': {
        'ASK_CHIEF_COMPLAINT': "আজ আপনাকে এখানে আনার প্রধান সমস্যা কী? আপনি বলে বা টাইপ করে জানাতে পারেন।",
        'ASK_DURATION': "এটা কতদিন ধরে হচ্ছে?",
        'ASK_ALLERGIES': "আপনার কি কোনো পরিচিত অ্যালার্জি আছে — ওষুধ, খাবার, বা অন্য কিছু?",
        'ASK_MEDICATIONS': "আপনি কি বর্তমানে নিয়মিত কোনো ওষুধ খাচ্ছেন?",
        'ASK_HISTORY': "আমাদের জানা দরকার এমন কোনো পুরনো অসুখ বা অস্ত্রোপচার আছে কি (যেমন ডায়াবেটিস, বিপি, হাঁপানি)?",
        'ASK_LIFESTYLE': "শেষ প্রশ্ন — আপনি কি ধূমপান করেন, মদ্যপান করেন, এবং আপনার পেশা কী?",
    },
}

TRUNK_FIELD = {
    'ASK_CHIEF_COMPLAINT': 'chief_complaint',
    'ASK_DURATION': 'duration',
    'ASK_ALLERGIES': 'allergies',
    'ASK_MEDICATIONS': 'current_medications',
    'ASK_HISTORY': 'past_history',
    'ASK_LIFESTYLE': 'lifestyle',
}


DONE_PROMPT = {
    'en': "Thanks — that's everything I need. Your history is ready for the doctor.",
    'hi': "\u0927\u0928\u094d\u092f\u0935\u093e\u0926 \u2014 \u092c\u0938 \u092f\u0939\u0940 \u091a\u093e\u0939\u093f\u090f \u0925\u093e\u0964 \u0906\u092a\u0915\u0940 \u091c\u093e\u0928\u0915\u093e\u0930\u0940 \u0921\u0949\u0915\u094d\u091f\u0930 \u0915\u0947 \u0932\u093f\u090f \u0924\u0948\u092f\u093e\u0930 \u0939\u0948\u0964",
    'mr': "धन्यवाद — एवढीच माहिती हवी होती. तुमचा इतिहास डॉक्टरांसाठी तयार आहे.",
    'bn': "ধন্যবাদ — এটুকুই দরকার ছিল। ডাক্তারের জন্য আপনার তথ্য প্রস্তুত।",
}
FALLBACK_PROMPT = {
    'en': "Could you tell me more?",
    'hi': "\u0915\u094d\u092f\u093e \u0906\u092a \u0925\u094b\u0921\u093c\u093e \u0914\u0930 \u092c\u0924\u093e \u0938\u0915\u0924\u0947 \u0939\u0948\u0902?",
    'mr': "तुम्ही थोडे अधिक सांगू शकाल का?",
    'bn': "আপনি কি একটু আরও বলতে পারবেন?",
}


def initial_state() -> str:
    return 'ASK_CHIEF_COMPLAINT'


def prompt_for(state: str, collected_data: dict, language: str = 'en') -> str:
    """Returns the exact question the bot asks in a given state, in the
    patient's chosen language (falls back to English for any prompt that
    hasn't been translated yet) — used both to render the chat widget and
    to log an auditable ChatTurn."""
    lang = language if language in TRUNK_PROMPTS else 'en'
    if state in TRUNK_PROMPTS[lang]:
        return TRUNK_PROMPTS[lang][state]
    if state in TRUNK_PROMPTS['en']:
        return TRUNK_PROMPTS['en'][state]
    for branch in BRANCHES.values():
        for state_name, prompt_i18n, _field in branch['states']:
            if state_name == state:
                return prompt_i18n.get(lang) or prompt_i18n['en']
    if state == TERMINAL_STATE:
        return DONE_PROMPT.get(lang) or DONE_PROMPT['en']
    return FALLBACK_PROMPT.get(lang) or FALLBACK_PROMPT['en']


def apply_answer(state: str, answer: str, collected_data: dict) -> dict:
    """Stores the patient's answer for the current state into collected_data.
    Returns the (mutated) collected_data dict."""
    collected_data.setdefault('symptom_detail', {})
    if state in TRUNK_FIELD:
        collected_data[TRUNK_FIELD[state]] = answer.strip()
    else:
        for branch in BRANCHES.values():
            for state_name, _prompt_i18n, field in branch['states']:
                if state_name == state:
                    collected_data['symptom_detail'][field] = answer.strip()
    if state == 'ASK_CHIEF_COMPLAINT':
        collected_data['_branch_queue'] = [s[0] for s in _branch_queue(answer)]
        collected_data['_branch_key'] = _matched_branch_key(answer)
    return collected_data


def next_state(current_state: str, collected_data: dict) -> str:
    """Deterministic state transition. This is the whole 'adaptive
    questioning' engine: after the chief complaint, if it matched a known
    symptom, detour through that symptom's sub-states before rejoining the
    trunk at ASK_DURATION."""
    if current_state == 'ASK_CHIEF_COMPLAINT':
        queue = collected_data.get('_branch_queue') or []
        if queue:
            return queue[0]
        return 'ASK_DURATION'

    # Inside a branch: pop the state we just answered, move to the next
    # queued sub-state, or rejoin the trunk.
    queue = collected_data.get('_branch_queue') or []
    if current_state in queue:
        remaining = queue[queue.index(current_state) + 1:]
        collected_data['_branch_queue'] = remaining
        if remaining:
            return remaining[0]
        return 'ASK_DURATION'

    if current_state in TRUNK_ORDER:
        idx = TRUNK_ORDER.index(current_state)
        return TRUNK_ORDER[idx + 1] if idx + 1 < len(TRUNK_ORDER) else TERMINAL_STATE

    return TERMINAL_STATE


def get_next_step(current_state: str, answer: str, collected_data: dict, language: str = 'en') -> dict:
    """Single entry point used by chatassistant.views: apply the patient's
    answer to `current_state`, compute the next state, and return the next
    prompt (in `language`) or a completion signal."""
    collected_data = apply_answer(current_state, answer, collected_data)
    nxt = next_state(current_state, collected_data)
    return {
        'state': nxt,
        'prompt': prompt_for(nxt, collected_data, language=language),
        'collected_data': collected_data,
        'is_complete': nxt == TERMINAL_STATE,
    }


# ---------------------------------------------------------------------------
# Red-flag / emergency detection (Blueprint Section 4, Priority 3)
# ---------------------------------------------------------------------------
def check_red_flags(collected_data: dict, rules: Optional[list] = None) -> tuple[bool, str]:
    """Rule/keyword check across chief complaint + duration + every branch
    answer collected so far. Returns (is_priority, human_readable_reason).
    `rules` defaults to settings.RED_FLAG_RULES so this stays swappable/
    testable without touching Django settings in unit tests.
    """
    if rules is None:
        from django.conf import settings
        rules = settings.RED_FLAG_RULES

    haystack_parts = [
        collected_data.get('chief_complaint', ''),
        collected_data.get('duration', ''),
    ]
    haystack_parts += list(collected_data.get('symptom_detail', {}).values())
    haystack = ' '.join(haystack_parts).lower()

    triggered = []
    for rule in rules:
        if 'all_of' in rule and all(kw in haystack for kw in rule['all_of']):
            triggered.append(' + '.join(rule['all_of']))
        if 'any_of' in rule and any(kw in haystack for kw in rule['any_of']):
            matched = [kw for kw in rule['any_of'] if kw in haystack]
            triggered.append(' or '.join(matched))

    if triggered:
        return True, "Red flag: " + "; ".join(triggered)
    return False, ''
