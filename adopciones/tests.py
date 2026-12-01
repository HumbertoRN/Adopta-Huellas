from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import AdoptionRequest, Breed, Carrito, ItemCarrito, Pet, Producto, Shelter, Species, User


class Sprint3Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.shelter_a = Shelter.objects.create(name='Refugio A', address='Calle Uno 123, Tijuana')
        cls.shelter_b = Shelter.objects.create(name='Refugio B', address='Calle Dos 456, Tijuana')
        cls.dog = Species.objects.create(name='Perro')
        cls.cat = Species.objects.create(name='Gato')
        cls.beagle = Breed.objects.create(species=cls.dog, name='Beagle')

        cls.admin = User.objects.create_user('admin1', 'admin@test.com', 'Clave12345!', role='ADMIN')
        cls.staff_a = User.objects.create_user('refa', 'a@test.com', 'Clave12345!', role='SHELTER_ADMIN', shelter=cls.shelter_a)
        cls.staff_b = User.objects.create_user('refb', 'b@test.com', 'Clave12345!', role='SHELTER_ADMIN', shelter=cls.shelter_b)
        cls.adopter = User.objects.create_user('ana', 'ana@test.com', 'Clave12345!')

        cls.pet_a = Pet.objects.create(shelter=cls.shelter_a, name='Firulais', species=cls.dog,
                                       breed=cls.beagle, age=12, gender='MALE', size='MEDIUM')

    def login(self, user):
        self.client.force_login(user)

    def pet_data(self, **extra):
        data = {'name': 'Luna', 'species': self.dog.id, 'breed': self.beagle.id, 'age': 10,
                'gender': 'FEMALE', 'size': 'SMALL', 'adoption_status': 'AVAILABLE'}
        data.update(extra)
        return data

    def test_dashboard_requiere_rol(self):
        self.assertRedirects(self.client.get(reverse('dashboard')), '/login/?next=/dashboard/')
        self.login(self.adopter)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 403)
        self.login(self.staff_a)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 200)
        self.login(self.admin)
        response = self.client.get(reverse('dashboard'))
        self.assertContains(response, 'Usuarios')

    def test_refugio_crea_mascota_en_su_refugio(self):
        self.login(self.staff_a)
        response = self.client.post(reverse('pet_create'), self.pet_data(shelter=self.shelter_b.id))
        self.assertRedirects(response, reverse('pet_list'))
        self.assertEqual(Pet.objects.get(name='Luna').shelter, self.shelter_a)

    def test_validacion_raza_de_otra_especie(self):
        self.login(self.staff_a)
        response = self.client.post(reverse('pet_create'), self.pet_data(species=self.cat.id))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'no pertenece a la especie')
        self.assertFalse(Pet.objects.filter(name='Luna').exists())

    def test_refugio_no_edita_ni_elimina_mascota_ajena(self):
        self.login(self.staff_b)
        self.assertEqual(self.client.get(reverse('pet_update', args=[self.pet_a.id])).status_code, 403)
        self.assertEqual(self.client.post(reverse('pet_delete', args=[self.pet_a.id])).status_code, 403)
        self.assertTrue(Pet.objects.filter(pk=self.pet_a.pk).exists())

    def test_adoptante_no_entra_al_crud(self):
        self.login(self.adopter)
        self.assertEqual(self.client.get(reverse('pet_list')).status_code, 403)
        self.assertEqual(self.client.post(reverse('pet_delete', args=[self.pet_a.id])).status_code, 403)
        self.assertEqual(self.client.get(reverse('catalog_list', args=['species'])).status_code, 403)

    def test_flujo_completo_de_solicitud(self):
        self.login(self.adopter)
        response = self.client.post(reverse('request_create', args=[self.pet_a.id]),
                                    {'message': 'Tengo patio grande y experiencia con perros.'})
        self.assertRedirects(response, reverse('my_requests'))
        solicitud = AdoptionRequest.objects.get(user=self.adopter)

        self.login(self.staff_b)
        self.assertEqual(self.client.post(reverse('request_approve', args=[solicitud.id])).status_code, 403)

        self.login(self.staff_a)
        self.client.post(reverse('request_approve', args=[solicitud.id]))
        solicitud.refresh_from_db()
        self.pet_a.refresh_from_db()
        self.assertEqual(solicitud.status, 'APPROVED')
        self.assertEqual(self.pet_a.adoption_status, 'ADOPTED')

    def test_mensaje_corto_no_valido(self):
        self.login(self.adopter)
        response = self.client.post(reverse('request_create', args=[self.pet_a.id]), {'message': 'hola'})
        self.assertContains(response, 'al menos 20 caracteres')

    def test_cancelar_solo_por_post_y_solo_propias(self):
        solicitud = AdoptionRequest.objects.create(user=self.adopter, pet=self.pet_a, message='x' * 30)
        self.login(self.adopter)
        self.assertEqual(self.client.get(reverse('request_cancel', args=[solicitud.id])).status_code, 405)
        otro = User.objects.create_user('beto', 'beto@test.com', 'Clave12345!')
        self.login(otro)
        self.assertEqual(self.client.post(reverse('request_cancel', args=[solicitud.id])).status_code, 403)

    def test_admin_crud_especies(self):
        self.login(self.admin)
        self.client.post(reverse('catalog_create', args=['species']), {'name': 'conejo'})
        self.assertTrue(Species.objects.filter(name='Conejo').exists())
        response = self.client.post(reverse('catalog_create', args=['species']), {'name': 'PERRO'})
        self.assertContains(response, 'ya existe')
        response = self.client.post(reverse('catalog_delete', args=['species', self.dog.id]), follow=True)
        self.assertContains(response, 'tiene mascotas registradas')
        self.assertTrue(Species.objects.filter(pk=self.dog.pk).exists())

    def test_admin_asigna_rol(self):
        self.login(self.admin)
        response = self.client.post(reverse('user_update', args=[self.adopter.pk]),
                                    {'role': 'SHELTER_ADMIN', 'is_active': 'on'})
        self.assertContains(response, 'necesita un refugio')
        self.client.post(reverse('user_update', args=[self.adopter.pk]),
                         {'role': 'SHELTER_ADMIN', 'shelter': self.shelter_b.pk, 'is_active': 'on'})
        self.adopter.refresh_from_db()
        self.assertEqual(self.adopter.role, 'SHELTER_ADMIN')

    def test_logout_solo_post(self):
        self.login(self.adopter)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('logout')), reverse('home'))


class CarritoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ana = User.objects.create_user('ana', 'ana@test.com', 'Clave12345!')
        cls.beto = User.objects.create_user('beto', 'beto@test.com', 'Clave12345!')
        cls.croquetas = Producto.objects.create(nombre='Croquetas', precio=Decimal('100.00'), existencias=3)
        cls.pelota = Producto.objects.create(nombre='Pelota', precio=Decimal('50.50'), existencias=10)
        cls.agotado = Producto.objects.create(nombre='Arena', precio=Decimal('80.00'), existencias=0)

    def agregar(self, producto):
        return self.client.post(reverse('add_to_cart', args=[producto.id]))

    # --- Agregar productos ---

    def test_agregar_crea_item_con_precio_del_momento(self):
        self.client.force_login(self.ana)
        self.agregar(self.croquetas)
        item = ItemCarrito.objects.get(carrito__usuario=self.ana)
        self.assertEqual(item.cantidad, 1)
        self.assertEqual(item.precio_unitario, Decimal('100.00'))

    def test_agregar_dos_veces_incrementa_cantidad(self):
        self.client.force_login(self.ana)
        self.agregar(self.croquetas)
        self.agregar(self.croquetas)
        self.assertEqual(ItemCarrito.objects.count(), 1)
        self.assertEqual(ItemCarrito.objects.get().cantidad, 2)

    def test_no_agrega_producto_agotado(self):
        self.client.force_login(self.ana)
        response = self.agregar(self.agotado)
        self.assertFalse(ItemCarrito.objects.exists())
        self.assertContains(self.client.get(response.url), 'no está disponible')

    def test_no_pasa_de_las_existencias(self):
        self.client.force_login(self.ana)
        for _ in range(5):
            self.agregar(self.croquetas)
        self.assertEqual(ItemCarrito.objects.get().cantidad, 3)

    # --- Cantidades, eliminar y totales ---

    def test_actualizar_cantidad_y_total(self):
        self.client.force_login(self.ana)
        self.agregar(self.croquetas)
        self.agregar(self.pelota)
        item = ItemCarrito.objects.get(producto=self.pelota)
        self.client.post(reverse('cart_update', args=[item.id]), {'accion': 'fijar', 'cantidad': 4})
        item.refresh_from_db()
        self.assertEqual(item.cantidad, 4)
        response = self.client.get(reverse('cart_detail'))
        self.assertEqual(response.context['total'], Decimal('302.00'))  # 100 + 50.50 x 4

    def test_cantidad_cero_o_mayor_a_existencias_no_se_guarda(self):
        self.client.force_login(self.ana)
        self.agregar(self.croquetas)
        item = ItemCarrito.objects.get()
        self.client.post(reverse('cart_update', args=[item.id]), {'accion': 'restar'})
        self.client.post(reverse('cart_update', args=[item.id]), {'accion': 'fijar', 'cantidad': 99})
        item.refresh_from_db()
        self.assertEqual(item.cantidad, 1)

    def test_eliminar_producto(self):
        self.client.force_login(self.ana)
        self.agregar(self.croquetas)
        item = ItemCarrito.objects.get()
        self.client.post(reverse('cart_remove', args=[item.id]))
        self.assertFalse(ItemCarrito.objects.exists())
        self.assertContains(self.client.get(reverse('cart_detail')), 'Tu carrito está vacío')

    # --- Persistencia y seguridad ---

    def test_carrito_se_conserva_al_volver_a_iniciar_sesion(self):
        self.client.force_login(self.ana)
        self.agregar(self.pelota)
        self.client.post(reverse('logout'))
        self.client.login(username='ana', password='Clave12345!')
        self.assertContains(self.client.get(reverse('cart_detail')), 'Pelota')

    def test_sin_sesion_redirige_al_login(self):
        response = self.client.get(reverse('cart_detail'))
        self.assertRedirects(response, '/login/?next=/carrito/')

    def test_no_puede_tocar_el_carrito_de_otro(self):
        carrito_ana = Carrito.objects.create(usuario=self.ana)
        item = ItemCarrito.objects.create(carrito=carrito_ana, producto=self.pelota, cantidad=2, precio_unitario=self.pelota.precio)
        self.client.force_login(self.beto)
        self.assertNotContains(self.client.get(reverse('cart_detail')), 'Pelota')
        self.assertEqual(self.client.post(reverse('cart_update', args=[item.id]), {'accion': 'sumar'}).status_code, 403)
        self.assertEqual(self.client.post(reverse('cart_remove', args=[item.id])).status_code, 403)
        item.refresh_from_db()
        self.assertEqual(item.cantidad, 2)

    def test_eliminar_solo_por_post(self):
        self.client.force_login(self.ana)
        self.agregar(self.croquetas)
        item = ItemCarrito.objects.get()
        self.assertEqual(self.client.get(reverse('cart_remove', args=[item.id])).status_code, 405)

    # --- Vaciar carrito ---

    def test_vaciar_carrito_solo_borra_el_propio(self):
        carrito_beto = Carrito.objects.create(usuario=self.beto)
        ItemCarrito.objects.create(carrito=carrito_beto, producto=self.pelota, cantidad=1, precio_unitario=self.pelota.precio)
        self.client.force_login(self.ana)
        self.agregar(self.croquetas)
        self.agregar(self.pelota)
        self.client.post(reverse('cart_clear'))
        self.assertFalse(ItemCarrito.objects.filter(carrito__usuario=self.ana).exists())
        self.assertEqual(ItemCarrito.objects.filter(carrito__usuario=self.beto).count(), 1)

    def test_vaciar_solo_por_post_y_con_sesion(self):
        self.assertRedirects(self.client.post(reverse('cart_clear')), '/login/?next=/carrito/vaciar/')
        self.client.force_login(self.ana)
        self.assertEqual(self.client.get(reverse('cart_clear')).status_code, 405)

    # --- Detalle de producto ---

    def test_detalle_muestra_producto_y_cuantos_hay_en_el_carrito(self):
        self.client.force_login(self.ana)
        self.agregar(self.pelota)
        response = self.client.get(reverse('product_detail', args=[self.pelota.id]))
        self.assertContains(response, 'Pelota')
        self.assertEqual(response.context['en_carrito'], 1)

    def test_agregar_desde_detalle_regresa_al_detalle(self):
        self.client.force_login(self.ana)
        detalle = reverse('product_detail', args=[self.pelota.id])
        response = self.client.post(reverse('add_to_cart', args=[self.pelota.id]), {'next': detalle})
        self.assertRedirects(response, detalle)

    def test_no_redirige_a_otro_sitio(self):
        self.client.force_login(self.ana)
        response = self.client.post(reverse('add_to_cart', args=[self.pelota.id]), {'next': 'https://sitio-malo.com/'})
        self.assertRedirects(response, reverse('product_list'))

    def test_producto_no_disponible_da_404(self):
        self.pelota.disponible = False
        self.pelota.save()
        self.assertEqual(self.client.get(reverse('product_detail', args=[self.pelota.id])).status_code, 404)
