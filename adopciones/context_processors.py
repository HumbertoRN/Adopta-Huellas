from .permissions import is_admin, is_shelter_admin


def roles(request):
    """Variables disponibles en TODAS las plantillas: is_admin, is_shelter_admin."""
    user = request.user
    return {
        'is_admin': is_admin(user),
        'is_shelter_admin': is_shelter_admin(user),
    }
