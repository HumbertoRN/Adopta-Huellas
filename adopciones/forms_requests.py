from django import forms

from .form_mixins import StyledFormMixin
from .models import AdoptionRequest


class AdoptionRequestForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = AdoptionRequest
        fields = ['message']
        labels = {'message': '¿Por qué quieres adoptar a esta mascota?'}
        widgets = {
            'message': forms.Textarea(attrs={
                'placeholder': 'Cuéntanos sobre tu hogar, tu experiencia con mascotas y tu disponibilidad.',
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
