from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import Carrito, DetallePedido, ItemCarrito, Pedido, Producto, User


class PedidosSprint5Tests(TestCase):
    """Sprint 5 (Lara): confirmar compra, descontar existencias y mis pedidos."""

    @classmethod
    def setUpTestData(cls):
        cls.ana = User.objects.create_user('ana', 'ana@test.com', 'Clave12345!')
        cls.beto = User.objects.create_user('beto', 'beto@test.com', 'Clave12345!')
        cls.croquetas = Producto.objects.create(nombre='Croquetas', precio=Decimal('100.00'), existencias=5)
        cls.pelota = Producto.objects.create(nombre='Pelota', precio=Decimal('50.50'), existencias=10)

    def llenar_carrito(self, usuario, *productos_y_cantidades):
        carrito, _ = Carrito.objects.get_or_create(usuario=usuario)
        for producto, cantidad in productos_y_cantidades:
            ItemCarrito.objects.create(carrito=carrito, producto=producto, cantidad=cantidad, precio_unitario=producto.precio)

    def test_compra_crea_pedido_y_descuenta_existencias(self):
        self.llenar_carrito(self.ana, (self.croquetas, 2), (self.pelota, 4))
        self.client.force_login(self.ana)
        response = self.client.post(reverse('checkout'), follow=True)

        pedido = Pedido.objects.get(usuario=self.ana)
        self.assertRedirects(response, reverse('pedido_detalle', args=[pedido.id]))
        self.assertContains(response, 'Compra confirmada')
        self.assertEqual(pedido.total, Decimal('402.00'))  # 100 x 2 + 50.50 x 4
        self.assertEqual(pedido.detalles.count(), 2)

        self.croquetas.refresh_from_db()
        self.pelota.refresh_from_db()
        self.assertEqual(self.croquetas.existencias, 3)
        self.assertEqual(self.pelota.existencias, 6)
        self.assertFalse(ItemCarrito.objects.filter(carrito__usuario=self.ana).exists())

    def test_no_vende_sin_stock_suficiente(self):
        self.llenar_carrito(self.ana, (self.pelota, 1), (self.croquetas, 4))
        Producto.objects.filter(pk=self.croquetas.pk).update(existencias=2)  # alguien compró antes
        self.client.force_login(self.ana)
        response = self.client.post(reverse('checkout'), follow=True)

        self.assertRedirects(response, reverse('cart_detail'))
        self.assertContains(response, 'Ya no hay suficientes piezas de')
        # Todo o nada: no se creó el pedido ni se descontó la pelota
        self.assertFalse(Pedido.objects.exists())
        self.pelota.refresh_from_db()
        self.assertEqual(self.pelota.existencias, 10)
        self.assertEqual(ItemCarrito.objects.filter(carrito__usuario=self.ana).count(), 2)

    def test_carrito_vacio_no_compra(self):
        self.client.force_login(self.ana)
        response = self.client.post(reverse('checkout'), follow=True)
        self.assertContains(response, 'Tu carrito está vacío')
        self.assertFalse(Pedido.objects.exists())

    def test_comprar_solo_por_post_y_con_sesion(self):
        self.assertRedirects(self.client.post(reverse('checkout')), '/login/?next=/carrito/comprar/')
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(reverse('checkout')).status_code, 405)

    def test_mis_pedidos_solo_muestra_los_propios(self):
        Pedido.objects.create(usuario=self.ana, total=Decimal('100.00'))
        pedido_beto = Pedido.objects.create(usuario=self.beto, total=Decimal('50.00'))
        self.client.force_login(self.ana)
        response = self.client.get(reverse('mis_pedidos'))
        self.assertEqual(response.context['page_obj'].paginator.count, 1)
        self.assertEqual(self.client.get(reverse('pedido_detalle', args=[pedido_beto.id])).status_code, 404)

    def test_detalle_del_pedido(self):
        pedido = Pedido.objects.create(usuario=self.ana, total=Decimal('201.00'))
        DetallePedido.objects.create(pedido=pedido, producto=self.pelota, cantidad=2, precio_unitario=Decimal('50.50'))
        DetallePedido.objects.create(pedido=pedido, producto=self.croquetas, cantidad=1, precio_unitario=Decimal('100.00'))
        self.client.force_login(self.ana)
        response = self.client.get(reverse('pedido_detalle', args=[pedido.id]))
        self.assertContains(response, pedido.folio)
        self.assertContains(response, 'Pelota')
        self.assertContains(response, '$201.00')

    def test_menu_muestra_mis_pedidos(self):
        self.client.force_login(self.ana)
        self.assertContains(self.client.get(reverse('home')), reverse('mis_pedidos'))
