from django.shortcuts import render
from products.models import Product


def home(request):
    products = Product.objects.filter(active=True)

    return render(
        request,
        "core/home.html",
        {
            "products": products
        }
    )

# Create your views here.
