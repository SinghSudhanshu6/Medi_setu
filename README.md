# Medi_Setu

**AI-powered pre-consultation clinical history and document intelligence platform.**

MediSetu collects a patient's history before they walk into the consultation room. Patients describe their symptoms by typing or speaking, and an adaptive chatbot asks the right follow-up questions. Old prescriptions and reports are scanned and digitized with OCR. The doctor then receives one structured, editable case sheet that merges the chat answers with the patient's prior documents, and can finalize it, prescribe, and send the items straight to the pharmacy.

It is a runnable Django project with five roles: patient, receptionist, doctor, pharmacist and admin. It was built as a solo project.

## Features

| Feature | Where in the repo |
|---|---|
| 5-role architecture (patient / receptionist / doctor / pharmacist / admin) | `accounts/models.py` (`User.Role`) |
| One case sheet across three intake modes | `casesheet/models.py`, `visits/models.py` |
| Doctor review and edit before finalizing | `casesheet/views.py` (`edit_casesheet`, `finalize_casesheet`) |
| Structured prescription → pharmacy → bilingual PDF | `prescriptions/`, `pharmacy/`, `prescriptions/pdf_utils.py` |
| Consent-first, time-limited QR access | `qraccess/` (`QRAccessGrant`, 24-hour auto-expiry, revocable) |
| Voice-based multilingual input | `templates/chatassistant/chat.html` (Web Speech API) |
| Adaptive, SOCRATES-style follow-up questions | `chatassistant/bot_logic.py` (`BRANCHES` for chest pain, fever, abdominal pain) |
| Red-flag and emergency detection | `chatassistant/bot_logic.py` (`check_red_flags`), `medisetu/settings.py` (`RED_FLAG_RULES`), `CaseSheet.is_priority`, queue sort in `visits/models.py` (`priority_first`) |
| Medical document OCR and digitization | `documents/ocr_utils.py` (pytesseract + Pillow) |
| Chronological timeline of prior documents | `documents/views.py` (`document_timeline`), sorted by `document_date` |
| Structured summary generator | `casesheet/models.py` (`generate_structured_summary`), which merges case sheet fields with the OCR text of every linked document |

## Tech stack

- **Backend:** Django
- **OCR:** pytesseract + Pillow (requires the Tesseract binary)
- **PDFs:** ReportLab (bilingual prescription slips)
- **Voice input:** browser Web Speech API
- **Chatbot:** rule-based state machine, no LLM

## Setup

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Install Tesseract (needed for OCR)

pytesseract is only a wrapper, so the Tesseract binary must be installed separately:

```bash
# Debian/Ubuntu
sudo apt install tesseract-ocr

# macOS
brew install tesseract

# Windows: install from https://github.com/UB-Mannheim/tesseract/wiki
# then set TESSERACT_CMD in medisetu/settings.py to the .exe path
```

If Tesseract isn't installed, document upload still works. `ocr_utils.run_ocr()` degrades gracefully and stores a "please verify manually" note instead of crashing.

### Run the project

```bash
python manage.py makemigrations accounts visits casesheet chatassistant documents prescriptions pharmacy qraccess
python manage.py migrate
python manage.py seed_demo     # creates demo_patient / demo_reception / demo_doctor / demo_pharmacist + admin
python manage.py runserver
```

> Migration files are not committed to this repository. Run `makemigrations` before the first `migrate` on a fresh clone, and again any time you change a model.

### Demo accounts

Created by `seed_demo` for local use only. All accounts use the password `medisetu2026`.

| Role | Username |
|---|---|
| Patient | `demo_patient` |
| Receptionist | `demo_reception` |
| Doctor | `demo_doctor` |
| Pharmacist | `demo_pharmacist` |

> **Change the seed passwords and set `SECRET_KEY` and `DEBUG=0` before any real use.**

## Demo walkthrough

1. Log in as **demo_patient** → "Start today's visit" → accept consent (try the 🔊 read-aloud button).
2. Open **Talk to MediSetu** → type or speak a chief complaint. Try **"chest pain"** to see the adaptive SOCRATES-style branch (onset → character → radiation → associated symptoms). If you also mention breathlessness or sweating, the **red-flag detector** fires.
3. Open **Scan old documents** → upload any prescription or report image. OCR extracts the text, probable medicine names, and a best-guess date for the timeline.
4. Log out and log in as **demo_doctor**. The visit is in the queue, with red-flagged visits sorted to the top. Open it to see the **auto-generated structured summary** that merges the chat answers with the OCR'd documents. Edit and finalize the case sheet, then write a prescription. A **bilingual PDF slip** is generated (ReportLab) and the items are pushed to the pharmacy queue automatically.
5. Log in as **demo_pharmacist**, view the queue, and mark items as dispensed.
6. Back as **demo_patient**, generate a **consent QR** scoped to just the summary or just the documents. Note the 24-hour auto-expiry and the revoke button.

## Design choices

- **Rule-based state machine, not an LLM** (`chatassistant/bot_logic.py`). It is deterministic, auditable and works offline. Every `ChatTurn` is logged, so you can always see exactly why the bot asked what it asked.
- **OCR output never auto-applies to treatment.** It lands in `PatientDocument` and the merged summary as a draft. The doctor always reviews and finalizes the `CaseSheet`.
- **`bot_logic.py` is framework-light on purpose.** Swapping in a real LLM later only means changing `get_next_step()`, not any view or template.

## Roadmap

Not built yet:

- Real ABDM / ABHA login and FHIR push. `qraccess.QRAccessGrant` is the local equivalent for now.
- Abnormal lab-value flagging against real reference ranges.
- AYUSH / Dashavidha Pariksha history mode.
- Drug-interaction checking.
