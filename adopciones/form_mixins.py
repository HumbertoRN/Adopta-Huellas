from django import forms

INPUT_CLASSES = (
    'w-full px-4 py-2 border border-slate-300 rounded-md bg-white '
    'focus:outline-none focus:ring-2 focus:ring-guinda'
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
