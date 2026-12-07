"""Estadísticas para el dashboard. Cada función hace una sola consulta con aggregate()."""
from decimal import Decimal

from django.db.models import Count, Q, Sum

from .models import DetallePedido, Pedido, Producto


def resumen_mascotas(pets):
    return pets.aggregate(
        total=Count('id'),
        disponibles=Count('id', filter=Q(adoption_status='AVAILABLE')),
        adoptadas=Count('id', filter=Q(adoption_status='ADOPTED')),
    )


def resumen_solicitudes(requests_qs):
    return requests_qs.aggregate(
        total=Count('id'),
        pendientes=Count('id', filter=Q(status='PENDING')),
    )


def resumen_tienda():
    productos = Producto.objects.aggregate(
        total=Count('id'),
        con_existencias=Count('id', filter=Q(existencias__gt=0)),
        stock_bajo=Count('id', filter=Q(existencias__gt=0, existencias__lte=Producto.STOCK_BAJO)),
        agotados=Count('id', filter=Q(existencias=0)),
    )
    ventas = Pedido.objects.aggregate(pedidos=Count('id'), ingresos=Sum('total'))
    piezas = DetallePedido.objects.aggregate(piezas=Sum('cantidad'))['piezas']
    return {
        **productos,
        'categorias': len(Producto.CATEGORIA_CHOICES),
        'ventas': ventas['pedidos'],
        'ingresos': ventas['ingresos'] or Decimal('0.00'),
        'piezas_vendidas': piezas or 0,
    }


def productos_por_resurtir(limite=5):
    """Productos agotados o con stock bajo, primero los que tienen menos piezas."""
    return (Producto.objects
            .filter(existencias__lte=Producto.STOCK_BAJO)
            .order_by('existencias', 'nombre')[:limite])
