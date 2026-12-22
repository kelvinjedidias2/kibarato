from django import forms
from .models import FiscalEstablishment, FiscalRegimeVersion, OfferTaxVersion
from .validators import normalize_cnpj, validate_cnpj


class IdentityForm(forms.ModelForm):
    cnpj = forms.CharField(max_length=18, label="CNPJ (numérico ou alfanumérico)")
    class Meta:
        model = FiscalEstablishment
        fields = ("cnpj","legal_name","state_registration","uf","municipality_code","timezone_name")
        labels = {"legal_name":"Razão social","state_registration":"Inscrição estadual",
                  "municipality_code":"Código IBGE do município","timezone_name":"Fuso horário IANA"}
    def clean_cnpj(self):
        cnpj = normalize_cnpj(self.cleaned_data["cnpj"])
        validate_cnpj(cnpj)
        return cnpj


class RegimeForm(forms.ModelForm):
    class Meta:
        model = FiscalRegimeVersion
        fields = ("valid_from","regime","suframa","special_treatment","review_note","reviewed")
        widgets = {"valid_from": forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d")}
        labels = {"valid_from":"Vigente a partir de","regime":"Regime","suframa":"Inscrição Suframa",
                  "special_treatment":"Tratamento especial","review_note":"Referência da revisão","reviewed":"Revisado para simulação"}


class ClassificationForm(forms.ModelForm):
    class Meta:
        model = OfferTaxVersion
        fields = ("valid_from","ncm","gtin","cest","cst","cclass","treatment","source","reviewed")
        widgets = {"valid_from": forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d")}
        labels = {"valid_from":"Vigente a partir de","cclass":"cClassTrib",
                  "treatment":"Tratamento de IBS/CBS","source":"Fonte / fundamento","reviewed":"Revisado para simulação"}


class SimulationForm(forms.Form):
    day = forms.DateField(label="Data da operação",widget=forms.DateInput(attrs={"type":"date"},format="%Y-%m-%d"))
    base = forms.DecimalField(label="Base de cálculo informada (R$)", min_value=0,max_digits=14,decimal_places=2)
