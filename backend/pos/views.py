from uuid import uuid4

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe

from orders.services import MAX_LINES, MAX_QUANTITY
from stores.access import visible_stores, manageable_stores
from .forms import OpeningForm, ClosingForm, SaleForm
from .models import CashSession, Payment
from .services import open_cash, close_cash, checkout_pos, cash_summary


def store_for(user, slug):
    return get_object_or_404(visible_stores(user), slug=slug, active=True)


def allowed_sessions(user, store):
    sessions = CashSession.objects.filter(store=store)
    if not manageable_stores(user).filter(pk=store.pk).exists():
        sessions = sessions.filter(operator=user)
    return sessions


@login_required
@require_http_methods(["GET", "POST"])
def home(request, slug):
    store = store_for(request.user, slug)
    form = OpeningForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            session = open_cash(store_id=store.pk, actor=request.user, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("pos-sale", slug=slug, session_id=session.pk)
    active = store.cash_sessions.filter(operator=request.user, closed_at__isnull=True).first()
    return render(request, "pos/home.html", {"store":store, "form":form, "active":active,
        "sessions":allowed_sessions(request.user, store).select_related("operator")[:50]})


def read_basket(request):
    ids, quantities = request.POST.getlist("offer"), request.POST.getlist("quantity")
    if not ids or len(ids) != len(quantities) or len(ids) > MAX_LINES:
        raise ValidationError("Carrinho inválido.")
    basket = {}
    for raw_id, raw_qty in zip(ids, quantities):
        try:
            key, qty = int(raw_id), int(raw_qty)
        except (ValueError, TypeError) as exc:
            raise ValidationError("Selecione produto e quantidade.") from exc
        if key <= 0 or not 1 <= qty <= MAX_QUANTITY or key in basket:
            raise ValidationError("Quantidade inválida ou produto repetido.")
        basket[key] = qty
    return basket


@login_required
@require_http_methods(["GET", "POST"])
def sale(request, slug, session_id):
    store = store_for(request.user, slug)
    session = get_object_or_404(store.cash_sessions, pk=session_id, operator=request.user)
    form = SaleForm(request.POST if request.method == "POST" else None, initial={"request_id":uuid4()})
    selected = []
    if request.method == "POST":
        valid = form.is_valid()
        try:
            basket = read_basket(request)
            selected = list(basket.items())
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            if valid:
                try:
                    order = checkout_pos(store_id=store.pk, session_id=session.pk, actor=request.user,
                                         basket=basket, **form.cleaned_data)
                except ValidationError as exc:
                    form.add_error(None, exc)
                else:
                    return redirect("pos-receipt", slug=slug, order_id=order.pk)
    offers = store.offers.filter(active=True, product__active=True).select_related("product").order_by("product__name", "pk")
    return render(request, "pos/sale.html", {"store":store,"session":session,"form":form,
        "offers":offers,"selected":selected})


@login_required
@require_http_methods(["GET", "POST"])
def close(request, slug, session_id):
    store = store_for(request.user, slug)
    session = get_object_or_404(store.cash_sessions, pk=session_id, operator=request.user)
    form = ClosingForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            close_cash(store_id=store.pk, session_id=session.pk, actor=request.user, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("pos-session", slug=slug, session_id=session.pk)
    return render(request,"pos/close.html",{"store":store,"session":session,"form":form})


@login_required
@require_safe
def session_detail(request, slug, session_id):
    store = store_for(request.user, slug)
    session = get_object_or_404(allowed_sessions(request.user, store), pk=session_id)
    return render(request,"pos/detail.html",{"store":store,"session":session,"summary":cash_summary(session),
        "payments":session.payments.select_related("order").order_by("-order__created_at")[:100]})


@login_required
@require_safe
def receipt(request, slug, order_id):
    store = store_for(request.user, slug)
    payment = get_object_or_404(Payment.objects.select_related("order", "session").prefetch_related("order__lines"),
        order_id=order_id, order__store=store, session__in=allowed_sessions(request.user, store))
    return render(request,"pos/receipt.html",{"store":store,"payment":payment,"order":payment.order})
