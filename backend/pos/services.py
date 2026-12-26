"""O servidor controla preço, sessão, permissões e estoque em uma transação."""
from decimal import Decimal, InvalidOperation
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from fiscal.services import capture_order_context
from orders.models import Order, OrderLine
from orders.services import MAX_LINES, MAX_QUANTITY
from stores.access import visible_stores
from stores.models import InventoryMovement, Store, StoreProduct
from stores.services import record_movement
from .models import CashSession, Payment

ZERO = Decimal("0.00")
MAX_MONEY = Decimal("9999999999999999.99")


def money(value):
    if not isinstance(value, Decimal) or not value.is_finite() or not ZERO <= value <= MAX_MONEY:
        raise ValidationError("Valor monetário inválido.")
    try:
        result = value.quantize(Decimal("0.01"))
    except InvalidOperation as exc:
        raise ValidationError("Valor monetário inválido.") from exc
    if result != value:
        raise ValidationError("Informe no máximo duas casas decimais.")
    return result


def lock_store(store_id, actor):
    # Mesmo lock utilizado por vendas web e inventário fiscal.
    store = Store.objects.select_for_update().filter(pk=store_id, active=True).first()
    if not store or not visible_stores(actor).filter(pk=store_id).exists():
        raise ValidationError("Filial indisponível ou acesso negado.")
    return store


def lock_session(store, actor, session_id):
    session = CashSession.objects.select_for_update().filter(pk=session_id, store=store, operator=actor).first()
    if not session:
        raise ValidationError("Caixa indisponível ou acesso negado.")
    return session


@transaction.atomic
def open_cash(*, store_id, actor, opening_cash):
    opening_cash = money(opening_cash)
    store = lock_store(store_id, actor)
    if CashSession.objects.filter(store=store, operator=actor, closed_at__isnull=True).exists():
        raise ValidationError("Já existe caixa aberto nesta filial para este operador.")
    return CashSession.objects.create(store=store, operator=actor, opening_cash=opening_cash)


def cash_summary(session):
    rows = session.payments.values("method").annotate(total=Sum("order__total"))
    totals = {row["method"]: row["total"] for row in rows}
    return {"cash": totals.get("cash", ZERO), "pix": totals.get("pix", ZERO),
            "card": totals.get("card", ZERO), "total": sum(totals.values(), ZERO),
            "expected": session.opening_cash + totals.get("cash", ZERO)}


@transaction.atomic
def close_cash(*, store_id, session_id, actor, counted_cash):
    counted_cash = money(counted_cash)
    store = lock_store(store_id, actor)
    session = lock_session(store, actor, session_id)
    if session.closed_at:
        raise ValidationError("Caixa já encerrado.")
    session.expected_cash = money(cash_summary(session)["expected"])
    session.counted_cash = counted_cash
    session.closed_at = timezone.now()
    session.save(update_fields=["expected_cash", "counted_cash", "closed_at"])
    return session


@transaction.atomic
def checkout_pos(*, store_id, session_id, actor, request_id, basket, method, expected_total, cash_received=None):
    if not isinstance(request_id, UUID) or not basket or len(basket) > MAX_LINES or any(
        type(k) is not int or type(v) is not int or k <= 0 or not 1 <= v <= MAX_QUANTITY
        for k, v in basket.items()
    ):
        raise ValidationError("Carrinho inválido.")
    if method not in Payment.Method.values:
        raise ValidationError("Forma de pagamento inválida.")
    expected_total = money(expected_total)
    if method == Payment.Method.CASH:
        cash_received = money(cash_received)
    elif cash_received is not None:
        raise ValidationError("Valor entregue só se aplica a dinheiro.")
    store = lock_store(store_id, actor)
    session = lock_session(store, actor, session_id)
    # Repetir uma solicitação bem-sucedida não duplica venda, inclusive após fechamento.
    # Uma chave reaproveitada com outro operador, sessão ou payload é recusada.
    previous = Order.objects.filter(request_id=request_id).first()
    if previous:
        payment = Payment.objects.filter(order=previous, session=session).first()
        if (previous.store_id != store_id or previous.actor_id != actor.pk or previous.channel != Order.Channel.POS
            or not payment or payment.method != method or previous.total != expected_total
            or (method == Payment.Method.CASH and payment.received != cash_received)
            or dict(previous.lines.values_list("offer_id", "quantity")) != basket):
            raise ValidationError("Identificador de venda já utilizado.")
        return previous
    if session.closed_at:
        raise ValidationError("Abra um novo caixa para vender.")
    order, created = Order.objects.get_or_create(request_id=request_id, defaults={
        "store": store, "actor": actor, "channel": Order.Channel.POS})
    if not created:
        # Corrida entre filiais/canais com mesmo UUID: nunca anexar a venda alheia.
        raise ValidationError("Identificador de venda já utilizado.")
    offers = {o.pk: o for o in StoreProduct.objects.select_for_update(of=("self",)).filter(
        store=store, pk__in=basket, active=True, product__active=True
    ).select_related("product").order_by("pk")}
    if set(offers) != set(basket):
        raise ValidationError("Produto indisponível nesta filial.")
    total = money(sum((offers[k].price * qty for k, qty in basket.items()), ZERO))
    if total != expected_total:
        raise ValidationError("O preço mudou. Confira o total atual e confirme novamente.")
    received = cash_received if method == Payment.Method.CASH else total
    if received < total:
        raise ValidationError("Dinheiro entregue insuficiente.")
    if method == Payment.Method.CASH:
        money(cash_summary(session)["expected"] + total)
    for key in sorted(basket):
        offer = offers[key]
        record_movement(store_id=store.pk, offer_id=offer.pk, delta=-basket[key],
                        kind=InventoryMovement.Kind.SALE, reason="Venda PDV " + str(order.pk), actor=actor)
        OrderLine.objects.create(order=order, offer=offer, name=offer.product.name,
                                 quantity=basket[key], unit_price=offer.price)
    order.total = total
    order.save(update_fields=["total"])
    Payment.objects.create(order=order, session=session, method=method, received=received, change=received-total)
    capture_order_context(order)
    return order
