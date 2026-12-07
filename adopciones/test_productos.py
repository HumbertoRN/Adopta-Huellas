from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import DetallePedido, Pedido, Producto, User


class ProductosSprint5Tests(TestCase):
    """Sprint 5 (Mariano): administrar productos con mensajes y validaciones."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user('admin1', 'admin@test.com', 'Clave12345!', role='ADMIN')
        cls.cliente = User.objects.create_user('ana', 'ana@test.com', 'Clave12345!')
        cls.pelota = Producto.objects.create(nombre='Pelota', precio=Decimal('50.00'), existencias=10, categoria='JUGUETE')
        cls.arena = Producto.objects.create(nombre='Arena', precio=Decimal('80.00'), existencias=0, categoria='HIGIENE')

    def datos(self, **extra):
        data = {'nombre': 'Collar rojo', 'categoria': 'ACCESORIO', 'precio': '120.00',
                'existencias': 15, 'disponible': 'on', 'descripcion': ''}
        data.update(extra)
        return data

    def test_solo_el_admin_entra(self):
        self.assertRedirects(self.client.get(reverse('producto_admin_list')), '/login/?next=/manage/productos/')
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(reverse('producto_admin_list')).status_code, 403)
        self.assertEqual(self.client.post(reverse('producto_create'), self.datos()).status_code, 403)

    def test_lista_con_filtro_de_existencias(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('producto_admin_list'), {'estado': 'agotado'})
        self.assertEqual([p.nombre for p in response.context['page_obj']], ['Arena'])

    def test_registrar_producto_con_mensaje(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('producto_create'), self.datos(), follow=True)
        self.assertRedirects(response, reverse('producto_admin_list'))
        self.assertContains(response, 'Se registró el producto')
        self.assertTrue(Producto.objects.filter(nombre='Collar rojo').exists())

    def test_no_permite_existencias_negativas_ni_precio_cero(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('producto_create'), self.datos(existencias=-3, precio='0'))
        self.assertContains(response, 'no pueden ser negativas')
        self.assertContains(response, 'mayor a 0')
        self.assertContains(response, 'Revisa los campos')
        self.assertFalse(Producto.objects.filter(nombre='Collar rojo').exists())

    def test_no_permite_nombre_repetido(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('producto_create'), self.datos(nombre='PELOTA'))
        self.assertContains(response, 'Ya existe un producto con ese nombre')

    def test_editar_avisa_stock_bajo(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('producto_update', args=[self.pelota.id]),
                                    self.datos(nombre='Pelota', existencias=2), follow=True)
        self.assertContains(response, 'Se guardaron los cambios')
        self.assertContains(response, 'stock bajo')
        self.pelota.refresh_from_db()
        self.assertEqual(self.pelota.existencias, 2)

    def test_eliminar_producto(self):
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('producto_delete', args=[self.arena.id])), '¿Eliminar el producto?')
        response = self.client.post(reverse('producto_delete', args=[self.arena.id]), follow=True)
        self.assertContains(response, 'Se eliminó el producto')
        self.assertFalse(Producto.objects.filter(pk=self.arena.pk).exists())

    def test_no_elimina_producto_con_ventas(self):
        pedido = Pedido.objects.create(usuario=self.cliente, total=Decimal('50.00'))
        DetallePedido.objects.create(pedido=pedido, producto=self.pelota, cantidad=1, precio_unitario=Decimal('50.00'))
        self.client.force_login(self.admin)
        response = self.client.post(reverse('producto_delete', args=[self.pelota.id]), follow=True)
        self.assertContains(response, 'ya tiene ventas registradas')
        self.assertTrue(Producto.objects.filter(pk=self.pelota.pk).exists())
