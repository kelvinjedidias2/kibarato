from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from orders.models import Order
from stores.access import owned_store
from stores.models import Store
from .forms import IdentityForm, RegimeForm, ClassificationForm, SimulationForm
from .models import FiscalEstablishment
from .services import append_version, simulate


def fiscal_page(request, store, form, title):
    return render(request, "fiscal/form.html", {"store":store,"form":form,"title":title})


@login_required
def overview(request, slug):
    store = owned_store(request.user, slug)
    identity = FiscalEstablishment.objects.filter(store=store).first()
    return render(request,"fiscal/overview.html",{"store":store,"identity":identity,
        "regimes":identity.regimes.select_related("created_by") if identity else [],
        "offers":store.offers.select_related("product").prefetch_related("tax_versions"),
        "orders":store.orders.filter(fiscal_context__isnull=False).order_by("-created_at")[:25]})


@login_required
@require_http_methods(["GET","POST"])
def identity(request, slug):
    store = owned_store(request.user, slug)
    instance = FiscalEstablishment.objects.filter(store=store).first()
    form = IdentityForm(request.POST if request.method == "POST" else None, instance=instance)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                Store.objects.select_for_update().get(pk=store.pk)
                obj = form.save(commit=False)
                obj.store = store
                obj.full_clean()
                obj.save()
        except (ValidationError,IntegrityError):
            form.add_error(None,"Dados fiscais inválidos ou CNPJ já em uso.")
        else:
            return redirect("fiscal-overview",slug=slug)
    return fiscal_page(request,store,form,"Identidade fiscal")


@login_required
@require_http_methods(["GET","POST"])
def regime(request, slug):
    store = owned_store(request.user, slug)
    identity = get_object_or_404(FiscalEstablishment, store=store)
    form = RegimeForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.establishment = identity
        obj.created_by = request.user
        try:
            append_version(obj,store.pk,identity.regimes.all())
        except (ValidationError,IntegrityError) as exc:
            form.add_error(None, " ".join(exc.messages) if isinstance(exc,ValidationError) else "Vigência duplicada.")
        else:
            return redirect("fiscal-overview",slug=slug)
    return fiscal_page(request,store,form,"Nova versão de regime")


@login_required
@require_http_methods(["GET","POST"])
def classification(request, slug, offer_id):
    store = owned_store(request.user, slug)
    offer = get_object_or_404(store.offers, pk=offer_id)
    form = ClassificationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.offer = offer
        obj.created_by = request.user
        try:
            append_version(obj,store.pk,offer.tax_versions.all())
        except (ValidationError,IntegrityError) as exc:
            form.add_error(None," ".join(exc.messages) if isinstance(exc,ValidationError) else "Vigência duplicada.")
        else:
            return redirect("fiscal-overview",slug=slug)
    return fiscal_page(request,store,form,"Classificação: "+offer.product.name)


@login_required
@require_http_methods(["GET","POST"])
def simulation(request, slug, offer_id):
    store = owned_store(request.user, slug)
    offer = get_object_or_404(store.offers,pk=offer_id)
    form = SimulationForm(request.POST if request.method == "POST" else None)
    result = None
    if request.method == "POST" and form.is_valid():
        try:
            result=simulate(store=store,offer=offer,**form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None,exc)
    return render(request,"fiscal/simulation.html",{"store":store,"offer":offer,"form":form,"result":result})


@login_required
def order_context(request, slug, order_id):
    store=owned_store(request.user,slug)
    order=get_object_or_404(Order.objects.select_related("fiscal_context").prefetch_related("lines__fiscal_context"),
                           store=store,pk=order_id,fiscal_context__isnull=False)
    return render(request,"fiscal/context.html",{"store":store,"order":order})


@login_required
@require_http_methods(["GET", "POST"])
def inventory(request, slug):
    from .services import capture_inventory
    store = owned_store(request.user, slug)
    if request.method == "POST":
        capture_inventory(store_id=store.pk, actor=request.user)
        return redirect("fiscal-inventory", slug=slug)
    return render(request, "fiscal/inventory.html", {"store": store,
        "snapshots": store.fiscal_inventories.all()[:50]})


def csv_safe(value):
    """Evitar interpretação de nomes fornecidos por usuários como fórmulas."""
    value = str(value)
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")) else value


@login_required
@require_http_methods(["GET"])
def inventory_csv(request, slug, snapshot_id):
    import csv
    from django.http import HttpResponse
    store = owned_store(request.user, slug)
    snapshot = get_object_or_404(store.fiscal_inventories, pk=snapshot_id)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="inventario-{snapshot.pk}.csv"'
    response["Cache-Control"] = "private, no-store"
    writer = csv.writer(response)
    writer.writerow(["captura_utc", "data_local", "cnpj", "oferta_id", "produto", "saldo_sistemico",
                     "oferta_ativa", "ncm", "classificacao_revisada", "custo_unitario", "documento_entrada", "status"])
    for line in snapshot.lines.iterator():
        writer.writerow([snapshot.captured_at.isoformat(), snapshot.local_date or "", snapshot.cnpj,
                         line.offer_id, csv_safe(line.name), line.quantity, int(line.active),
                         line.ncm, int(line.classification_reviewed), "", "", "PENDENTE_CONFERENCIA"])
    return response
