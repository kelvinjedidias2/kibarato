from django import forms

from .models import Store


class StoreForm(forms.ModelForm):
    class Meta:
        model = Store
        fields = ("name", "slug", "public")
        labels = {"name": "Nome", "slug": "Identificador na URL", "public": "Publicar catálogo"}
