import re

from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm

from .models import AdoptionRequest, Breed, Pet, Producto, Shelter, Species, User
from .permissions import is_admin


# ===== Estilos =====

INPUT_CLASSES = (
    'w-full px-4 py-2.5 border border-stone-300 rounded-lg bg-white text-stone-800 '
    'placeholder:text-stone-400 focus:outline-none focus:border-guinda focus:ring-2 focus:ring-guinda/20 '
    'file:mr-4 file:px-4 file:py-1.5 file:rounded-md file:border-0 file:bg-guinda-light '
    'file:text-guinda file:font-semibold'
)
CHECKBOX_CLASSES = 'h-4 w-4 accent-[#7A1131]'


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs['class'] = CHECKBOX_CLASSES
            else:
                widget.attrs['class'] = f"{widget.attrs.get('class', '')} {INPUT_CLASSES}".strip()
            if isinstance(widget, forms.Textarea):
                widget.attrs.setdefault('rows', 4)


# ===== Registro y mascotas =====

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
        # Solo el admin general puede elegir el refugio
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


# ===== Solicitudes =====

class AdoptionRequestForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = AdoptionRequest
        fields = ['message']
        labels = {'message': '¿Por qué quieres adoptar a esta mascota?'}
        widgets = {
            'message': forms.Textarea(attrs={
                'placeholder': 'Ej. vivo en casa con patio, ya he tenido perros y trabajo medio tiempo.',
                'maxlength': 1000,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['message'].required = True

    def clean_message(self):
        message = (self.cleaned_data.get('message') or '').strip()
        if len(message) < 20:
            raise forms.ValidationError('Escribe al menos 20 caracteres para que el refugio te conozca.')
        if len(message) > 1000:
            raise forms.ValidationError('El mensaje no puede pasar de 1000 caracteres.')
        return message


# ===== Catálogos =====

class ShelterForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Shelter
        fields = ['name', 'address', 'phone', 'email', 'description']
        labels = {
            'name': 'Nombre del refugio', 'address': 'Dirección', 'phone': 'Teléfono',
            'email': 'Correo', 'description': 'Descripción',
        }
        widgets = {'description': forms.Textarea()}

    def clean_name(self):
        name = self.cleaned_data['name'].strip()
        if len(name) < 3:
            raise forms.ValidationError('El nombre debe tener al menos 3 caracteres.')
        qs = Shelter.objects.filter(name__iexact=name).exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError('Ya existe un refugio con ese nombre.')
        return name

    def clean_address(self):
        address = self.cleaned_data['address'].strip()
        if len(address) < 10:
            raise forms.ValidationError('Escribe una dirección completa (mínimo 10 caracteres).')
        return address

    def clean_phone(self):
        return validate_phone((self.cleaned_data.get('phone') or '').strip())


class SpeciesForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Species
        fields = ['name']
        labels = {'name': 'Nombre de la especie'}

    def clean_name(self):
        name = self.cleaned_data['name'].strip().capitalize()
        if len(name) < 2:
            raise forms.ValidationError('Nombre demasiado corto.')
        if Species.objects.filter(name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Esa especie ya existe.')
        return name


class BreedForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Breed
        fields = ['species', 'name']
        labels = {'species': 'Especie', 'name': 'Nombre de la raza'}

    def clean(self):
        cleaned = super().clean()
        species, name = cleaned.get('species'), (cleaned.get('name') or '').strip()
        if len(name) < 2:
            self.add_error('name', 'Nombre demasiado corto.')
        elif species and Breed.objects.filter(species=species, name__iexact=name).exclude(pk=self.instance.pk).exists():
            self.add_error('name', f'La raza "{name}" ya existe para {species.name}.')
        cleaned['name'] = name
        return cleaned


class UserRoleForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ['role', 'shelter', 'is_active']
        labels = {'role': 'Rol', 'shelter': 'Refugio (solo para admin de refugio)', 'is_active': 'Cuenta activa'}

    def clean(self):
        cleaned = super().clean()
        role, shelter = cleaned.get('role'), cleaned.get('shelter')
        if role == 'SHELTER_ADMIN' and not shelter:
            self.add_error('shelter', 'Un administrador de refugio necesita un refugio asignado.')
        if role != 'SHELTER_ADMIN':
            cleaned['shelter'] = None
        return cleaned


# ===== Tienda =====

class ProductoForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Producto
        fields = ['nombre', 'categoria', 'precio', 'existencias', 'disponible', 'descripcion', 'imagen']
        labels = {
            'nombre': 'Nombre del producto',
            'categoria': 'Categoría',
            'precio': 'Precio (MXN)',
            'existencias': 'Existencias',
            'disponible': 'Visible en la tienda',
            'descripcion': 'Descripción',
            'imagen': 'Imagen',
        }
        help_texts = {
            'existencias': f'Con {Producto.STOCK_BAJO} piezas o menos se marca como "stock bajo".',
            'imagen': 'JPG, PNG o WEBP. Máximo 5 MB.',
        }
        widgets = {
            'precio': forms.NumberInput(attrs={'min': '0.01', 'step': '0.01'}),
            'existencias': forms.NumberInput(attrs={'min': 0}),
            'descripcion': forms.Textarea(),
        }
        error_messages = {
            'existencias': {'min_value': 'Las existencias no pueden ser negativas.'},
        }

    def clean_nombre(self):
        nombre = self.cleaned_data['nombre'].strip()
        if len(nombre) < 3:
            raise forms.ValidationError('El nombre debe tener al menos 3 caracteres.')
        if Producto.objects.filter(nombre__iexact=nombre).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('Ya existe un producto con ese nombre.')
        return nombre

    def clean_precio(self):
        precio = self.cleaned_data['precio']
        if precio is not None and precio <= 0:
            raise forms.ValidationError('El precio debe ser mayor a 0.')
        return precio

    def clean_imagen(self):
        imagen = self.cleaned_data.get('imagen')
        if imagen and imagen.size > settings.MAX_UPLOAD_SIZE:
            raise forms.ValidationError('La imagen pesa más de 5 MB.')
        return imagen
