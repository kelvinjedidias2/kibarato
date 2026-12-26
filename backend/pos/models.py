"""Caixa físico demonstrativo. Nenhum pagamento é processado por este app."""
from django.conf import settings
from django.db import models
from django.db.models import Q, F


class CashSession(models.Model):
    store = models.ForeignKey("stores.Store", on_delete=models.PROTECT, related_name="cash_sessions")
    operator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    opened_at = models.DateTimeField(auto_now_add=True)
    opening_cash = models.DecimalField(max_digits=18, decimal_places=2)
    closed_at = models.DateTimeField(null=True, blank=True)
    expected_cash = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    counted_cash = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)

    @property
    def difference(self):
        if self.closed_at:
            return self.counted_cash - self.expected_cash
        return None

    class Meta:
        ordering = ("-opened_at",)
        constraints = [
            models.UniqueConstraint(fields=["store", "operator"], condition=Q(closed_at__isnull=True),
                                    name="pos_one_open_per_operator"),
            models.CheckConstraint(condition=Q(opening_cash__gte=0), name="pos_opening_nonnegative"),
            models.CheckConstraint(condition=(
                Q(closed_at__isnull=True, expected_cash__isnull=True, counted_cash__isnull=True)
                | Q(closed_at__isnull=False, expected_cash__isnull=False, counted_cash__isnull=False,
                    closed_at__gte=F("opened_at"), expected_cash__gte=0, counted_cash__gte=0)),
                name="pos_close_consistent"),
        ]


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Dinheiro"
        PIX = "pix", "Pix (registro manual)"
        CARD = "card", "Cartão (registro manual)"

    order = models.OneToOneField("orders.Order", on_delete=models.PROTECT, related_name="pos_payment")
    session = models.ForeignKey(CashSession, on_delete=models.PROTECT, related_name="payments")
    method = models.CharField(max_length=8, choices=Method.choices)
    received = models.DecimalField(max_digits=18, decimal_places=2)
    change = models.DecimalField(max_digits=18, decimal_places=2)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(method__in=["cash", "pix", "card"]), name="pos_payment_method_valid"),
            models.CheckConstraint(condition=Q(received__gte=0, change__gte=0) & Q(received__gte=F("change")),
                                   name="pos_payment_amounts_valid"),
            models.CheckConstraint(condition=Q(method="cash") | Q(change=0), name="pos_cash_only_change"),
        ]
