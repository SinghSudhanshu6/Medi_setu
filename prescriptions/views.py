"""
prescriptions.views
====================
Doctor writes the prescription. On save the doctor explicitly chooses
what happens next via the `action` field on the submit button:

  - action="send_pharmacy": pushes every medicine into the pharmacist's
    queue (PharmacyQueueItem rows) so the pharmacist can start dispensing.
  - action="print": opens the PDF slip (browser print dialog) without
    touching the pharmacy queue.

Either action saves the prescription and marks the visit DIAGNOSED, since
the consultation itself is complete either way; the doctor can use one
button and then come back and use the other (e.g. print first, send to
pharmacy afterwards) — PharmacyQueueItem uses get_or_create so re-sending
never creates duplicates.
"""
from django import forms
from django.forms import inlineformset_factory
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages

from visits.models import Visit
from pharmacy.models import PharmacyQueueItem
from .models import Prescription, PrescriptionItem, LabTestOrder
from .pdf_utils import generate_prescription_pdf


class PrescriptionForm(forms.ModelForm):
    class Meta:
        model = Prescription
        fields = ['diagnosis', 'advice']
        widgets = {'advice': forms.Textarea(attrs={'rows': 3})}


PrescriptionItemFormSet = inlineformset_factory(
    Prescription, PrescriptionItem,
    fields=['medicine_name', 'dosage', 'frequency', 'duration_days', 'instructions'],
    extra=3, can_delete=True,
)

LabTestOrderFormSet = inlineformset_factory(
    Prescription, LabTestOrder,
    fields=['test_name', 'instructions'],
    extra=2, can_delete=True,
)


@login_required
def create_prescription(request, visit_id):
    visit = get_object_or_404(Visit, id=visit_id)
    prescription, _ = Prescription.objects.get_or_create(visit=visit, defaults={'doctor': request.user})

    if request.method == 'POST':
        form = PrescriptionForm(request.POST, instance=prescription)
        formset = PrescriptionItemFormSet(request.POST, instance=prescription, prefix='meds')
        test_formset = LabTestOrderFormSet(request.POST, instance=prescription, prefix='tests')
        action = request.POST.get('action', 'send_pharmacy')
        if form.is_valid() and formset.is_valid() and test_formset.is_valid():
            prescription = form.save(commit=False)
            prescription.doctor = request.user
            prescription.save()
            formset.save()
            test_formset.save()

            # Consultation is complete either way — mark the visit
            # DIAGNOSED so the prescription is visible to the patient.
            visit.status = Visit.Status.DIAGNOSED
            visit.save(update_fields=['status'])

            if action == 'print':
                messages.success(request, "Prescription saved — opening print view.")
                return redirect('prescriptions:pdf', visit_id=visit.id)

            # Default / "send_pharmacy": push every saved medicine into
            # the pharmacist's queue. get_or_create avoids duplicate
            # queue rows if the doctor sends the same prescription twice.
            for item in prescription.items.all():
                PharmacyQueueItem.objects.get_or_create(
                    prescription_item=item,
                    defaults={'status': PharmacyQueueItem.Status.PENDING},
                )
            messages.success(request, "Marked as Diagnosed — prescription sent to pharmacy.")
            return redirect('visits:visit_detail', visit_id=visit.id)
    else:
        form = PrescriptionForm(instance=prescription)
        formset = PrescriptionItemFormSet(instance=prescription, prefix='meds')
        test_formset = LabTestOrderFormSet(instance=prescription, prefix='tests')

    return render(request, 'prescriptions/create.html', {
        'visit': visit, 'form': form, 'formset': formset, 'test_formset': test_formset,
    })


@login_required
def prescription_pdf(request, visit_id):
    visit = get_object_or_404(Visit, id=visit_id)
    prescription = get_object_or_404(Prescription, visit=visit)
    pdf_bytes = generate_prescription_pdf(prescription)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="prescription_visit_{visit.token_number}.pdf"'
    return response


@login_required
def update_test_status(request, test_id):
    """Cycle a LabTestOrder through Ordered -> Sample collected -> Report
    ready, so the front desk/lab side can track that step separately from
    the pharmacy queue."""
    test = get_object_or_404(LabTestOrder, id=test_id)
    next_status = {
        LabTestOrder.Status.ORDERED: LabTestOrder.Status.SAMPLE_COLLECTED,
        LabTestOrder.Status.SAMPLE_COLLECTED: LabTestOrder.Status.REPORT_READY,
        LabTestOrder.Status.REPORT_READY: LabTestOrder.Status.REPORT_READY,
    }
    test.status = next_status[test.status]
    test.save(update_fields=['status', 'updated_at'])
    messages.success(request, f"{test.test_name}: {test.get_status_display()}.")
    return redirect('visits:visit_detail', visit_id=test.prescription.visit_id)
