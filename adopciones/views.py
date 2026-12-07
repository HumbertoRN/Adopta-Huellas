from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .estadisticas import productos_por_resurtir, resumen_mascotas, resumen_solicitudes, resumen_tienda
from .forms import (
    AdoptionRequestForm, BreedForm, PetForm, RegisterForm, ShelterForm, SpeciesForm, UserRoleForm,
)
from .models import Adoption, AdoptionRequest, Breed, Pet, PetImage, Shelter, Species, User
from .permissions import (
    ADOPTER, SHELTER_ADMIN, admin_required, check_can_manage_pet, is_admin, role_required,
)


# ===== Público y login =====

# Catálogo de mascotas
def home(request):

    query = request.GET.get('q')
    species_id = request.GET.get('species')

    pets = Pet.objects.select_related(
        'shelter', 'species', 'breed'
    ).filter(
        adoption_status='AVAILABLE'
    ).order_by('-created_at')

    # Búsqueda
    if query:
        pets = pets.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query)
        )

    # Filtro por especie
    if species_id:
        pets = pets.filter(
            species__id=species_id
        )

    # Paginación
    paginator = Paginator(pets, 6)

    page_number = request.GET.get('page')

    page_obj = paginator.get_page(page_number)

    species = Species.objects.all()

    return render(request, 'adopciones/home.html', {
        'page_obj': page_obj,
        'species': species,
    })


# Detalle de mascota
def pet_detail(request, pk):
    pet = get_object_or_404(Pet, pk=pk)

    return render(request, 'adopciones/pet_detail.html', {
        'pet': pet
    })


# Registro
def register(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Cuenta creada. Entraste como {user.username}.')
            return redirect('home')
    else:
        form = RegisterForm()

    return render(request, 'adopciones/register.html', {'form': form})


# Login
def login_view(request):
    error = None

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(request, username=username, password=password)

        if user:
            login(request, user)
            messages.success(request, f'Sesión iniciada como {user.username}.')
            next_url = request.GET.get('next')
            if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}):
                return redirect(next_url)
            return redirect('home')

        error = 'Usuario o contraseña incorrectos'

    return render(request, 'adopciones/login.html', {'error': error})


# Logout
@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'Cerraste sesión.')
    return redirect('home')


# Mis solicitudes
@login_required
def my_requests(request):
    requests = AdoptionRequest.objects.filter(
        user=request.user
    ).select_related('pet').order_by('-request_date')

    return render(request, 'adopciones/my_requests.html', {
        'requests': requests
    })


# ===== Dashboard =====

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

    mascotas = resumen_mascotas(pets)
    solicitudes = resumen_solicitudes(requests_qs)
    cards = [
        {'label': 'Mascotas registradas', 'value': mascotas['total'], 'icon': 'huella', 'href': reverse('pet_list')},
        {'label': 'Disponibles', 'value': mascotas['disponibles'], 'icon': 'casa', 'href': reverse('pet_list') + '?status=AVAILABLE'},
        {'label': 'Adoptadas', 'value': mascotas['adoptadas'], 'icon': 'corazon', 'href': reverse('pet_list') + '?status=ADOPTED'},
        {'label': 'Solicitudes pendientes', 'value': solicitudes['pendientes'], 'icon': 'lista', 'href': reverse('shelter_requests') + '?status=PENDING'},
        {'label': 'Solicitudes totales', 'value': solicitudes['total'], 'icon': 'enviado', 'href': reverse('shelter_requests')},
        {'label': 'Adopciones concretadas', 'value': adoptions.count(), 'icon': 'check', 'href': reverse('shelter_requests')},
    ]

    tienda_cards = []
    por_resurtir = []
    if admin:
        cards += [
            {'label': 'Usuarios registrados', 'value': User.objects.count(), 'icon': 'usuarios', 'href': reverse('user_list')},
            {'label': 'Refugios', 'value': Shelter.objects.count(), 'icon': 'edificio', 'href': reverse('catalog_list', args=['shelters'])},
            {'label': 'Especies', 'value': Species.objects.count(), 'icon': 'capas', 'href': reverse('catalog_list', args=['species'])},
            {'label': 'Razas', 'value': Breed.objects.count(), 'icon': 'etiqueta', 'href': reverse('catalog_list', args=['breeds'])},
        ]
        tienda = resumen_tienda()
        productos_url = reverse('producto_admin_list')
        tienda_cards = [
            {'label': 'Productos registrados', 'value': tienda['total'], 'icon': 'bolsa', 'href': productos_url},
            {'label': 'Categorías', 'value': tienda['categorias'], 'icon': 'capas', 'href': reverse('product_list')},
            {'label': 'Con existencias', 'value': tienda['con_existencias'], 'icon': 'check', 'href': productos_url + '?estado=disponible'},
            {'label': 'Stock bajo', 'value': tienda['stock_bajo'], 'icon': 'alerta', 'href': productos_url + '?estado=bajo', 'aviso': tienda['stock_bajo'] > 0},
            {'label': 'Agotados', 'value': tienda['agotados'], 'icon': 'alerta', 'href': productos_url + '?estado=agotado', 'aviso': tienda['agotados'] > 0},
            {'label': 'Ventas realizadas', 'value': tienda['ventas'], 'icon': 'carrito', 'href': productos_url,
             'detalle': f"${tienda['ingresos']:,.2f} · {tienda['piezas_vendidas']} piezas"},
        ]
        por_resurtir = productos_por_resurtir()

    return render(request, 'adopciones/dashboard.html', {
        'cards': cards,
        'tienda_cards': tienda_cards,
        'por_resurtir': por_resurtir,
        'recent_requests': requests_qs.order_by('-request_date')[:5],
        'title': 'Panel de administración' if admin else f'Panel de {request.user.shelter.name}',
    })


# ===== Mascotas =====

def _save_primary_image(pet, image):
    if not image:
        return
    with transaction.atomic():
        pet.images.filter(is_primary=True).update(is_primary=False)
        PetImage.objects.create(pet=pet, image=image, is_primary=True)


# Lista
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


# Crear
@role_required(SHELTER_ADMIN)
def pet_create(request):
    form = PetForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        pet = form.save(commit=False)
        if not is_admin(request.user):
            pet.shelter = request.user.shelter
        pet.save()
        _save_primary_image(pet, form.cleaned_data.get('image'))
        messages.success(request, f'Se registró a {pet.name}.')
        return redirect('pet_list')
    return render(request, 'adopciones/pets/pet_form.html', {'form': form, 'title': 'Registrar mascota'})


# Editar
@role_required(SHELTER_ADMIN)
def pet_update(request, pk):
    pet = get_object_or_404(Pet, pk=pk)
    check_can_manage_pet(request.user, pet)

    form = PetForm(request.POST or None, request.FILES or None, instance=pet, user=request.user)
    if request.method == 'POST' and form.is_valid():
        pet = form.save()
        _save_primary_image(pet, form.cleaned_data.get('image'))
        messages.success(request, f'Se guardaron los cambios de {pet.name}.')
        return redirect('pet_list')
    return render(request, 'adopciones/pets/pet_form.html', {
        'form': form, 'title': f'Editar a {pet.name}', 'pet': pet,
    })


# Eliminar
@role_required(SHELTER_ADMIN)
def pet_delete(request, pk):
    pet = get_object_or_404(Pet, pk=pk)
    check_can_manage_pet(request.user, pet)

    if request.method == 'POST':
        name = pet.name
        pet.delete()
        messages.success(request, f'Se eliminó a {name}.')
        return redirect('pet_list')

    return render(request, 'adopciones/confirm_delete.html', {
        'object': pet,
        'kind': 'la mascota',
        'cancel_url': reverse('pet_list'),
        'warning': 'También se eliminarán sus fotos, solicitudes y favoritos.',
    })


# ===== Solicitudes =====

def _get_own_pending_request(request, pk):
    adoption_request = get_object_or_404(AdoptionRequest, pk=pk)
    if adoption_request.user_id != request.user.id:
        raise PermissionDenied('Esta solicitud no es tuya.')
    if adoption_request.status != 'PENDING':
        raise PermissionDenied('Solo puedes modificar solicitudes pendientes.')
    return adoption_request


# Crear solicitud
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


# Editar solicitud
@login_required
def request_update(request, pk):
    adoption_request = _get_own_pending_request(request, pk)
    form = AdoptionRequestForm(request.POST or None, instance=adoption_request)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Se guardaron los cambios de tu solicitud.')
        return redirect('my_requests')
    return render(request, 'adopciones/requests/request_form.html', {
        'form': form, 'pet': adoption_request.pet, 'title': 'Editar mi solicitud',
    })


# Cancelar solicitud
@login_required
@require_POST
def request_cancel(request, pk):
    adoption_request = _get_own_pending_request(request, pk)
    adoption_request.status = 'CANCELLED'
    adoption_request.save(update_fields=['status', 'updated_at'])
    messages.info(request, f'Cancelaste tu solicitud para {adoption_request.pet.name}.')
    return redirect('my_requests')


# Solicitudes del refugio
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
        # Se rechazan las demás solicitudes pendientes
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


# Eliminar solicitud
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


# ===== Catálogos (refugios, especies y razas) =====

CATALOGS = {
    'shelters': {
        'model': Shelter, 'form': ShelterForm,
        'title': 'Refugios', 'singular': 'el refugio',
        'columns': [('name', 'Nombre'), ('address', 'Dirección'), ('phone', 'Teléfono'),
                    ('email', 'Correo'), ('num_pets', 'Mascotas')],
        'queryset': lambda: Shelter.objects.annotate(num_pets=Count('pets')).order_by('name'),
        'delete_warning': 'También se eliminarán todas las mascotas de este refugio.',
    },
    'species': {
        'model': Species, 'form': SpeciesForm,
        'title': 'Especies', 'singular': 'la especie',
        'columns': [('name', 'Nombre'), ('num_breeds', 'Razas'), ('num_pets', 'Mascotas')],
        'queryset': lambda: Species.objects.annotate(
            num_breeds=Count('breeds', distinct=True), num_pets=Count('pets', distinct=True)).order_by('name'),
        'delete_warning': 'No se puede eliminar una especie que tenga mascotas registradas.',
    },
    'breeds': {
        'model': Breed, 'form': BreedForm,
        'title': 'Razas', 'singular': 'la raza',
        'columns': [('name', 'Nombre'), ('species', 'Especie'), ('num_pets', 'Mascotas')],
        'queryset': lambda: Breed.objects.select_related('species').annotate(
            num_pets=Count('pets')).order_by('species__name', 'name'),
        'delete_warning': 'Las mascotas de esta raza quedarán "sin raza definida".',
    },
}


def _get_catalog(kind):
    if kind not in CATALOGS:
        raise Http404('Catálogo no encontrado')
    return CATALOGS[kind]


@admin_required
def catalog_list(request, kind):
    cfg = _get_catalog(kind)
    objects = cfg['queryset']()
    q = request.GET.get('q', '').strip()
    if q:
        objects = objects.filter(name__icontains=q)
    rows = [(obj, [getattr(obj, field) for field, _ in cfg['columns']]) for obj in objects]
    return render(request, 'adopciones/catalog/list.html', {
        'kind': kind, 'cfg': cfg, 'rows': rows,
        'headers': [label for _, label in cfg['columns']],
    })


@admin_required
def catalog_create(request, kind):
    cfg = _get_catalog(kind)
    form = cfg['form'](request.POST or None)
    if request.method == 'POST' and form.is_valid():
        obj = form.save()
        messages.success(request, f'Se agregó "{obj}" a {cfg["title"].lower()}.')
        return redirect('catalog_list', kind=kind)
    return render(request, 'adopciones/catalog/form.html', {
        'form': form, 'kind': kind, 'title': f'Agregar a {cfg["title"].lower()}',
    })


@admin_required
def catalog_update(request, kind, pk):
    cfg = _get_catalog(kind)
    obj = get_object_or_404(cfg['model'], pk=pk)
    form = cfg['form'](request.POST or None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        obj = form.save()
        messages.success(request, f'Se guardaron los cambios de "{obj}".')
        return redirect('catalog_list', kind=kind)
    return render(request, 'adopciones/catalog/form.html', {
        'form': form, 'kind': kind, 'title': f'Editar "{obj}"',
    })


@admin_required
def catalog_delete(request, kind, pk):
    cfg = _get_catalog(kind)
    obj = get_object_or_404(cfg['model'], pk=pk)
    if request.method == 'POST':
        name = str(obj)
        try:
            obj.delete()
            messages.success(request, f'Se eliminó "{name}".')
        except ProtectedError:
            messages.error(request, f'No se puede eliminar "{name}" porque tiene mascotas registradas.')
        return redirect('catalog_list', kind=kind)
    return render(request, 'adopciones/confirm_delete.html', {
        'object': obj, 'kind': cfg['singular'],
        'cancel_url': reverse('catalog_list', args=[kind]),
        'warning': cfg['delete_warning'],
    })


# ===== Usuarios =====

@admin_required
def user_list(request):
    users = User.objects.select_related('shelter').order_by('-created_at')
    q = request.GET.get('q', '').strip()
    role = request.GET.get('role', '')
    if q:
        users = users.filter(username__icontains=q) | users.filter(email__icontains=q)
    if role:
        users = users.filter(role=role)
    return render(request, 'adopciones/catalog/user_list.html', {
        'users': users, 'role_choices': User.ROLE_CHOICES,
    })


@admin_required
def user_update(request, pk):
    target = get_object_or_404(User, pk=pk)
    form = UserRoleForm(request.POST or None, instance=target)
    if request.method == 'POST' and form.is_valid():
        if target == request.user and form.cleaned_data['role'] != 'ADMIN' and not target.is_superuser:
            messages.error(request, 'No puedes quitarte a ti mismo el rol de administrador.')
            return redirect('user_list')
        form.save()
        messages.success(request, f'Permisos de {target.username} actualizados.')
        return redirect('user_list')
    return render(request, 'adopciones/catalog/form.html', {
        'form': form, 'kind': None, 'title': f'Permisos de {target.username}',
        'cancel_url': reverse('user_list'),
    })


@admin_required
def user_delete(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        messages.error(request, 'No puedes eliminar tu propia cuenta.')
        return redirect('user_list')
    if request.method == 'POST':
        name = target.username
        target.delete()
        messages.success(request, f'Usuario "{name}" eliminado.')
        return redirect('user_list')
    return render(request, 'adopciones/confirm_delete.html', {
        'object': target, 'kind': 'al usuario', 'cancel_url': reverse('user_list'),
        'warning': 'También se eliminarán sus solicitudes y favoritos.',
    })
