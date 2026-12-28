from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Sum
from django.utils import timezone
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .access import manageable_stores, managed_store, visible_stores
from .forms import StoreForm
from .models import Network


@login_required
def dashboard(request):
    from orders.models import Order
    period = request.GET.get("period", "7")
    if period not in {"1", "7", "30", "all"}:
        period = "7"
    manageable = manageable_stores(request.user)
    orders = Order.objects.filter(store__in=manageable)
    if period != "all":
        orders = orders.filter(created_at__gte=timezone.now() - timedelta(days=int(period)))
    # Agregar pedidos e ofertas separadamente evita a multiplicação de linhas
    # que ocorreria com dois JOINs 1:N no mesmo GROUP BY.
    sales = {row["store_id"]: row for row in orders.values("store_id").annotate(
        orders=Count("id"), revenue=Sum("total"))}
    stock = {row["store_id"]: row for row in StoreProduct.objects.filter(
        store__in=manageable, active=True, product__active=True
    ).values("store_id").annotate(units=Sum("stock"), products=Count("id"))}
    stores = list(visible_stores(request.user).select_related("network").order_by("name"))
    managed_ids = set(manageable.values_list("id", flat=True))
    rows = []
    for store in stores:
        if store.pk in managed_ids:
            rows.append({"store":store, "can_manage":True,
                "orders":sales.get(store.pk, {}).get("orders", 0),
                "revenue":sales.get(store.pk, {}).get("revenue") or Decimal("0.00"),
                "units":stock.get(store.pk, {}).get("units") or 0,
                "products":stock.get(store.pk, {}).get("products", 0)})
        else:
            rows.append({"store":store, "can_manage":False})
    return render(request, "stores/dashboard.html", {
        "stores":stores, "rows":rows, "networks":Network.objects.filter(owner=request.user),
        "period":period, "total_orders":sum(row["orders"] for row in sales.values()),
        "total_revenue":sum((row["revenue"] for row in sales.values()), Decimal("0.00")),
        "total_units":sum(row["units"] or 0 for row in stock.values()),
        "has_managed_stores":bool(managed_ids),
    })


@login_required
@require_http_methods(["GET", "POST"])
def create_store(request, network_id):
    # A rede nunca vem de um campo editável do formulário.
    network = get_object_or_404(Network, pk=network_id, owner=request.user)
    form = StoreForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        store = form.save(commit=False)
        store.network = network
        store.save()
        return redirect("management-dashboard")
    return render(request, "stores/create.html", {"form": form, "network": network})


@login_required
def inventory(request, slug):
    store = managed_store(request.user, slug)
    return render(request, "stores/inventory.html", {
        "store": store,
        "offers": store.offers.select_related("product"),
    })


from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from .access import owned_store
from .forms import EmployeeForm, MembershipForm, OfferCreateForm, OfferUpdateForm, MovementForm
from .models import Store, StoreMembership, StoreProduct
from .services import record_movement


def _form_page(request, store, form, title):
    return render(request, "stores/form.html", {"store": store, "form": form, "title": title})


@login_required
def employees(request, slug):
    store = owned_store(request.user, slug)
    return render(request, "stores/employees.html", {"store": store,
        "memberships": store.memberships.select_related("user").order_by("user__username")})


@login_required
@require_http_methods(["GET", "POST"])
def create_employee(request, slug):
    store = owned_store(request.user, slug)
    form = EmployeeForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
                StoreMembership.objects.create(store=store, user=user, role=form.cleaned_data["role"])
        except IntegrityError:
            form.add_error(None, "Não foi possível criar a conta. Escolha outro nome de usuário.")
        else:
            return redirect("store-employees", slug=store.slug)
    return _form_page(request, store, form, "Criar funcionário")


@login_required
@require_http_methods(["GET", "POST"])
def edit_employee(request, slug, membership_id):
    store = owned_store(request.user, slug)
    membership = get_object_or_404(store.memberships, pk=membership_id)
    form = MembershipForm(request.POST if request.method == "POST" else None, instance=membership)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            Store.objects.select_for_update().get(pk=store.pk)
            form.save(commit=False).save(update_fields=["role", "active"])
        return redirect("store-employees", slug=store.slug)
    return _form_page(request, store, form, "Editar acesso do funcionário")


@login_required
@require_http_methods(["GET", "POST"])
def create_offer(request, slug):
    store = managed_store(request.user, slug)
    form = OfferCreateForm(request.POST if request.method == "POST" else None, store=store)
    if request.method == "POST" and form.is_valid():
        offer = form.save(commit=False)
        offer.store = store
        try:
            with transaction.atomic():
                Store.objects.select_for_update().get(pk=store.pk)
                offer.save()
        except IntegrityError:
            form.add_error(None, "Oferta duplicada ou inválida.")
        else:
            return redirect("store-inventory", slug=store.slug)
    return _form_page(request, store, form, "Cadastrar oferta")


@login_required
@require_http_methods(["GET", "POST"])
def edit_offer(request, slug, offer_id):
    store = managed_store(request.user, slug)
    offer = get_object_or_404(store.offers, pk=offer_id)
    form = OfferUpdateForm(request.POST if request.method == "POST" else None, instance=offer)
    if request.method == "POST" and form.is_valid():
        # Não sobrescrever o saldo que outro caixa pode ter alterado.
        with transaction.atomic():
            Store.objects.select_for_update().get(pk=store.pk)
            form.save(commit=False).save(update_fields=["price", "active"])
        return redirect("store-inventory", slug=store.slug)
    return _form_page(request, store, form, "Editar oferta")


@login_required
@require_http_methods(["GET", "POST"])
def adjust_stock(request, slug, offer_id):
    store = managed_store(request.user, slug)
    offer = get_object_or_404(store.offers, pk=offer_id)
    form = MovementForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            record_movement(store_id=store.pk, offer_id=offer.pk,
                            actor=request.user, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("store-inventory", slug=store.slug)
    return _form_page(request, store, form, "Movimentar estoque: " + offer.product.name)


@login_required
def movement_history(request, slug, offer_id):
    store = managed_store(request.user, slug)
    offer = get_object_or_404(store.offers, pk=offer_id)
    return render(request, "stores/movements.html", {"store": store, "offer": offer,
        "movements": offer.movements.select_related("actor")[:100]})


@login_required
def store_orders(request, slug):
    store = managed_store(request.user, slug)
    return render(request, "stores/orders.html", {"store": store,
        "orders": store.orders.prefetch_related("lines")[:100]})
