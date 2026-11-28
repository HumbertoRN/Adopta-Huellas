"""CRUD de catálogos del ADMIN: refugios, especies, razas y usuarios.

Las tres tablas sencillas comparten las mismas vistas genéricas;
la configuración de cada una está en CATALOGS.
"""
from django.contrib import messages
from django.db.models import Count, ProtectedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms_catalog import BreedForm, ShelterForm, SpeciesForm, UserRoleForm
from .models import Breed, Shelter, Species, User
from .permissions import admin_required

CATALOGS = {
    'shelters': {
        'model': Shelter, 'form': ShelterForm,
        'title': 'Refugios', 'singular': 'el refugio',
        'columns': [('name', 'Nombre'), ('address', 'Dirección'), ('phone', 'Teléfono'),
                    ('email', 'Correo'), ('num_pets', 'Mascotas')],
        'queryset': lambda: Shelter.objects.annotate(num_pets=Count('pets')).order_by('name'),
        'delete_warning': 'Se eliminarán también TODAS las mascotas de este refugio.',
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
        messages.success(request, f'{cfg["singular"].split()[1].capitalize()} "{obj}" registrado(a) correctamente.')
        return redirect('catalog_list', kind=kind)
    return render(request, 'adopciones/catalog/form.html', {
        'form': form, 'kind': kind, 'title': f'Nuevo registro · {cfg["title"]}',
    })


@admin_required
def catalog_update(request, kind, pk):
    cfg = _get_catalog(kind)
    obj = get_object_or_404(cfg['model'], pk=pk)
    form = cfg['form'](request.POST or None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        obj = form.save()
        messages.success(request, f'"{obj}" actualizado(a) correctamente.')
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
            messages.success(request, f'"{name}" eliminado(a).')
        except ProtectedError:
            messages.error(request, f'No se puede eliminar "{name}" porque tiene mascotas registradas.')
        return redirect('catalog_list', kind=kind)
    return render(request, 'adopciones/confirm_delete.html', {
        'object': obj, 'kind': cfg['singular'],
        'cancel_url': reverse('catalog_list', args=[kind]),
        'warning': cfg['delete_warning'],
    })


# ===== Usuarios: el ADMIN asigna roles =====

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
