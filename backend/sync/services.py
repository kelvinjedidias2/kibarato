import hashlib
import json
import re
from datetime import datetime, timezone as utc
from decimal import Decimal
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from orders.models import Order
from orders.services import MAX_LINES, MAX_QUANTITY
from pos.models import CashSession, Payment
from pos.services import checkout_pos, lock_store
from stores.access import visible_stores
from stores.models import StoreProduct
from .models import OfflineSubmission, SyncDevice

MAX_CENTS = 999999999999999999


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def authenticate(header):
    if not re.fullmatch(r"Bearer [A-Za-z0-9_-]{43}", header or ""):
        return None
    device = SyncDevice.objects.select_related("operator", "store").filter(
        token_digest=digest(header[7:]), active=True, store__active=True, operator__is_active=True).first()
    if device and visible_stores(device.operator).filter(pk=device.store_id).exists():
        return device
    return None


def locked_device(device):
    store = lock_store(device.store_id, device.operator)
    current = SyncDevice.objects.select_for_update().select_related("operator").filter(
        pk=device.pk, active=True, operator__is_active=True, store=store).first()
    if not current or not visible_stores(current.operator).filter(pk=store.pk).exists():
        raise ValidationError("Dispositivo sem autorização.")
    return current, store


@transaction.atomic
def snapshot(device):
    device, store = locked_device(device)
    session = CashSession.objects.filter(store=store, operator=device.operator, closed_at__isnull=True).first()
    offers = StoreProduct.objects.filter(store=store, active=True, product__active=True).select_related("product").order_by("pk")
    return {"version":1, "device_id":str(device.pk), "store_id":store.pk, "store_name":store.name,
            "operator":device.operator.get_username(), "session_id":session.pk if session else None,
            "captured_at":timezone.now().isoformat(),
            "offers":[{"id":o.pk,"name":o.product.name,"price_cents":int(o.price*100),"stock":o.stock} for o in offers]}


def integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValidationError("Número inválido.")
    return value


def normalize(payload):
    if not isinstance(payload, dict) or set(payload) != {"id","session_id","created_at","items","method","received_cents"}:
        raise ValidationError("Formato de venda inválido.")
    try:
        if not isinstance(payload["id"], str) or not isinstance(payload["created_at"], str):
            raise ValueError
        ident = str(UUID(payload["id"]))
        moment = datetime.fromisoformat(payload["created_at"])
        if moment.utcoffset() is None or len(payload["created_at"]) > 64 or not 2000 <= moment.astimezone(utc.utc).year <= 2100:
            raise ValueError
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValidationError("UUID ou data local inválido.") from exc
    session = integer(payload["session_id"],1,2**63-1)
    method = payload["method"]
    if method not in Payment.Method.values:
        raise ValidationError("Pagamento inválido.")
    items = payload["items"]
    if not isinstance(items,list) or not 1 <= len(items) <= MAX_LINES:
        raise ValidationError("Itens inválidos.")
    clean = []
    for row in items:
        if not isinstance(row,dict) or set(row)!={"offer_id","quantity","unit_cents"}:
            raise ValidationError("Item inválido.")
        clean.append({"offer_id":integer(row["offer_id"],1,2**63-1),
                      "quantity":integer(row["quantity"],1,MAX_QUANTITY),
                      "unit_cents":integer(row["unit_cents"],0,9999999999)})
    if len({r["offer_id"] for r in clean}) != len(clean):
        raise ValidationError("Produto repetido.")
    total = sum(r["quantity"]*r["unit_cents"] for r in clean)
    integer(total,0,MAX_CENTS)
    received = payload["received_cents"]
    if method == "cash":
        integer(received,total,MAX_CENTS)
    elif received is not None:
        raise ValidationError("Valor entregue só é permitido em dinheiro.")
    return {"id":ident,"session_id":session,"created_at":moment.isoformat(),"method":method,
            "received_cents":received,"items":sorted(clean,key=lambda r:r["offer_id"])}


@transaction.atomic
def submit(device, payload):
    normalized = normalize(payload)
    checksum = digest(json.dumps(normalized, sort_keys=True, separators=(",",":")))
    device, store = locked_device(device)
    previous = OfflineSubmission.objects.select_related("order").filter(order__request_id=normalized["id"]).first()
    if previous:
        if previous.device_id != device.pk or previous.payload_digest != checksum:
            raise ValidationError("Identificador já utilizado.")
        return previous.order
    # Um UUID de venda web/PDV não pode ser reapropriado como envio offline.
    if Order.objects.filter(request_id=normalized["id"]).exists():
        raise ValidationError("Identificador já utilizado.")
    items = normalized["items"]
    basket = {r["offer_id"]:r["quantity"] for r in items}
    offers = {o.pk:o for o in StoreProduct.objects.select_for_update(of=("self",)).filter(
        store=store, active=True, product__active=True, pk__in=basket).order_by("pk")}
    if set(offers) != set(basket):
        raise ValidationError("Produto indisponível nesta filial.")
    if any(int(offers[r["offer_id"]].price*100) != r["unit_cents"] for r in items):
        raise ValidationError("Preço unitário alterado; revisão humana necessária.")
    total = sum(r["quantity"]*r["unit_cents"] for r in items)
    received = normalized["received_cents"]
    order = checkout_pos(store_id=store.pk, session_id=normalized["session_id"], actor=device.operator,
                         request_id=UUID(normalized["id"]), basket=basket, method=normalized["method"],
                         expected_total=Decimal(total)/100,
                         cash_received=Decimal(received)/100 if received is not None else None)
    OfflineSubmission.objects.create(order=order, device=device, payload_digest=checksum,
                                      client_created_at=datetime.fromisoformat(normalized["created_at"]))
    return order
