"""
Control de acceso por roles (Sprint 3).

Roles del modelo User:
  - ADMIN          -> administra todo el sistema (también un superusuario)
  - SHELTER_ADMIN  -> administra SOLO las mascotas y solicitudes de su refugio
  - ADOPTER        -> consulta el catálogo y hace solicitudes de adopción

Los permisos se validan aquí, en el servidor. Ocultar botones en la
plantilla no basta: cada vista protegida usa estos decoradores/funciones.
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

ADMIN = 'ADMIN'
SHELTER_ADMIN = 'SHELTER_ADMIN'
ADOPTER = 'ADOPTER'


def is_admin(user):
    return user.is_authenticated and (user.is_superuser or user.role == ADMIN)


def is_shelter_admin(user):
    return user.is_authenticated and user.role == SHELTER_ADMIN and user.shelter_id is not None


def role_required(*roles):
    """Permite la vista solo a usuarios con alguno de los roles dados.
    El ADMIN siempre tiene acceso. Si no hay sesión, manda al login."""
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            user = request.user
            if is_admin(user):
                return view_func(request, *args, **kwargs)
            if user.role in roles:
                if user.role == SHELTER_ADMIN and not user.shelter_id:
                    raise PermissionDenied('Tu cuenta no tiene un refugio asignado.')
                return view_func(request, *args, **kwargs)
            raise PermissionDenied('No tienes permiso para realizar esta acción.')
        return wrapper
    return decorator


admin_required = role_required(ADMIN)


def can_manage_pet(user, pet):
    """ADMIN: cualquier mascota. SHELTER_ADMIN: solo las de su refugio."""
    return is_admin(user) or (is_shelter_admin(user) and pet.shelter_id == user.shelter_id)


def check_can_manage_pet(user, pet):
    if not can_manage_pet(user, pet):
        raise PermissionDenied('Esta mascota pertenece a otro refugio.')
