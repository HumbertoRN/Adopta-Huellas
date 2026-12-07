from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import Producto
from .views_tienda import PRODUCTOS_POR_PAGINA


class TiendaSprint5Tests(TestCase):
    """Sprint 5 (Alexis): búsqueda, filtros, orden y paginación de la tienda."""

    @classmethod
    def setUpTestData(cls):
        # 10 juguetes + 2 alimentos + 1 oculto
        for i in range(1, 11):
            Producto.objects.create(nombre=f'Pelota {i:02d}', precio=Decimal(10 * i), existencias=5, categoria='JUGUETE')
        Producto.objects.create(nombre='Croquetas adulto', precio=Decimal('300.00'), existencias=8, categoria='ALIMENTO')
        Producto.objects.create(nombre='Croquetas cachorro', precio=Decimal('250.00'), existencias=8, categoria='ALIMENTO')
        Producto.objects.create(nombre='Pelota oculta', precio=Decimal('5.00'), existencias=5, categoria='JUGUETE', disponible=False)

    def nombres(self, response):
        return [p.nombre for p in response.context['page_obj']]

    def get(self, **params):
        return self.client.get(reverse('product_list'), params)

    def test_busqueda_por_nombre(self):
        response = self.get(q='croquetas')
        self.assertEqual(self.nombres(response), ['Croquetas adulto', 'Croquetas cachorro'])

    def test_busqueda_sin_resultados_muestra_mensaje(self):
        response = self.get(q='no existe')
        self.assertEqual(response.context['page_obj'].paginator.count, 0)
        self.assertContains(response, 'No hay productos que coincidan')

    def test_limpiar_busqueda_regresa_todo(self):
        response = self.get(q='croquetas')
        self.assertContains(response, 'Limpiar búsqueda')
        response = self.get()
        self.assertEqual(response.context['page_obj'].paginator.count, 12)  # el oculto no sale

    def test_filtro_por_categoria(self):
        response = self.get(categoria='ALIMENTO')
        self.assertEqual(len(self.nombres(response)), 2)

    def test_busqueda_y_categoria_combinadas(self):
        self.assertEqual(self.get(q='pelota', categoria='ALIMENTO').context['page_obj'].paginator.count, 0)
        self.assertEqual(self.get(q='cachorro', categoria='ALIMENTO').context['page_obj'].paginator.count, 1)

    def test_categoria_invalida_se_ignora(self):
        self.assertEqual(self.get(categoria='NO_EXISTE').context['page_obj'].paginator.count, 12)

    def test_contador_por_categoria(self):
        chips = {chip['label']: chip['total'] for chip in self.get().context['chips']}
        self.assertEqual(chips['Todo'], 12)
        self.assertEqual(chips['Juguete'], 10)
        self.assertEqual(chips['Alimento'], 2)
        self.assertEqual(chips['Higiene'], 0)

    def test_paginacion(self):
        primera = self.get()
        self.assertEqual(len(self.nombres(primera)), PRODUCTOS_POR_PAGINA)
        self.assertTrue(primera.context['page_obj'].has_next())
        segunda = self.get(page=2)
        self.assertEqual(len(self.nombres(segunda)), 12 - PRODUCTOS_POR_PAGINA)
        # Una página que no existe muestra la última en vez de error
        self.assertEqual(self.get(page=99).context['page_obj'].number, 2)

    def test_paginacion_conserva_los_filtros(self):
        response = self.get(categoria='JUGUETE', q='pelota')
        self.assertEqual(response.context['page_obj'].paginator.num_pages, 2)
        # El enlace a la página 2 lleva la categoría y la búsqueda
        self.assertRegex(response.content.decode(), r'page=2&(amp;)?categoria=JUGUETE&(amp;)?q=pelota')

    def test_ordenar_por_precio(self):
        baratos = self.nombres(self.get(orden='precio_asc'))
        self.assertEqual(baratos[0], 'Pelota 01')
        caros = self.nombres(self.get(orden='precio_desc'))
        self.assertEqual(caros[0], 'Croquetas adulto')
