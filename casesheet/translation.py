"""
casesheet.translation
======================
Patients fill their case sheet in their own preferred language
(Visit.language, snapshotted onto CaseSheet.content_language). A doctor who
doesn't read that language shouldn't have to — this module renders the
same free-text fields in *the viewing user's* preferred_language instead.

Design choices, matching the rest of this project's "AI is assistive, never
autonomous" stance (see CaseSheet.generate_structured_summary, OCR module):
  * The original patient wording is never overwritten. Translation only
    ever produces a separate, cached CaseSheetTranslation row.
  * If translation fails (no network, library missing, unsupported
    language pair, etc.) we fall back to showing the original text rather
    than hiding the case sheet or raising — a doctor seeing the patient's
    own words is always better than seeing nothing.
  * Callers get back a flag saying whether what they received is actually
    translated, so templates can show a "Translated from Hindi — view
    original" notice rather than silently presenting a translation as if
    it were the patient's own words.
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

TRANSLATABLE_FIELDS = [
    'chief_complaint', 'symptoms', 'duration', 'allergies',
    'current_medications', 'past_history', 'lifestyle',
]

LANGUAGE_NAMES = {
    'en': 'English',
    'hi': 'Hindi',
    'mr': 'Marathi',
    'bn': 'Bengali',
}


def language_name(code: str) -> str:
    return LANGUAGE_NAMES.get(code, code)


def _translate_text(text: str, source: str, target: str) -> str | None:
    """Translate one string. Returns None (rather than raising) if the
    translation backend can't be used, so callers can fall back cleanly."""
    if not text or not text.strip():
        return text
    try:
        from deep_translator import GoogleTranslator
        return GoogleTranslator(source=source, target=target).translate(text)
    except Exception:
        logger.warning(
            "CaseSheet translation unavailable (%s -> %s); showing original text instead.",
            source, target,
        )
        return None


def get_display_fields(casesheet, target_language: str):
    """Return (fields_dict, was_translated) for `casesheet`, rendered for
    someone whose preferred language is `target_language`.

    fields_dict always has all of TRANSLATABLE_FIELDS. was_translated is
    False whenever we're just handing back the patient's original text
    (same language, or translation wasn't available) — templates use that
    to decide whether to show a "translated" notice.
    """
    from .models import CaseSheetTranslation

    source_language = casesheet.content_language or 'en'
    originals = {f: getattr(casesheet, f) for f in TRANSLATABLE_FIELDS}

    if not target_language or source_language == target_language:
        return originals, False

    translation, created = CaseSheetTranslation.objects.get_or_create(
        casesheet=casesheet, language=target_language
    )
    stale = created or translation.source_updated_at != casesheet.updated_at

    if stale:
        translated_any = False
        for field in TRANSLATABLE_FIELDS:
            result = _translate_text(originals[field], source_language, target_language)
            if result is not None:
                setattr(translation, field, result)
                translated_any = True
            else:
                # Translation backend down for this field — keep whatever
                # we last had cached (better than blanking it out).
                setattr(translation, field, getattr(translation, field) or originals[field])
        if translated_any:
            translation.source_updated_at = casesheet.updated_at
            translation.save()
        else:
            # Nothing translated at all (e.g. library not installed) —
            # don't cache a bogus "translation" that's really just the
            # original text; just show the original directly.
            return originals, False

    return {f: getattr(translation, f) for f in TRANSLATABLE_FIELDS}, True
