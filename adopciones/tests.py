from django.test import TestCase
from django.urls import reverse

from .models import AdoptionRequest, Breed, Pet, Shelter, Species, User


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
