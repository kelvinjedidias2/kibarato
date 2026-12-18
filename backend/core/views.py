from django.shortcuts import get_object_or_404, render
from stores.access import public_offers, public_stores


def home(request):
    return render(request, "core/home.html", {"stores": public_stores().select_related("network")})


def store_catalog(request, slug):
    store = get_object_or_404(public_stores(), slug=slug)
    offers = public_offers(store)
    query = request.GET.get("q", "").strip()[:100]
    if query:
        offers = offers.filter(product__name__icontains=query)
    return render(request, "core/catalog.html", {"store": store, "offers": offers, "q": query})
