# Reglas de stock que usan el carrito y la compra
from django.db.models import F

from .models import Producto


class SinExistencias(Exception):
    pass


# Regresa el error o None si la cantidad está bien
def validar_cantidad(producto, cantidad):
    if cantidad < 1:
        return 'La cantidad mínima es 1. Para quitar el producto usa el botón de eliminar.'
    if not producto.se_puede_comprar:
        return f'"{producto.nombre}" está agotado o no está disponible por el momento.'
    if cantidad > producto.existencias:
        return f'Solo hay {producto.existencias} piezas disponibles de "{producto.nombre}".'
    return None


# Bloquea el producto para que dos personas no tomen la misma última pieza
def producto_bloqueado(pk):
    return Producto.objects.select_for_update().get(pk=pk)


# Resta lo vendido sin dejar existencias en negativo
def descontar_existencias(producto, cantidad):
    actualizados = (Producto.objects
                    .filter(pk=producto.pk, disponible=True, existencias__gte=cantidad)
                    .update(existencias=F('existencias') - cantidad))
    if not actualizados:
        raise SinExistencias(f'Ya no hay suficientes piezas de "{producto.nombre}".')
