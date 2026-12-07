"""Reglas de existencias (stock) de la tienda. Las usan el carrito y la compra."""
from django.db.models import F

from .models import Producto


class SinExistencias(Exception):
    """Se lanza cuando ya no hay piezas suficientes de un producto al momento de comprar."""


def validar_cantidad(producto, cantidad):
    """Regresa un mensaje de error si no se puede tener esa cantidad en el carrito, o None si está bien."""
    if cantidad < 1:
        return 'La cantidad mínima es 1. Para quitar el producto usa el botón de eliminar.'
    if not producto.se_puede_comprar:
        return f'"{producto.nombre}" está agotado o no está disponible por el momento.'
    if cantidad > producto.existencias:
        return f'Solo hay {producto.existencias} piezas disponibles de "{producto.nombre}".'
    return None


def producto_bloqueado(pk):
    """Lee el producto bloqueando su fila hasta que termine la transacción.

    Así dos personas no pueden apartar o comprar la misma última pieza al mismo tiempo.
    Se debe llamar dentro de transaction.atomic().
    """
    return Producto.objects.select_for_update().get(pk=pk)


def descontar_existencias(producto, cantidad):
    """Resta las piezas vendidas directo en la base de datos.

    Solo actualiza si todavía hay suficientes existencias; si no, lanza SinExistencias.
    Nunca deja las existencias en negativo.
    """
    actualizados = (Producto.objects
                    .filter(pk=producto.pk, disponible=True, existencias__gte=cantidad)
                    .update(existencias=F('existencias') - cantidad))
    if not actualizados:
        raise SinExistencias(f'Ya no hay suficientes piezas de "{producto.nombre}".')
