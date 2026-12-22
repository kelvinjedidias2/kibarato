from django import forms

from .models import Store


class StoreForm(forms.ModelForm):
    class Meta:
        model = Store
        fields = ("name", "slug", "public")
        labels = {"name": "Nome", "slug": "Identificador na URL", "public": "Publicar catálogo"}


from django.contrib.auth.forms import UserCreationForm
from products.models import Product
from .models import StoreMembership, StoreProduct


class EmployeeForm(UserCreationForm):
    """Cria uma conta nova: não vincula contas de terceiros por nome de usuário."""
    role = forms.ChoiceField(choices=StoreMembership.Role.choices, label="Função")


class MembershipForm(forms.ModelForm):
    class Meta:
        model = StoreMembership
        fields = ("role", "active")
        labels = {"role": "Função", "active": "Acesso ativo"}


class OfferCreateForm(forms.ModelForm):
    price = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2, label="Preço")
    class Meta:
        model = StoreProduct
        fields = ("product", "price", "active")

    def __init__(self, *args, store, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["product"].queryset = Product.objects.filter(active=True).exclude(
            store_offers__store=store)


class OfferUpdateForm(forms.ModelForm):
    price = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2, label="Preço")
    class Meta:
        model = StoreProduct
        fields = ("price", "active")


class MovementForm(forms.Form):
    delta = forms.IntegerField(min_value=-2147483647, max_value=2147483647,
                               label="Quantidade (+ entrada, - saída)")
    reason = forms.CharField(max_length=250, label="Motivo")

    def clean_delta(self):
        delta = self.cleaned_data["delta"]
        if not delta:
            raise forms.ValidationError("A quantidade não pode ser zero.")
        return delta
