from django.conf import settings
from django.db import models
from django.db.models import Q


class Network(models.Model):
    """Rede comercial: o proprietário administra todas as suas filiais."""
    name = models.CharField(max_length=150)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                              related_name="owned_networks")

    def __str__(self):
        return self.name


class Store(models.Model):
    network = models.ForeignKey(Network, on_delete=models.PROTECT, related_name="stores")
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=100, unique=True)
    active = models.BooleanField(default=True)
    public = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class StoreMembership(models.Model):
    class Role(models.TextChoices):
        MANAGER = "manager", "Gerente"
        CASHIER = "cashier", "Operador de caixa"

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="store_memberships")
    role = models.CharField(max_length=10, choices=Role.choices)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["store", "user"], name="unique_store_user"),
            models.CheckConstraint(condition=Q(role__in=["manager", "cashier"]),
                                   name="valid_store_role"),
        ]


class StoreProduct(models.Model):
    """O cadastro global identifica o produto; a filial controla oferta e saldo."""
    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="offers")
    product = models.ForeignKey("products.Product", on_delete=models.PROTECT,
                                related_name="store_offers")
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["store", "product"], name="unique_store_product"),
            models.CheckConstraint(condition=Q(price__gte=0), name="store_price_nonnegative"),
            models.CheckConstraint(condition=Q(stock__gte=0), name="store_stock_nonnegative"),
        ]

    def __str__(self):
        return f"{self.store} — {self.product}"


class InventoryMovement(models.Model):
    """Registro histórico: uma entrada/saída nunca altera o passado."""
    class Kind(models.TextChoices):
        OPENING = "opening", "Saldo inicial"
        ADJUSTMENT = "adjustment", "Ajuste"
        SALE = "sale", "Venda"

    offer = models.ForeignKey(StoreProduct, on_delete=models.PROTECT, related_name="movements")
    delta = models.IntegerField()
    balance_after = models.PositiveIntegerField()
    kind = models.CharField(max_length=12, choices=Kind.choices)
    reason = models.CharField(max_length=250)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                              null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-id",)
        constraints = [
            models.CheckConstraint(condition=~Q(delta=0), name="movement_nonzero"),
            models.CheckConstraint(condition=Q(balance_after__gte=0), name="movement_balance_nonnegative"),
            models.CheckConstraint(condition=Q(kind__in=["opening", "adjustment", "sale"]), name="movement_kind_valid"),
        ]
