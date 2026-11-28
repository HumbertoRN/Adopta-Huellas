"""CRUD de mascotas (ADMIN y SHELTER_ADMIN)."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import PetForm
from .models import Pet, PetImage
from .permissions import SHELTER_ADMIN, check_can_manage_pet, is_admin, role_required


def _save_primary_image(pet, image):
    """Guarda la imagen como principal y quita la marca a la anterior."""
    if not image:
        return
    with transaction.atomic():
        pet.images.filter(is_primary=True).update(is_primary=False)
        PetImage.objects.create(pet=pet, image=image, is_primary=True)


# READ: lista
@role_required(SHELTER_ADMIN)
def pet_list(request):
    pets = Pet.objects.select_related('shelter', 'species', 'breed').order_by('-created_at')
    if not is_admin(request.user):
        pets = pets.filter(shelter=request.user.shelter)

    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    if q:
        pets = pets.filter(Q(name__icontains=q) | Q(breed__name__icontains=q))
    if status:
        pets = pets.filter(adoption_status=status)

    page_obj = Paginator(pets, 10).get_page(request.GET.get('page'))
    return render(request, 'adopciones/pets/pet_list.html', {
        'page_obj': page_obj,
        'status_choices': Pet.ADOPTION_STATUS_CHOICES,
    })


# CREATE
@role_required(SHELTER_ADMIN)
def pet_create(request):
    form = PetForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        pet = form.save(commit=False)
        if not is_admin(request.user):
            pet.shelter = request.user.shelter
        pet.save()
        _save_primary_image(pet, form.cleaned_data.get('image'))
        messages.success(request, f'Mascota "{pet.name}" registrada correctamente.')
        return redirect('pet_list')
    return render(request, 'adopciones/pets/pet_form.html', {'form': form, 'title': 'Registrar mascota'})


# UPDATE
@role_required(SHELTER_ADMIN)
def pet_update(request, pk):
    pet = get_object_or_404(Pet, pk=pk)
    check_can_manage_pet(request.user, pet)  # valida en el servidor que sea de SU refugio

    form = PetForm(request.POST or None, request.FILES or None, instance=pet, user=request.user)
    if request.method == 'POST' and form.is_valid():
        pet = form.save()
        _save_primary_image(pet, form.cleaned_data.get('image'))
        messages.success(request, f'Mascota "{pet.name}" actualizada correctamente.')
        return redirect('pet_list')
    return render(request, 'adopciones/pets/pet_form.html', {
        'form': form, 'title': f'Editar a {pet.name}', 'pet': pet,
    })


# DELETE (GET muestra confirmación, POST elimina)
@role_required(SHELTER_ADMIN)
def pet_delete(request, pk):
    pet = get_object_or_404(Pet, pk=pk)
    check_can_manage_pet(request.user, pet)

    if request.method == 'POST':
        name = pet.name
        pet.delete()
        messages.success(request, f'Mascota "{name}" eliminada.')
        return redirect('pet_list')

    return render(request, 'adopciones/confirm_delete.html', {
        'object': pet,
        'kind': 'la mascota',
        'cancel_url': reverse('pet_list'),
        'warning': 'También se eliminarán sus fotos, solicitudes y favoritos.',
    })
