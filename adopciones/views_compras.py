from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Prefetch, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import DetallePedido, ItemCarrito, Pedido
from .stock import SinExistencias, descontar_existencias
from .utils import paginar


# ========== CONFIRMAR COMPRA (Lara) ==========

@login_required
@require_POST
def checkout(request):
    items = list(ItemCarrito.objects.filter(carrito__usuario=request.user).select_related('producto'))
    if not items:
        messages.info(request, 'Tu carrito está vacío.')
        return redirect('cart_detail')

    try:
        # Todo o nada: si un producto ya no tiene existencias no se guarda nada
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


# ========== MIS PEDIDOS (Lara) ==========

@login_required
def mis_pedidos(request):
    pedidos = (Pedido.objects.filter(usuario=request.user)
               .annotate(num_productos=Count('detalles'), piezas=Sum('detalles__cantidad')))
    return render(request, 'adopciones/pedidos/mis_pedidos.html', {
        'page_obj': paginar(request, pedidos, 10),
    })


@login_required
def pedido_detalle(request, pk):
    # Solo se pueden ver los pedidos propios; los de otros usuarios dan 404
    pedido = get_object_or_404(
        Pedido.objects.prefetch_related(
            Prefetch('detalles', queryset=DetallePedido.objects.select_related('producto'))),
        pk=pk, usuario=request.user,
    )
    return render(request, 'adopciones/pedidos/pedido_detalle.html', {'pedido': pedido})
