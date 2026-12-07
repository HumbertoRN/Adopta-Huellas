from django.db.models import Sum

from .permissions import is_admin, is_shelter_admin


# Roles del usuario para todas las plantillas
def roles(request):
    user = request.user
    return {
        'is_admin': is_admin(user),
        'is_shelter_admin': is_shelter_admin(user),
    }


# Cuántos productos hay en el carrito, para el menú
def carrito(request):
    if not request.user.is_authenticated:
        return {'carrito_cantidad': 0}
    from .models import ItemCarrito
    total = ItemCarrito.objects.filter(carrito__usuario=request.user).aggregate(n=Sum('cantidad'))['n']
    return {'carrito_cantidad': total or 0}
