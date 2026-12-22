from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from .models import InventoryMovement, Store, StoreProduct

MAX_STOCK = 2_147_483_647


@transaction.atomic
def record_movement(*, store_id, offer_id, delta, reason, actor=None,
                    kind=InventoryMovement.Kind.ADJUSTMENT):
    """Saldo e histórico são gravados juntos. Nunca aceitar uma oferta de outra filial."""
    if type(delta) is not int or not delta or abs(delta) > MAX_STOCK:
        raise ValidationError("Informe uma quantidade inteira diferente de zero e dentro do limite.")
    if not reason.strip() or len(reason) > 250:
        raise ValidationError("Informe um motivo de até 250 caracteres.")
    if kind not in InventoryMovement.Kind.values:
        raise ValidationError("Tipo de movimentação inválido.")
    # O bloqueio serializa alterações no PostgreSQL; o UPDATE condicional também
    # impede saldo negativo/overflow, sem depender de valores lidos no navegador.
    Store.objects.select_for_update().get(pk=store_id)
    offer = StoreProduct.objects.select_for_update().get(pk=offer_id, store_id=store_id)
    if not 0 <= offer.stock + delta <= MAX_STOCK:
        raise ValidationError("Saldo insuficiente ou acima do limite permitido.")
    updated = StoreProduct.objects.filter(pk=offer.pk, stock=offer.stock).update(stock=F("stock") + delta)
    if updated != 1:
        raise ValidationError("O saldo mudou. Tente novamente.")
    return InventoryMovement.objects.create(
        offer=offer, delta=delta, balance_after=offer.stock + delta,
        kind=kind, reason=reason, actor=actor,
    )
