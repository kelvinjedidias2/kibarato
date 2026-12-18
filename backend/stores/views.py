from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .access import managed_store, visible_stores
from .forms import StoreForm
from .models import Network


@login_required
def dashboard(request):
    return render(request, "stores/dashboard.html", {
        "stores": visible_stores(request.user).select_related("network"),
        "networks": Network.objects.filter(owner=request.user),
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
