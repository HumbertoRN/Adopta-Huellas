from .permissions import is_admin, is_shelter_admin


def roles(request):
    user = request.user
    return {
        'is_admin': is_admin(user),
        'is_shelter_admin': is_shelter_admin(user),
    }
