from django.conf import settings
from django.core.validators import RegexValidator, MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q
from .validators import validate_cnpj, validate_timezone


class FiscalEstablishment(models.Model):
    """Identidade fiscal separada de Store: cada filial tem seus próprios dados."""
    store = models.OneToOneField("stores.Store", on_delete=models.PROTECT, related_name="fiscal_identity")
    cnpj = models.CharField(max_length=14, unique=True, validators=[validate_cnpj])
    legal_name = models.CharField(max_length=200)
    state_registration = models.CharField(max_length=30, blank=True)
    uf = models.CharField(max_length=2, choices=[(x,x) for x in
        "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()])
    municipality_code = models.CharField(max_length=7, validators=[RegexValidator(r"^[0-9]{7}$")])
    timezone_name = models.CharField(max_length=64, default="America/Boa_Vista", validators=[validate_timezone])
    updated_at = models.DateTimeField(auto_now=True)


class FiscalRegimeVersion(models.Model):
    class Regime(models.TextChoices):
        SIMPLES = "simples", "Simples Nacional — IBS/CBS no DAS"
        HYBRID = "hybrid", "Simples — IBS/CBS regime regular"
        PRESUMED = "presumed", "Lucro Presumido"
        REAL = "real", "Lucro Real"
        MANUAL = "manual", "Outro / revisão necessária"

    establishment = models.ForeignKey(FiscalEstablishment, on_delete=models.PROTECT, related_name="regimes")
    valid_from = models.DateField()
    regime = models.CharField(max_length=12, choices=Regime.choices)
    suframa = models.CharField(max_length=30, blank=True)
    special_treatment = models.BooleanField(default=False, help_text="ALC, benefício regional ou operação especial: exige análise manual.")
    review_note = models.CharField(max_length=250, help_text="Origem da informação sobre o enquadramento.")
    reviewed = models.BooleanField(default=False, help_text="Revisão informada pelo usuário; não equivale à homologação.")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-valid_from",)
        constraints = [
            models.UniqueConstraint(fields=["establishment","valid_from"], name="fiscal_regime_start_unique"),
            models.CheckConstraint(condition=Q(regime__in=["simples","hybrid","presumed","real","manual"]),name="fiscal_regime_valid"),
        ]


class OfferTaxVersion(models.Model):
    class Treatment(models.TextChoices):
        STANDARD = "standard", "Padrão"
        REDUCED = "reduced", "Redução de 60%"
        ZERO = "zero", "Alíquota zero"
        MANUAL = "manual", "Pendente / tratamento especial"

    offer = models.ForeignKey("stores.StoreProduct", on_delete=models.PROTECT, related_name="tax_versions")
    valid_from = models.DateField()
    ncm = models.CharField(max_length=8, validators=[RegexValidator(r"^[0-9]{8}$")])
    gtin = models.CharField(max_length=14, blank=True, validators=[RegexValidator(r"^(?:[0-9]{8}|[0-9]{12,14})$")])
    cest = models.CharField(max_length=7, blank=True, validators=[RegexValidator(r"^[0-9]{7}$")])
    cst = models.CharField(max_length=3, blank=True, validators=[RegexValidator(r"^[0-9]{3}$")], help_text="CST IBS/CBS.")
    cclass = models.CharField(max_length=6, blank=True, validators=[RegexValidator(r"^[0-9]{6}$")], help_text="cClassTrib IBS/CBS; verificar a tabela oficial.")
    treatment = models.CharField(max_length=12, choices=Treatment.choices, default=Treatment.MANUAL)
    source = models.CharField(max_length=250, help_text="Fundamento, anexo, versão da tabela ou referência da revisão.")
    reviewed = models.BooleanField(default=False, help_text="Revisão informada pelo usuário; formato válido não confirma classificação.")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-valid_from",)
        constraints = [
            models.UniqueConstraint(fields=["offer","valid_from"], name="fiscal_offer_start_unique"),
            models.CheckConstraint(condition=Q(treatment__in=["standard","reduced","zero","manual"]),name="fiscal_treatment_valid"),
            models.CheckConstraint(condition=Q(reviewed=False)|(~Q(cst="")&~Q(cclass="")&~Q(source="")),name="fiscal_review_requires_codes"),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.reviewed and (not self.cst or not self.cclass or not self.source.strip()):
            raise ValidationError("Para marcar revisado, informe CST, cClassTrib e fonte.")
        if self.cclass and self.cst and not self.cclass.startswith(self.cst):
            raise ValidationError("O prefixo de cClassTrib deve corresponder ao CST informado.")


class TaxReference(models.Model):
    """Taxas de referência em pontos percentuais, não imposto a recolher."""
    code = models.CharField(max_length=40, primary_key=True)
    valid_from = models.DateField()
    valid_until = models.DateField()
    cbs = models.DecimalField(max_digits=7, decimal_places=4, validators=[MinValueValidator(0),MaxValueValidator(100)])
    ibs_state = models.DecimalField(max_digits=7, decimal_places=4, validators=[MinValueValidator(0),MaxValueValidator(100)])
    ibs_city = models.DecimalField(max_digits=7, decimal_places=4, validators=[MinValueValidator(0),MaxValueValidator(100)])
    source = models.URLField(max_length=500)
    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(valid_until__gte=models.F("valid_from")),name="fiscal_reference_dates"),
            models.CheckConstraint(condition=Q(cbs__gte=0, cbs__lte=100, ibs_state__gte=0, ibs_state__lte=100, ibs_city__gte=0, ibs_city__lte=100),name="fiscal_reference_rates"),
        ]


class OrderFiscalContext(models.Model):
    """Fotografia histórica de configuração. Não é documento fiscal nem apuração."""
    order = models.OneToOneField("orders.Order", on_delete=models.PROTECT, related_name="fiscal_context")
    local_date = models.DateField(null=True, blank=True)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class LineFiscalContext(models.Model):
    line = models.OneToOneField("orders.OrderLine", on_delete=models.PROTECT, related_name="fiscal_context")
    payload = models.JSONField(default=dict)


class FiscalInventorySnapshot(models.Model):
    """Registro do saldo sistêmico na data real da captura, não inventário físico."""
    store = models.ForeignKey("stores.Store", on_delete=models.PROTECT, related_name="fiscal_inventories")
    captured_at = models.DateTimeField()
    local_date = models.DateField(null=True, blank=True)
    cnpj = models.CharField(max_length=14, blank=True)
    captured_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    class Meta:
        ordering = ("-captured_at", "-pk")


class FiscalInventoryLine(models.Model):
    snapshot = models.ForeignKey(FiscalInventorySnapshot, on_delete=models.PROTECT, related_name="lines")
    offer = models.ForeignKey("stores.StoreProduct", on_delete=models.PROTECT)
    name = models.CharField(max_length=250)
    quantity = models.PositiveIntegerField()
    active = models.BooleanField()
    ncm = models.CharField(max_length=8, blank=True)
    classification_reviewed = models.BooleanField(default=False)

    class Meta:
        ordering = ("offer_id",)
        constraints = [models.UniqueConstraint(fields=["snapshot", "offer"], name="fiscal_inventory_offer_unique")]
