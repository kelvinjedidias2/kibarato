from django import forms
from .models import Payment


class OpeningForm(forms.Form):
    opening_cash = forms.DecimalField(label="Fundo de caixa (R$)", min_value=0, max_digits=18, decimal_places=2)


class ClosingForm(forms.Form):
    counted_cash = forms.DecimalField(label="Dinheiro contado (R$)", min_value=0, max_digits=18, decimal_places=2)


class SaleForm(forms.Form):
    request_id = forms.UUIDField(widget=forms.HiddenInput)
    method = forms.ChoiceField(label="Forma de pagamento", choices=Payment.Method.choices)
    expected_total = forms.DecimalField(label="Total confirmado (R$)", min_value=0, max_digits=18, decimal_places=2)
    cash_received = forms.DecimalField(label="Dinheiro entregue (R$)", min_value=0, max_digits=18, decimal_places=2, required=False)
