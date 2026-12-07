from django.contrib import messages
from django.db.models import Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import redirect, render

from .forms import ProductoForm
from .models import Producto
from .permissions import admin_required
from .utils import filtros_sin_pagina, paginar
from .views_tienda import filtrar_productos

PRODUCTOS_POR_PAGINA_ADMIN = 10

ESTADOS_STOCK = [
    ('disponible', 'Con existencias'),
    ('bajo', 'Stock bajo'),
    ('agotado', 'Agotado'),
]


# ========== ADMINISTRAR PRODUCTOS (Mariano) ==========

def filtrar_por_stock(productos, estado):
    if estado == 'disponible':
        return productos.filter(existencias__gt=Producto.STOCK_BAJO)
    if estado == 'bajo':
        return productos.filter(existencias__gt=0, existencias__lte=Producto.STOCK_BAJO)
    if estado == 'agotado':
        return productos.filter(existencias=0)
    return productos


@admin_required
def producto_admin_list(request):
    q = request.GET.get('q', '').strip()
    categoria = request.GET.get('categoria', '')
    estado = request.GET.get('estado', '')

    # Una sola consulta: cada producto ya trae cuántas piezas se han vendido
    productos = Producto.objects.annotate(vendidos=Coalesce(Sum('ventas__cantidad'), Value(0)))
    productos = filtrar_productos(productos, q, categoria)
    productos = filtrar_por_stock(productos, estado)

    return render(request, 'adopciones/productos/producto_list.html', {
        'page_obj': paginar(request, productos, PRODUCTOS_POR_PAGINA_ADMIN),
        'categorias': Producto.CATEGORIA_CHOICES,
        'estados': ESTADOS_STOCK,
        'filtros': filtros_sin_pagina(request),
    })


@admin_required
def producto_create(request):
    form = ProductoForm(request.POST or None, request.FILES or None)
    if request.method == 'POST':
        if form.is_valid():
            producto = form.save()
            messages.success(request, f'Se registró el producto "{producto.nombre}".')
            if producto.agotado:
                messages.warning(request, f'"{producto.nombre}" se registró sin existencias: aparecerá como agotado.')
            return redirect('producto_admin_list')
        messages.error(request, 'Revisa los campos marcados en rojo.')
    return render(request, 'adopciones/productos/producto_form.html', {
        'form': form, 'title': 'Registrar producto',
    })
