from django.contrib import admin
from stores.admin import PlatformOnlyAdmin
from .models import Category, Product


@admin.register(Category)
class CategoryAdmin(PlatformOnlyAdmin):
    list_display = ("id", "name")


@admin.register(Product)
class ProductAdmin(PlatformOnlyAdmin):
    list_display = (
        "id",
        "name",
        "category",
        "price",
        "stock",
        "active",
    )

    list_filter = (
        "active",
        "category",
    )

    search_fields = (
        "name",
    )
