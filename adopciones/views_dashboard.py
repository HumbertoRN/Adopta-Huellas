from django.shortcuts import render
from django.urls import reverse

from .models import Adoption, AdoptionRequest, Breed, Pet, Shelter, Species, User
from .permissions import SHELTER_ADMIN, is_admin, role_required


@role_required(SHELTER_ADMIN)
def dashboard(request):
    admin = is_admin(request.user)

    pets = Pet.objects.all()
    requests_qs = AdoptionRequest.objects.select_related('user', 'pet')
    adoptions = Adoption.objects.all()
    if not admin:
        shelter = request.user.shelter
        pets = pets.filter(shelter=shelter)
        requests_qs = requests_qs.filter(pet__shelter=shelter)
        adoptions = adoptions.filter(request__pet__shelter=shelter)

    cards = [
        {'label': 'Mascotas registradas', 'value': pets.count(), 'icon': '🐾', 'href': reverse('pet_list')},
        {'label': 'Disponibles', 'value': pets.filter(adoption_status='AVAILABLE').count(), 'icon': '🏠', 'href': reverse('pet_list')},
        {'label': 'Adoptadas', 'value': pets.filter(adoption_status='ADOPTED').count(), 'icon': '❤️', 'href': reverse('pet_list')},
        {'label': 'Solicitudes pendientes', 'value': requests_qs.filter(status='PENDING').count(), 'icon': '📋', 'href': reverse('shelter_requests')},
        {'label': 'Solicitudes totales', 'value': requests_qs.count(), 'icon': '📨', 'href': reverse('shelter_requests')},
        {'label': 'Adopciones concretadas', 'value': adoptions.count(), 'icon': '✅', 'href': reverse('shelter_requests')},
    ]
    if admin:
        cards += [
            {'label': 'Usuarios', 'value': User.objects.count(), 'icon': '👤', 'href': reverse('user_list')},
            {'label': 'Refugios', 'value': Shelter.objects.count(), 'icon': '🏢', 'href': reverse('catalog_list', args=['shelters'])},
            {'label': 'Especies', 'value': Species.objects.count(), 'icon': '🐕', 'href': reverse('catalog_list', args=['species'])},
            {'label': 'Razas', 'value': Breed.objects.count(), 'icon': '🏷️', 'href': reverse('catalog_list', args=['breeds'])},
        ]

    return render(request, 'adopciones/dashboard.html', {
        'cards': cards,
        'recent_requests': requests_qs.order_by('-request_date')[:5],
        'title': 'Panel de administración' if admin else f'Dashboard de {request.user.shelter.name}',
    })
