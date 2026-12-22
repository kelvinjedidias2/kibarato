import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q


class Order(models.Model):
    class Channel(models.TextChoices):
        WEB = "web", "E-commerce"
        POS = "pos", "PDV"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    store = models.ForeignKey("stores.Store", on_delete=models.PROTECT, related_name="orders")
    request_id = models.UUIDField(unique=True, editable=False)
    channel = models.CharField(max_length=8, choices=Channel.choices, default=Channel.WEB)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    total = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=["store", "-created_at"], name="order_store_date")]
        constraints = [models.CheckConstraint(condition=Q(total__gte=0), name="order_total_nonnegative")]


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="lines")
    offer = models.ForeignKey("stores.StoreProduct", on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    @property
    def subtotal(self):
        return self.unit_price * self.quantity

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["order", "offer"], name="order_unique_offer"),
            models.CheckConstraint(condition=Q(quantity__gt=0), name="order_line_positive_quantity"),
            models.CheckConstraint(condition=Q(unit_price__gte=0), name="order_line_nonnegative_price"),
        ]
