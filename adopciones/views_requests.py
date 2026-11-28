"""CRUD de solicitudes de adopción.

- ADOPTER: crea, edita y cancela SUS solicitudes pendientes.
- SHELTER_ADMIN: ve y aprueba/rechaza las solicitudes de SU refugio.
- ADMIN: ve todo y puede eliminar solicitudes.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms_requests import AdoptionRequestForm
from .models import Adoption, AdoptionRequest, Pet
from .permissions import ADOPTER, SHELTER_ADMIN, admin_required, check_can_manage_pet, is_admin, role_required


def _get_own_pending_request(request, pk):
    """Devuelve la solicitud solo si es del usuario y sigue pendiente."""
    adoption_request = get_object_or_404(AdoptionRequest, pk=pk)
    if adoption_request.user_id != request.user.id:
        raise PermissionDenied('Esta solicitud no es tuya.')
    if adoption_request.status != 'PENDING':
        raise PermissionDenied('Solo puedes modificar solicitudes pendientes.')
    return adoption_request


# CREATE (adoptante)
@role_required(ADOPTER)
def request_create(request, pet_id):
    pet = get_object_or_404(Pet, pk=pet_id)

    if pet.adoption_status != 'AVAILABLE':
        messages.error(request, f'{pet.name} ya no está disponible para adopción.')
        return redirect('pet_detail', pk=pet.id)

    if AdoptionRequest.objects.filter(user=request.user, pet=pet, status__in=['PENDING', 'APPROVED']).exists():
        messages.warning(request, f'Ya tienes una solicitud activa para {pet.name}.')
        return redirect('my_requests')

    form = AdoptionRequestForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        adoption_request = form.save(commit=False)
        adoption_request.user = request.user
        adoption_request.pet = pet
        adoption_request.save()
        messages.success(request, f'Tu solicitud para adoptar a {pet.name} fue enviada.')
        return redirect('my_requests')

    return render(request, 'adopciones/requests/request_form.html', {
        'form': form, 'pet': pet, 'title': f'Solicitar adopción de {pet.name}',
    })


# UPDATE (adoptante, solo pendientes)
@login_required
def request_update(request, pk):
    adoption_request = _get_own_pending_request(request, pk)
    form = AdoptionRequestForm(request.POST or None, instance=adoption_request)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Solicitud actualizada correctamente.')
        return redirect('my_requests')
    return render(request, 'adopciones/requests/request_form.html', {
        'form': form, 'pet': adoption_request.pet, 'title': 'Editar mi solicitud',
    })


# "DELETE" del adoptante = cancelar (se conserva el historial)
@login_required
@require_POST
def request_cancel(request, pk):
    adoption_request = _get_own_pending_request(request, pk)
    adoption_request.status = 'CANCELLED'
    adoption_request.save(update_fields=['status', 'updated_at'])
    messages.info(request, f'Cancelaste tu solicitud para {adoption_request.pet.name}.')
    return redirect('my_requests')


# READ (refugio / admin)
@role_required(SHELTER_ADMIN)
def shelter_requests(request):
    requests_qs = AdoptionRequest.objects.select_related('user', 'pet', 'pet__shelter').order_by('-request_date')
    if not is_admin(request.user):
        requests_qs = requests_qs.filter(pet__shelter=request.user.shelter)

    status = request.GET.get('status', '')
    if status:
        requests_qs = requests_qs.filter(status=status)

    return render(request, 'adopciones/requests/shelter_requests.html', {
        'requests': requests_qs,
        'status_choices': AdoptionRequest.STATUS_CHOICES,
    })


@role_required(SHELTER_ADMIN)
@require_POST
def request_approve(request, pk):
    adoption_request = get_object_or_404(AdoptionRequest.objects.select_related('pet'), pk=pk)
    pet = adoption_request.pet
    check_can_manage_pet(request.user, pet)

    if adoption_request.status != 'PENDING':
        messages.error(request, 'Solo se pueden aprobar solicitudes pendientes.')
        return redirect('shelter_requests')

    with transaction.atomic():
        adoption_request.status = 'APPROVED'
        adoption_request.save(update_fields=['status', 'updated_at'])
        Adoption.objects.create(request=adoption_request)
        pet.adoption_status = 'ADOPTED'
        pet.save(update_fields=['adoption_status'])
        # Las demás solicitudes pendientes de esa mascota se rechazan
        AdoptionRequest.objects.filter(pet=pet, status='PENDING').update(status='REJECTED')

    messages.success(request, f'Solicitud aprobada: {pet.name} fue adoptado por {adoption_request.user.username}.')
    return redirect('shelter_requests')


@role_required(SHELTER_ADMIN)
@require_POST
def request_reject(request, pk):
    adoption_request = get_object_or_404(AdoptionRequest.objects.select_related('pet'), pk=pk)
    check_can_manage_pet(request.user, adoption_request.pet)

    if adoption_request.status != 'PENDING':
        messages.error(request, 'Solo se pueden rechazar solicitudes pendientes.')
        return redirect('shelter_requests')

    adoption_request.status = 'REJECTED'
    adoption_request.save(update_fields=['status', 'updated_at'])
    messages.info(request, f'Solicitud de {adoption_request.user.username} rechazada.')
    return redirect('shelter_requests')


# DELETE definitivo (solo ADMIN)
@admin_required
def request_delete(request, pk):
    adoption_request = get_object_or_404(AdoptionRequest, pk=pk)
    if request.method == 'POST':
        adoption_request.delete()
        messages.success(request, 'Solicitud eliminada.')
        return redirect('shelter_requests')
    return render(request, 'adopciones/confirm_delete.html', {
        'object': adoption_request,
        'kind': 'la solicitud',
        'cancel_url': reverse('shelter_requests'),
    })
