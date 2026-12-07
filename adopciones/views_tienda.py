from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.views.decorators.http import require_POST

from .models import Carrito, ItemCarrito, Producto
from .stock import producto_bloqueado, validar_cantidad
from .utils import filtros_sin_pagina, paginar

PRODUCTOS_POR_PAGINA = 8

ORDENES = {
    'nombre': ('nombre', 'Nombre (A-Z)'),
    'precio_asc': ('precio', 'Precio: menor a mayor'),
    'precio_desc': ('-precio', 'Precio: mayor a menor'),
    'nuevos': ('-created_at', 'Más nuevos'),
}


# ========== TIENDA (Alexis) ==========

def _volver(request):
    destino = request.POST.get('next', '')
    if destino and url_has_allowed_host_and_scheme(destino, {request.get_host()}):
        return redirect(destino)
    return redirect('product_list')


def filtrar_productos(productos, q='', categoria=''):
    """Aplica la búsqueda por nombre y el filtro de categoría (se pueden combinar)."""
    if q:
        productos = productos.filter(nombre__icontains=q)
    if categoria:
        productos = productos.filter(categoria=categoria)
    return productos


def _url_tienda(**params):
    """Arma ?q=...&categoria=...&orden=... sin los parámetros vacíos."""
    limpios = {clave: valor for clave, valor in params.items() if valor}
    return '?' + urlencode(limpios) if limpios else reverse('product_list')


def product_list(request):
    q = request.GET.get('q', '').strip()
    categoria = request.GET.get('categoria', '')
    if categoria not in dict(Producto.CATEGORIA_CHOICES):
        categoria = ''
    orden = request.GET.get('orden', '')
    if orden not in ORDENES:
        orden = 'nombre'

    disponibles = Producto.objects.filter(disponible=True)
    productos = filtrar_productos(disponibles, q, categoria).order_by(ORDENES[orden][0], 'nombre')
    page_obj = paginar(request, productos, PRODUCTOS_POR_PAGINA)

    # Cuántos productos hay en cada categoría con la búsqueda actual (una sola consulta)
    conteo = dict(filtrar_productos(disponibles, q)
                  .order_by()
                  .values_list('categoria')
                  .annotate(total=Count('id')))
    orden_url = '' if orden == 'nombre' else orden
    chips = [{'label': 'Todo', 'total': sum(conteo.values()), 'activo': not categoria,
              'url': _url_tienda(q=q, orden=orden_url)}]
    for value, label in Producto.CATEGORIA_CHOICES:
        chips.append({'label': label, 'total': conteo.get(value, 0), 'activo': categoria == value,
                      'url': _url_tienda(q=q, categoria=value, orden=orden_url)})

    return render(request, 'adopciones/tienda/productos.html', {
        'page_obj': page_obj,
        'chips': chips,
        'ordenes': [(clave, etiqueta) for clave, (_, etiqueta) in ORDENES.items()],
        'q': q,
        'categoria': categoria,
        'orden': orden,
        'filtros': filtros_sin_pagina(request),
    })


@login_required
@require_POST
def add_to_cart(request, pk):
    get_object_or_404(Producto, pk=pk)
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)

    with transaction.atomic():
        producto = producto_bloqueado(pk)
        item = ItemCarrito.objects.filter(carrito=carrito, producto=producto).first()
        nueva_cantidad = item.cantidad + 1 if item else 1

        error = validar_cantidad(producto, nueva_cantidad)
        if error:
            if item and producto.se_puede_comprar:
                error = f'Ya tienes las {producto.existencias} piezas disponibles de "{producto.nombre}" en tu carrito.'
            messages.warning(request, error)
            return _volver(request)

        if item:
            item.cantidad = nueva_cantidad
            item.save(update_fields=['cantidad'])
        else:
            ItemCarrito.objects.create(carrito=carrito, producto=producto,
                                       cantidad=1, precio_unitario=producto.precio)

    messages.success(request, f'"{producto.nombre}" se agregó a tu carrito.')
    return _volver(request)


# ========== CARRITO (Lara) ==========

def _item_del_usuario(request, pk):
    item = get_object_or_404(ItemCarrito.objects.select_related('carrito', 'producto'), pk=pk)
    if item.carrito.usuario_id != request.user.id:
        raise PermissionDenied('Este producto pertenece al carrito de otro usuario.')
    return item


@login_required
def cart_detail(request):
    carrito, _ = Carrito.objects.get_or_create(usuario=request.user)
    items = list(carrito.items.select_related('producto'))
    # Las existencias pueden cambiar después de agregar al carrito: se revisa cada producto
    for item in items:
        item.problema = validar_cantidad(item.producto, item.cantidad)
    total = sum((item.subtotal for item in items), 0)
    return render(request, 'adopciones/carrito/carrito.html', {
        'items': items,
        'subtotal_general': total,
        'total': total,
        'cantidad_productos': sum(item.cantidad for item in items),
        'hay_problemas': any(item.problema for item in items),
    })


@login_required
@require_POST
def update_quantity(request, pk):
    item = _item_del_usuario(request, pk)
    accion = request.POST.get('accion')

    if accion == 'sumar':
        nueva = item.cantidad + 1
    elif accion == 'restar':
        nueva = item.cantidad - 1
    else:
        try:
            nueva = int(request.POST.get('cantidad', ''))
        except ValueError:
            messages.error(request, 'Escribe una cantidad válida.')
            return redirect('cart_detail')

    error = validar_cantidad(item.producto, nueva)
    if error:
        messages.error(request, error)
    else:
        item.cantidad = nueva
        item.save(update_fields=['cantidad'])
        messages.success(request, f'Cantidad de "{item.producto.nombre}" actualizada a {nueva}.')
    return redirect('cart_detail')


@login_required
@require_POST
def remove_item(request, pk):
    item = _item_del_usuario(request, pk)
    nombre = item.producto.nombre
    item.delete()
    messages.success(request, f'"{nombre}" se eliminó de tu carrito.')
    return redirect('cart_detail')


# ========== DETALLE DE PRODUCTO (Mariano) ==========

def product_detail(request, pk):
    producto = get_object_or_404(Producto, pk=pk, disponible=True)

    en_carrito = 0
    if request.user.is_authenticated:
        en_carrito = (ItemCarrito.objects.filter(carrito__usuario=request.user, producto=producto)
                      .values_list('cantidad', flat=True).first()) or 0

    relacionados = (Producto.objects.filter(disponible=True, categoria=producto.categoria)
                    .exclude(pk=producto.pk)[:4])

    return render(request, 'adopciones/tienda/producto_detalle.html', {
        'producto': producto,
        'en_carrito': en_carrito,
        'tope_alcanzado': en_carrito >= producto.existencias > 0,
        'relacionados': relacionados,
    })


# ========== VACIAR CARRITO (Said) ==========

@login_required
@require_POST
def clear_cart(request):
    borrados, _ = ItemCarrito.objects.filter(carrito__usuario=request.user).delete()
    if borrados:
        messages.success(request, 'Vaciaste tu carrito.')
    else:
        messages.info(request, 'Tu carrito ya estaba vacío.')
    return redirect('cart_detail')
