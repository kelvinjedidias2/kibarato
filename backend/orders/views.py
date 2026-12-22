import uuid
from django import forms
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_GET

from stores.access import public_stores, public_offers
from .models import Order
from .services import checkout_web, MAX_LINES, MAX_QUANTITY


class QuantityForm(forms.Form):
    quantity = forms.IntegerField(min_value=0, max_value=MAX_QUANTITY)


def _cart(request, store):
    """Cada filial possui seu próprio carrinho; não misturar lojas."""
    return request.session.get("carts", {}).get(str(store.pk), {"items": {}, "token": ""})


def _save_cart(request, store, items):
    carts = request.session.get("carts", {})
    if items:
        carts[str(store.pk)] = {"items": items, "token": str(uuid.uuid4())}
    else:
        carts.pop(str(store.pk), None)
    request.session["carts"] = carts


def _render_cart(request, store, error=None):
    cart = _cart(request, store)
    items = cart["items"]
    offers = public_offers(store).filter(pk__in=items.keys())
    rows = [{"offer": offer, "quantity": items[str(offer.pk)],
             "subtotal": offer.price * items[str(offer.pk)]} for offer in offers]
    unavailable = len(rows) != len(items)
    if unavailable:
        error = "Um produto não está disponível. Limpe o carrinho e adicione novamente."
    return render(request, "orders/cart.html", {
        "store": store, "rows": rows, "total": sum(row["subtotal"] for row in rows),
        "token": cart["token"], "error": error, "unavailable": unavailable,
    })


@require_GET
def cart(request, slug):
    return _render_cart(request, get_object_or_404(public_stores(), slug=slug))


@require_POST
def set_quantity(request, slug, offer_id):
    store = get_object_or_404(public_stores(), slug=slug)
    offer = get_object_or_404(public_offers(store), pk=offer_id)
    form = QuantityForm(request.POST)
    if not form.is_valid():
        return _render_cart(request, store, "Quantidade inválida.")
    quantity = form.cleaned_data["quantity"]
    items = _cart(request, store)["items"].copy()
    if quantity:
        if quantity > offer.stock or (str(offer.pk) not in items and len(items) >= MAX_LINES):
            return _render_cart(request, store, "Estoque insuficiente ou limite do carrinho atingido.")
        items[str(offer.pk)] = quantity
    else:
        items.pop(str(offer.pk), None)
    _save_cart(request, store, items)
    return redirect("cart", slug=slug)


@require_POST
def clear_cart(request, slug):
    store = get_object_or_404(public_stores(), slug=slug)
    _save_cart(request, store, {})
    return redirect("cart", slug=slug)


@require_POST
def finish(request, slug):
    store = get_object_or_404(public_stores(), slug=slug)
    cart_data = _cart(request, store)
    submitted = request.POST.get("token", "")
    receipts = request.session.get("receipts", {})
    # Se a mesma página de confirmação foi reenviada, não criar novo pedido.
    last = receipts.get(str(store.pk))
    if last and submitted and submitted == last["token"]:
        return redirect("receipt", slug=slug)
    if not submitted or submitted != cart_data["token"]:
        return _render_cart(request, store, "Carrinho alterado. Confira e tente novamente.")
    try:
        order = checkout_web(store_id=store.pk, request_id=uuid.UUID(submitted),
                             basket={int(k): v for k, v in cart_data["items"].items()},
                             actor=request.user if request.user.is_authenticated else None)
    except ValidationError as exc:
        return _render_cart(request, store, " ".join(exc.messages))
    receipts[str(store.pk)] = {"token": submitted, "order_id": str(order.pk)}
    request.session["receipts"] = receipts
    _save_cart(request, store, {})
    return redirect("receipt", slug=slug)


@require_GET
def receipt(request, slug):
    store = get_object_or_404(public_stores(), slug=slug)
    data = request.session.get("receipts", {}).get(str(store.pk))
    if not data:
        return redirect("cart", slug=slug)
    order = get_object_or_404(Order.objects.prefetch_related("lines"), pk=data["order_id"], store=store)
    return render(request, "orders/receipt.html", {"store": store, "order": order})
