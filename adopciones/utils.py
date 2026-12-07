from django.core.paginator import Paginator


# Regresa la página que viene en ?page=
def paginar(request, queryset, por_pagina):
    return Paginator(queryset, por_pagina).get_page(request.GET.get('page'))


# Filtros actuales sin el número de página, para no perderlos al cambiar de página
def filtros_sin_pagina(request):
    params = request.GET.copy()
    params.pop('page', None)
    return params.urlencode()
