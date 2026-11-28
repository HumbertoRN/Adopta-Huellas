import re

from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm

from .form_mixins import StyledFormMixin
from .models import Pet, User
from .permissions import is_admin

PHONE_RE = re.compile(r'^\+?[\d\s-]{10,15}$')
NAME_RE = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]+$")


def validate_phone(value):
    if value and not PHONE_RE.match(value):
        raise forms.ValidationError('Teléfono inválido: usa de 10 a 15 dígitos (puede llevar +, espacios o guiones).')
    return value


class RegisterForm(StyledFormMixin, UserCreationForm):
    email = forms.EmailField(required=True, label='Correo electrónico')
    phone = forms.CharField(required=False, label='Teléfono', max_length=20)

    class Meta:
        model = User
        fields = ('username', 'email', 'phone', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Ya existe una cuenta con este correo.')
        return email

    def clean_phone(self):
        return validate_phone(self.cleaned_data.get('phone', '').strip())


class PetForm(StyledFormMixin, forms.ModelForm):
    image = forms.ImageField(
        required=False,
        label='Foto principal',
        help_text='JPG, PNG o WEBP. Máximo 5 MB. Si subes una nueva, reemplaza la principal.',
    )

    class Meta:
        model = Pet
        fields = ['shelter', 'name', 'species', 'breed', 'age', 'gender', 'size',
                  'adoption_status', 'health_status', 'description']
        labels = {
            'shelter': 'Refugio',
            'name': 'Nombre',
            'species': 'Especie',
            'breed': 'Raza',
            'age': 'Edad (en meses)',
            'gender': 'Sexo',
            'size': 'Tamaño',
            'adoption_status': 'Estado de adopción',
            'health_status': 'Estado de salud',
            'description': 'Descripción',
        }
        widgets = {
            'age': forms.NumberInput(attrs={'min': 0, 'max': 360}),
            'description': forms.Textarea(),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo el ADMIN elige refugio; el admin de refugio siempre usa el suyo
        if user is not None and not is_admin(user):
            self.fields.pop('shelter')

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if len(name) < 2:
            raise forms.ValidationError('El nombre debe tener al menos 2 caracteres.')
        if not NAME_RE.match(name):
            raise forms.ValidationError('El nombre solo puede contener letras y espacios.')
        return name.title()

    def clean_age(self):
        age = self.cleaned_data['age']
        if age > 360:
            raise forms.ValidationError('La edad no puede ser mayor a 360 meses (30 años).')
        return age

    def clean_image(self):
        image = self.cleaned_data.get('image')
        if image and image.size > settings.MAX_UPLOAD_SIZE:
            raise forms.ValidationError('La imagen pesa más de 5 MB.')
        return image

    def clean(self):
        cleaned = super().clean()
        species = cleaned.get('species')
        breed = cleaned.get('breed')
        if species and breed and breed.species_id != species.id:
            self.add_error('breed', f'La raza "{breed.name}" no pertenece a la especie {species.name}.')
        return cleaned
