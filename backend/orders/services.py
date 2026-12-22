from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db import transaction

from stores.models import InventoryMovement, Store, StoreProduct
from stores.services import record_movement
from .models import Order, OrderLine

MAX_LINES = 30
MAX_QUANTITY = 999


@transaction.atomic
def checkout_web(*, store_id, request_id, basket, actor=None):
    """Pedido demonstrativo, idempotente por UUID; preço atual sempre vem do servidor."""
    previous = Order.objects.filter(request_id=request_id, store_id=store_id, channel=Order.Channel.WEB).first()
    if previous:
        return previous
    if not basket or len(basket) > MAX_LINES or any(
        type(k) is not int or type(v) is not int or k <= 0 or not 1 <= v <= MAX_QUANTITY
        for k, v in basket.items()
    ):
        raise ValidationError("Carrinho inválido ou vazio.")
    store = Store.objects.select_for_update().filter(pk=store_id, active=True, public=True).first()
    if store is None:
        raise ValidationError("Loja indisponível.")
    # O índice unique impede criar dois pedidos para o mesmo UUID, inclusive em retry.
    order, created = Order.objects.get_or_create(request_id=request_id, defaults={
        "store": store, "channel": Order.Channel.WEB, "actor": actor,
    })
    if order.store_id != store_id or order.channel != Order.Channel.WEB:
        raise ValidationError("Identificador inválido.")
    if not created:
        return order
    # Bloqueio em ordem de PK reduz deadlocks; o filtro de loja impede adulteração.
    offers = {o.pk: o for o in StoreProduct.objects.select_for_update().filter(
        pk__in=basket, store=store, active=True, product__active=True
    ).select_related("product").order_by("pk")}
    if set(offers) != set(basket):
        raise ValidationError("Produto indisponível nesta loja.")
    total = Decimal("0.00")
    for offer_id in sorted(basket):
        offer = offers[offer_id]
        quantity = basket[offer_id]
        record_movement(store_id=store_id, offer_id=offer_id, delta=-quantity,
                        reason="Pedido web " + str(order.pk), actor=actor,
                        kind=InventoryMovement.Kind.SALE)
        line = OrderLine.objects.create(order=order, offer=offer, name=offer.product.name,
                                        quantity=quantity, unit_price=offer.price)
        total += line.subtotal
    order.total = total
    order.save(update_fields=["total"])
    from fiscal.services import capture_order_context
    capture_order_context(order)
    return order
