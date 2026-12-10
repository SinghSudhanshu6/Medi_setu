"""
casesheet.symptom_data
========================
Preseeded "main problem" -> "common symptoms" lookup used by the *manual*
case sheet form (templates/casesheet/edit.html). The patient picks a main
problem from a dropdown (or types their own via "Other"), and the page
shows a matching checklist of symptoms to tick — plus a free-text box for
anything not listed. Mirrors chatassistant.bot_logic.BRANCHES so the
self-fill and AI-chat paths land on comparable structured data.
"""

MAIN_PROBLEMS = [
    "Fever",
    "Cough / Cold",
    "Chest pain",
    "Abdominal pain / Stomach pain",
    "Headache",
    "Body ache / Joint pain",
    "Vomiting / Nausea",
    "Diarrhea / Loose motions",
    "Skin rash / Itching",
    "Breathlessness",
    "Injury / Wound",
    "Dizziness",
    "Other",
]

# main problem (as it will appear in chief_complaint) -> list of common symptoms
PROBLEM_SYMPTOMS = {
    "Fever": ["Chills", "Body ache", "Sweating", "Headache", "Loss of appetite", "Weakness"],
    "Cough / Cold": ["Runny nose", "Sore throat", "Sneezing", "Congestion", "Fever", "Fatigue"],
    "Chest pain": ["Breathlessness", "Sweating", "Nausea", "Pain spreading to arm/jaw", "Palpitations"],
    "Abdominal pain / Stomach pain": ["Acidity", "Nausea", "Vomiting", "Bloating", "Loss of appetite", "Constipation", "Diarrhea", "Fever"],
    "Headache": ["Nausea", "Sensitivity to light", "Dizziness", "Blurred vision", "Neck stiffness"],
    "Body ache / Joint pain": ["Swelling", "Stiffness", "Fever", "Redness", "Difficulty moving"],
    "Vomiting / Nausea": ["Abdominal pain", "Fever", "Diarrhea", "Loss of appetite", "Dizziness"],
    "Diarrhea / Loose motions": ["Abdominal pain", "Vomiting", "Fever", "Dehydration/thirst", "Blood in stool"],
    "Skin rash / Itching": ["Redness", "Swelling", "Itching", "Fever", "Blisters"],
    "Breathlessness": ["Chest pain", "Wheezing", "Cough", "Swelling in legs", "Palpitations"],
    "Injury / Wound": ["Swelling", "Bleeding", "Bruising", "Difficulty moving", "Pain"],
    "Dizziness": ["Nausea", "Headache", "Blurred vision", "Fainting", "Palpitations"],
}
