from django import forms

from .form_mixins import StyledFormMixin
from .forms import validate_phone
from .models import Breed, Shelter, Species, User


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
    """El ADMIN asigna roles y refugio a los usuarios (control de permisos)."""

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
