from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Prefetch, ProtectedError, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.views.decorators.http import require_POST

from .estadisticas import productos_por_resurtir, resumen_mascotas, resumen_solicitudes, resumen_tienda
from .forms import (
    AdoptionRequestForm, BreedForm, PetForm, ProductoForm, RegisterForm, ShelterForm, SpeciesForm, UserRoleForm,
)
from .models import (
    Adoption, AdoptionRequest, Breed, Carrito, DetallePedido, ItemCarrito, Pedido, Pet, PetImage, Producto,
    Shelter, Species, User,
)
from .permissions import (
    ADOPTER, SHELTER_ADMIN, admin_required, check_can_manage_pet, is_admin, role_required,
)
from .stock import SinExistencias, descontar_existencias, producto_bloqueado, validar_cantidad
from .utils import filtros_sin_pagina, paginar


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


# ===== Tienda =====

PRODUCTOS_POR_PAGINA = 8

ORDENES = {
    'nombre': ('nombre', 'Nombre (A-Z)'),
    'precio_asc': ('precio', 'Precio: menor a mayor'),
    'precio_desc': ('-precio', 'Precio: mayor a menor'),
    'nuevos': ('-created_at', 'Más nuevos'),
}


def _volver(request):
    destino = request.POST.get('next', '')
    if destino and url_has_allowed_host_and_scheme(destino, {request.get_host()}):
        return redirect(destino)
    return redirect('product_list')


# Busca por nombre y filtra por categoría
def filtrar_productos(productos, q='', categoria=''):
    if q:
        productos = productos.filter(nombre__icontains=q)
    if categoria:
        productos = productos.filter(categoria=categoria)
    return productos


# Link de la tienda sin parámetros vacíos
def _url_tienda(**params):
    limpios = {clave: valor for clave, valor in params.items() if valor}
    return '?' + urlencode(limpios) if limpios else reverse('product_list')


def product_list(request):
    q = request.GET.get('q', '').strip()
    categoria = request.GET.get('categoria', '')
    if categoria not in dict(Producto.CATEGORIA_CHOICES):
        categoria = ''
    orden = request.GET.get('orden', '')
    if orden not in ORDENES:
        orden = 'nombre'

    disponibles = Producto.objects.filter(disponible=True)
    productos = filtrar_productos(disponibles, q, categoria).order_by(ORDENES[orden][0], 'nombre')
    page_obj = paginar(request, productos, PRODUCTOS_POR_PAGINA)

    # Cuántos productos hay en cada categoría
    conteo = dict(filtrar_productos(disponibles, q)
                  .order_by()
                  .values_list('categoria')
                  .annotate(total=Count('id')))
    orden_url = '' if orden == 'nombre' else orden
    chips = [{'label': 'Todo', 'total': sum(conteo.values()), 'activo': not categoria,
              'url': _url_tienda(q=q, orden=orden_url)}]
    for value, label in Producto.CATEGORIA_CHOICES:
        chips.append({'label': label, 'total': conteo.get(value, 0), 'activo': categoria == value,
                      'url': _url_tienda(q=q, categoria=value, orden=orden_url)})

    return render(request, 'adopciones/tienda/productos.html', {
        'page_obj': page_obj,
        'chips': chips,
        'ordenes': [(clave, etiqueta) for clave, (_, etiqueta) in ORDENES.items()],
        'q': q,
        'categoria': categoria,
        'orden': orden,
        'filtros': filtros_sin_pagina(request),
    })


@login_required
@require_POST
def add_to_cart(request, pk):
    get_object_or_404(Producto, pk=pk)
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)

    with transaction.atomic():
        producto = producto_bloqueado(pk)
        item = ItemCarrito.objects.filter(carrito=carrito, producto=producto).first()
        nueva_cantidad = item.cantidad + 1 if item else 1

        error = validar_cantidad(producto, nueva_cantidad)
        if error:
            if item and producto.se_puede_comprar:
                error = f'Ya tienes las {producto.existencias} piezas disponibles de "{producto.nombre}" en tu carrito.'
            messages.warning(request, error)
            return _volver(request)

        if item:
            item.cantidad = nueva_cantidad
            item.save(update_fields=['cantidad'])
        else:
            ItemCarrito.objects.create(carrito=carrito, producto=producto,
                                       cantidad=1, precio_unitario=producto.precio)

    messages.success(request, f'"{producto.nombre}" se agregó a tu carrito.')
    return _volver(request)


def product_detail(request, pk):
    producto = get_object_or_404(Producto, pk=pk, disponible=True)

    en_carrito = 0
    if request.user.is_authenticated:
        en_carrito = (ItemCarrito.objects.filter(carrito__usuario=request.user, producto=producto)
                      .values_list('cantidad', flat=True).first()) or 0

    relacionados = (Producto.objects.filter(disponible=True, categoria=producto.categoria)
                    .exclude(pk=producto.pk)[:4])

    return render(request, 'adopciones/tienda/producto_detalle.html', {
        'producto': producto,
        'en_carrito': en_carrito,
        'tope_alcanzado': en_carrito >= producto.existencias > 0,
        'relacionados': relacionados,
    })


# ===== Carrito =====

def _item_del_usuario(request, pk):
    item = get_object_or_404(ItemCarrito.objects.select_related('carrito', 'producto'), pk=pk)
    if item.carrito.usuario_id != request.user.id:
        raise PermissionDenied('Este producto pertenece al carrito de otro usuario.')
    return item


@login_required
def cart_detail(request):
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    items = list(carrito.items.select_related('producto'))
    # Revisa si el stock cambió desde que se agregó al carrito
    for item in items:
        item.problema = validar_cantidad(item.producto, item.cantidad)
    total = sum((item.subtotal for item in items), 0)
    return render(request, 'adopciones/carrito/carrito.html', {
        'items': items,
        'subtotal_general': total,
        'total': total,
        'cantidad_productos': sum(item.cantidad for item in items),
        'hay_problemas': any(item.problema for item in items),
    })


@login_required
@require_POST
def update_quantity(request, pk):
    item = _item_del_usuario(request, pk)
    accion = request.POST.get('accion')

    if accion == 'sumar':
        nueva = item.cantidad + 1
    elif accion == 'restar':
        nueva = item.cantidad - 1
    else:
        try:
            nueva = int(request.POST.get('cantidad', ''))
        except ValueError:
            messages.error(request, 'Escribe una cantidad válida.')
            return redirect('cart_detail')

    error = validar_cantidad(item.producto, nueva)
    if error:
        messages.error(request, error)
    else:
        item.cantidad = nueva
        item.save(update_fields=['cantidad'])
        messages.success(request, f'Cantidad de "{item.producto.nombre}" actualizada a {nueva}.')
    return redirect('cart_detail')


@login_required
@require_POST
def remove_item(request, pk):
    item = _item_del_usuario(request, pk)
    nombre = item.producto.nombre
    item.delete()
    messages.success(request, f'"{nombre}" se eliminó de tu carrito.')
    return redirect('cart_detail')


@login_required
@require_POST
def clear_cart(request):
    borrados, _ = ItemCarrito.objects.filter(carrito__usuario=request.user).delete()
    if borrados:
        messages.success(request, 'Vaciaste tu carrito.')
    else:
        messages.info(request, 'Tu carrito ya estaba vacío.')
    return redirect('cart_detail')


# ===== Compras y pedidos =====

@login_required
@require_POST
def checkout(request):
    items = list(ItemCarrito.objects.filter(carrito__usuario=request.user).select_related('producto'))
    if not items:
        messages.info(request, 'Tu carrito está vacío.')
        return redirect('cart_detail')

    try:
        # Si algo ya no tiene stock no se guarda nada
        with transaction.atomic():
            pedido = Pedido.objects.create(usuario=request.user)
            detalles = []
            total = Decimal('0.00')
            for item in items:
                descontar_existencias(item.producto, item.cantidad)
                detalles.append(DetallePedido(pedido=pedido, producto=item.producto,
                                              cantidad=item.cantidad, precio_unitario=item.precio_unitario))
                total += item.subtotal
            DetallePedido.objects.bulk_create(detalles)
            pedido.total = total
            pedido.save(update_fields=['total'])
            ItemCarrito.objects.filter(pk__in=[item.pk for item in items]).delete()
    except SinExistencias as error:
        messages.error(request, f'{error} Ajusta la cantidad en tu carrito e intenta de nuevo.')
        return redirect('cart_detail')

    messages.success(request, f'¡Compra confirmada! Pedido {pedido.folio} por ${pedido.total}.')
    return redirect('pedido_detalle', pk=pedido.pk)


@login_required
def mis_pedidos(request):
    pedidos = (Pedido.objects.filter(usuario=request.user)
               .annotate(num_productos=Count('detalles'), piezas=Sum('detalles__cantidad'))
               .order_by('-created_at'))
    return render(request, 'adopciones/pedidos/mis_pedidos.html', {
        'page_obj': paginar(request, pedidos, 10),
    })


@login_required
def pedido_detalle(request, pk):
    # Cada quien ve solo sus pedidos
    pedido = get_object_or_404(
        Pedido.objects.prefetch_related(
            Prefetch('detalles', queryset=DetallePedido.objects.select_related('producto'))),
        pk=pk, usuario=request.user,
    )
    return render(request, 'adopciones/pedidos/pedido_detalle.html', {'pedido': pedido})


# ===== Productos (administrador) =====

PRODUCTOS_POR_PAGINA_ADMIN = 10

ESTADOS_STOCK = [
    ('disponible', 'Con existencias'),
    ('bajo', 'Stock bajo'),
    ('agotado', 'Agotado'),
]


def filtrar_por_stock(productos, estado):
    if estado == 'disponible':
        return productos.filter(existencias__gt=Producto.STOCK_BAJO)
    if estado == 'bajo':
        return productos.filter(existencias__gt=0, existencias__lte=Producto.STOCK_BAJO)
    if estado == 'agotado':
        return productos.filter(existencias=0)
    return productos


@admin_required
def producto_admin_list(request):
    q = request.GET.get('q', '').strip()
    categoria = request.GET.get('categoria', '')
    estado = request.GET.get('estado', '')

    # Cada producto trae cuántas piezas se han vendido
    productos = (Producto.objects.annotate(vendidos=Coalesce(Sum('ventas__cantidad'), Value(0)))
                 .order_by('nombre'))
    productos = filtrar_productos(productos, q, categoria)
    productos = filtrar_por_stock(productos, estado)

    return render(request, 'adopciones/productos/producto_list.html', {
        'page_obj': paginar(request, productos, PRODUCTOS_POR_PAGINA_ADMIN),
        'categorias': Producto.CATEGORIA_CHOICES,
        'estados': ESTADOS_STOCK,
        'filtros': filtros_sin_pagina(request),
    })


@admin_required
def producto_create(request):
    form = ProductoForm(request.POST or None, request.FILES or None)
    if request.method == 'POST':
        if form.is_valid():
            producto = form.save()
            messages.success(request, f'Se registró el producto "{producto.nombre}".')
            if producto.agotado:
                messages.warning(request, f'"{producto.nombre}" se registró sin existencias: aparecerá como agotado.')
            return redirect('producto_admin_list')
        messages.error(request, 'Revisa los campos marcados en rojo.')
    return render(request, 'adopciones/productos/producto_form.html', {
        'form': form, 'title': 'Registrar producto',
    })


@admin_required
def producto_update(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    form = ProductoForm(request.POST or None, request.FILES or None, instance=producto)
    if request.method == 'POST':
        if form.is_valid():
            producto = form.save()
            messages.success(request, f'Se guardaron los cambios de "{producto.nombre}".')
            if producto.agotado:
                messages.warning(request, f'"{producto.nombre}" quedó sin existencias: aparecerá como agotado.')
            elif producto.stock_bajo:
                messages.warning(request, f'"{producto.nombre}" tiene stock bajo ({producto.existencias} piezas).')
            return redirect('producto_admin_list')
        messages.error(request, 'Revisa los campos marcados en rojo.')
    return render(request, 'adopciones/productos/producto_form.html', {
        'form': form, 'title': f'Editar "{producto.nombre}"', 'producto': producto,
    })


@admin_required
def producto_delete(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    if request.method == 'POST':
        nombre = producto.nombre
        try:
            producto.delete()
            messages.success(request, f'Se eliminó el producto "{nombre}".')
        except ProtectedError:
            messages.error(request, f'No se puede eliminar "{nombre}" porque ya tiene ventas registradas. '
                                    'Si ya no lo vendes, edítalo y desmarca "Visible en la tienda".')
        return redirect('producto_admin_list')
    return render(request, 'adopciones/confirm_delete.html', {
        'object': producto,
        'kind': 'el producto',
        'cancel_url': reverse('producto_admin_list'),
        'warning': 'También se quitará de los carritos donde esté. Si ya tiene ventas no se podrá eliminar.',
    })
