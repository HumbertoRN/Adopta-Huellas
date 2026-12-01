from django.db.models import Sum

from .permissions import is_admin, is_shelter_admin


def roles(request):
    """Variables disponibles en TODAS las plantillas: is_admin, is_shelter_admin."""
    user = request.user
    return {
        'is_admin': is_admin(user),
        'is_shelter_admin': is_shelter_admin(user),
    }


def carrito(request):
    """Número de productos en el carrito, para mostrarlo en el menú."""
    if not request.user.is_authenticated:
        return {'carrito_cantidad': 0}
    from .models import ItemCarrito
    total = ItemCarrito.objects.filter(carrito__usuario=request.user).aggregate(n=Sum('cantidad'))['n']
    return {'carrito_cantidad': total or 0}
