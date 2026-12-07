from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import DetallePedido, Pedido, Producto, Shelter, User


class DashboardSprint5Tests(TestCase):
    """Sprint 5 (Humberto): estadísticas de la tienda en el dashboard."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('admin1', 'admin@test.com', 'Clave12345!', role='ADMIN')
        refugio = Shelter.objects.create(name='Refugio A', address='Calle Uno 123, Tijuana')
        cls.staff = User.objects.create_user('refa', 'a@test.com', 'Clave12345!', role='SHELTER_ADMIN', shelter=refugio)
        cls.cliente = User.objects.create_user('ana', 'ana@test.com', 'Clave12345!')

        Producto.objects.create(nombre='Croquetas', precio=Decimal('100.00'), existencias=20, categoria='ALIMENTO')
        Producto.objects.create(nombre='Pelota', precio=Decimal('50.00'), existencias=3, categoria='JUGUETE')
        arena = Producto.objects.create(nombre='Arena', precio=Decimal('80.00'), existencias=0, categoria='HIGIENE')

        pedido = Pedido.objects.create(usuario=cls.cliente, total=Decimal('160.00'))
        DetallePedido.objects.create(pedido=pedido, producto=arena, cantidad=2, precio_unitario=Decimal('80.00'))

    def tarjetas(self, response):
        return {card['label']: card['value'] for card in response.context['tienda_cards']}

    def test_admin_ve_estadisticas_de_la_tienda(self):
        self.client.force_login(self.admin)
        tarjetas = self.tarjetas(self.client.get(reverse('dashboard')))
        self.assertEqual(tarjetas['Productos registrados'], 3)
        self.assertEqual(tarjetas['Categorías'], len(Producto.CATEGORIA_CHOICES))
        self.assertEqual(tarjetas['Con existencias'], 2)
        self.assertEqual(tarjetas['Stock bajo'], 1)
        self.assertEqual(tarjetas['Agotados'], 1)
        self.assertEqual(tarjetas['Ventas realizadas'], 1)

    def test_admin_ve_usuarios_registrados(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('dashboard'))
        usuarios = {card['label']: card['value'] for card in response.context['cards']}['Usuarios registrados']
        self.assertEqual(usuarios, User.objects.count())

    def test_productos_por_resurtir(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('dashboard'))
        nombres = [p.nombre for p in response.context['por_resurtir']]
        self.assertEqual(nombres, ['Arena', 'Pelota'])  # primero el agotado
        self.assertContains(response, 'Productos por resurtir')

    def test_refugio_no_ve_la_tienda(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.context['tienda_cards'], [])
        self.assertNotContains(response, 'Productos por resurtir')

    def test_menu_muestra_productos_solo_al_admin(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('home')), reverse('producto_admin_list'))
        self.client.force_login(self.cliente)
        self.assertNotContains(self.client.get(reverse('home')), reverse('producto_admin_list'))
