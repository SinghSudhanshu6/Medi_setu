from collections import OrderedDict

from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from accounts.decorators import role_required
from accounts.models import User
from .models import PharmacyQueueItem


@role_required(User.Role.PHARMACIST)
def queue(request):
    pending_items = PharmacyQueueItem.objects.filter(
        status=PharmacyQueueItem.Status.PENDING
    ).select_related(
        'prescription_item__prescription__visit__patient',
        'prescription_item__prescription__doctor',
    ).order_by('added_at')

    patient_groups = OrderedDict()
    for item in pending_items:
        prescription = item.prescription_item.prescription
        visit = prescription.visit
        patient = visit.patient
        if patient.id not in patient_groups:
            patient_groups[patient.id] = {
                'patient': patient, 'visit': visit,
                'doctor': prescription.doctor, 'items': [],
            }
        patient_groups[patient.id]['items'].append(item.prescription_item)

    dispensed_today = PharmacyQueueItem.objects.filter(
        status=PharmacyQueueItem.Status.DISPENSED,
        dispensed_at__date=timezone.localdate(),
    ).values('prescription_item__prescription__visit__patient_id').distinct().count()

    out_of_stock = PharmacyQueueItem.objects.filter(
        status=PharmacyQueueItem.Status.OUT_OF_STOCK
    ).values('prescription_item__prescription__visit__patient_id').distinct().count()

    return render(request, 'pharmacy/queue.html', {
        'patient_groups': list(patient_groups.values()),
        'pending_patient_count': len(patient_groups),
        'dispensed_today': dispensed_today,
        'out_of_stock': out_of_stock,
    })


@role_required(User.Role.PHARMACIST)
def dispense_patient(request, patient_id):
    if request.method != 'POST':
        return redirect('pharmacy:queue')
    items = PharmacyQueueItem.objects.filter(
        status=PharmacyQueueItem.Status.PENDING,
        prescription_item__prescription__visit__patient_id=patient_id,
    )
    updated = items.update(
        status=PharmacyQueueItem.Status.DISPENSED,
        dispensed_by=request.user,
        dispensed_at=timezone.now(),
    )
    if updated:
        messages.success(request, f"Medicines for the patient have been marked as dispensed ({updated} medicine(s)).")
    else:
        messages.info(request, "No pending medicines were found for this patient.")
    return redirect('pharmacy:queue')


@role_required(User.Role.PHARMACIST)
def dispense(request, item_id):
    if request.method != 'POST':
        return redirect('pharmacy:queue')
    item = get_object_or_404(PharmacyQueueItem, id=item_id)
    item.status = PharmacyQueueItem.Status.DISPENSED
    item.dispensed_by = request.user
    item.dispensed_at = timezone.now()
    item.save(update_fields=['status', 'dispensed_by', 'dispensed_at'])
    return redirect('pharmacy:queue')
