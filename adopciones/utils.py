from django.core.paginator import Paginator


def paginar(request, queryset, por_pagina):
    """Regresa la página que viene en ?page=. Si el número no es válido regresa la primera o la última."""
    return Paginator(queryset, por_pagina).get_page(request.GET.get('page'))


def filtros_sin_pagina(request):
    """Los filtros actuales (?q=...&categoria=...) sin el número de página.

    Se usa en los enlaces de la paginación para no perder la búsqueda al cambiar de página.
    """
    params = request.GET.copy()
    params.pop('page', None)
    return params.urlencode()
