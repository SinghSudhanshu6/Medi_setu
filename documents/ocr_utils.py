"""OCR and lightweight medical-document structuring for MediSetu."""
from __future__ import annotations
import re
from datetime import datetime
from typing import Optional
from django.conf import settings

COMMON_MEDICINE_FRAGMENTS = [
    'paracetamol', 'ibuprofen', 'amoxicillin', 'azithromycin', 'cetirizine',
    'metformin', 'amlodipine', 'atorvastatin', 'omeprazole', 'pantoprazole',
    'aspirin', 'losartan', 'insulin', 'salbutamol', 'ciprofloxacin',
    'doxycycline', 'diclofenac', 'ranitidine', 'domperidone', 'levothyroxine',
]
DATE_PATTERNS = [r'\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b', r'\b(\d{4}-\d{2}-\d{2})\b']

def clean_ocr_text(text: str) -> str:
    text = (text or '').replace('\r\n', '\n').replace('\r', '\n')
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def _extract_dates(text: str) -> list[str]:
    found = []
    for pattern in DATE_PATTERNS:
        found.extend(re.findall(pattern, text))
    return found

def _best_guess_date(text: str) -> Optional[datetime.date]:
    for raw in _extract_dates(text):
        for fmt in ('%d/%m/%Y', '%d-%m-%Y', '%d/%m/%y', '%d-%m-%y', '%Y-%m-%d'):
            try:
                return datetime.strptime(raw, fmt).date()
            except ValueError:
                continue
    return None

def _extract_medicine_names(text: str) -> list[str]:
    lowered = text.lower()
    return sorted({name for name in COMMON_MEDICINE_FRAGMENTS if name in lowered})

def _extract_field(text: str, labels: list[str]) -> str:
    for label in labels:
        match = re.search(rf'(?im)^\s*{re.escape(label)}\s*[:\-]?\s*(.+?)\s*$', text)
        if match and match.group(1).strip():
            return match.group(1).strip()
    return ''

def _extract_regex(text: str, pattern: str) -> str:
    match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    return match.group(1).strip() if match else ''

def _extract_medicine_lines(text: str) -> list[str]:
    results = []
    for raw_line in text.splitlines():
        line = re.sub(r'^\s*[-•*\d.)]+\s*', '', raw_line).strip()
        if not line or len(line) < 3:
            continue
        lower = line.lower()
        looks_like_medicine = any(name in lower for name in COMMON_MEDICINE_FRAGMENTS)
        has_dose = bool(re.search(r'\b\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|iu)\b', lower))
        has_frequency = bool(re.search(r'\b(?:od|bd|tds|qid|sos|stat|once|twice|thrice|daily|morning|night)\b', lower))
        if looks_like_medicine or (has_dose and has_frequency):
            results.append(line)
    return results[:20]

def extract_medical_fields(text: str) -> dict:
    text = clean_ocr_text(text)
    fields = {
        'patient_name': _extract_field(text, ['Patient Name', 'Name', 'Patient']),
        'age': _extract_field(text, ['Age']),
        'gender': _extract_field(text, ['Gender', 'Sex']),
        'blood_pressure': _extract_field(text, ['Blood Pressure', 'BP']),
        'pulse': _extract_field(text, ['Pulse', 'Heart Rate', 'HR']),
        'temperature': _extract_field(text, ['Temperature', 'Temp']),
        'blood_sugar': _extract_field(text, ['Blood Sugar', 'Glucose', 'Sugar']),
        'diagnosis': _extract_field(text, ['Diagnosis', 'Impression', 'Assessment']),
        'chief_complaint': _extract_field(text, ['Chief Complaint', 'Complaint', 'Presenting Complaint']),
        'doctor': _extract_field(text, ['Doctor', 'Physician', 'Consultant']),
        'hospital': _extract_field(text, ['Hospital', 'Clinic', 'Medical Centre', 'Medical Center']),
    }
    if not fields['age']:
        fields['age'] = _extract_regex(text, r'\bage\s*[:\-]?\s*(\d{1,3}\s*(?:years?|yrs?)?)')
    if not fields['blood_pressure']:
        fields['blood_pressure'] = _extract_regex(text, r'\b(?:bp|blood pressure)\s*[:\-]?\s*(\d{2,3}\s*/\s*\d{2,3})')
    if not fields['temperature']:
        fields['temperature'] = _extract_regex(text, r'\b(?:temp|temperature)\s*[:\-]?\s*([0-9]{2}(?:\.[0-9])?\s*(?:°?c|f)?)')
    if not fields['pulse']:
        fields['pulse'] = _extract_regex(text, r'\b(?:pulse|hr|heart rate)\s*[:\-]?\s*(\d{2,3}\s*(?:bpm)?)')
    if not fields['blood_sugar']:
        fields['blood_sugar'] = _extract_regex(text, r'\b(?:blood sugar|glucose|sugar)\s*[:\-]?\s*([0-9]{2,4}\s*(?:mg/dl)?)')
    fields['medicines'] = _extract_medicine_lines(text)
    return fields

def format_medical_document(document_type: str, document_date, text: str, confidence_note: str = '') -> str:
    text = clean_ocr_text(text)
    fields = extract_medical_fields(text)
    lines = [f'--- {document_type.upper() if document_type else "MEDICAL DOCUMENT"} ---', f'Document date: {document_date or "Date not detected"}']
    basic = [
        ('Patient name', 'patient_name'), ('Age', 'age'), ('Gender', 'gender'),
        ('Hospital / Clinic', 'hospital'), ('Doctor', 'doctor'),
        ('Chief complaint', 'chief_complaint'), ('Diagnosis / Impression', 'diagnosis'),
        ('Blood pressure', 'blood_pressure'), ('Pulse', 'pulse'),
        ('Temperature', 'temperature'), ('Blood sugar / Glucose', 'blood_sugar'),
    ]
    any_field = False
    for label, key in basic:
        if fields.get(key):
            lines.append(f'{label}: {fields[key]}')
            any_field = True
    if fields['medicines']:
        lines.append('Medicines / prescription lines:')
        lines.extend(f'  - {medicine}' for medicine in fields['medicines'])
        any_field = True
    if not any_field:
        lines.append('Structured fields: No common labelled fields detected.')
    if confidence_note:
        lines.append(f'Verification note: {confidence_note}')
    lines.append('Raw OCR reference: retained in the uploaded document record.')
    return '\n'.join(lines)

def run_ocr(image_field) -> dict:
    try:
        import pytesseract
        from PIL import Image
        if getattr(settings, 'TESSERACT_CMD', None):
            pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
        image = Image.open(image_field).convert('L')
        raw_text = pytesseract.image_to_string(image)
    except Exception as exc:
        return {'extracted_text': '', 'extracted_medicine_names': [], 'document_date': None,
                'confidence_note': f'OCR unavailable on this machine ({exc.__class__.__name__}). Install tesseract-ocr and pytesseract, or enter details manually.',
                'structured_data': {}}
    raw_text = clean_ocr_text(raw_text)
    confidence_note = '' if len(raw_text) >= 25 else 'Low confidence — text looks short/garbled, please verify manually.'
    return {'extracted_text': raw_text,
            'extracted_medicine_names': _extract_medicine_names(raw_text),
            'document_date': _best_guess_date(raw_text),
            'confidence_note': confidence_note,
            'structured_data': extract_medical_fields(raw_text)}
