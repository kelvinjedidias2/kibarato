from django.contrib import admin
from django.db import transaction

from .models import Network, Store, StoreMembership, StoreProduct, InventoryMovement


class PlatformOnlyAdmin(admin.ModelAdmin):
    """Admin global é reservado à equipe da plataforma, não ao lojista."""
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Network)
class NetworkAdmin(PlatformOnlyAdmin):
    list_display = ("name", "owner")


@admin.register(Store)
class StoreAdmin(PlatformOnlyAdmin):
    list_display = ("name", "network", "active", "public")


@admin.register(StoreMembership)
class StoreMembershipAdmin(PlatformOnlyAdmin):
    list_display = ("store", "user", "role", "active")


@admin.register(StoreProduct)
class StoreProductAdmin(PlatformOnlyAdmin):
    list_display = ("store", "product", "price", "stock", "active")
    list_filter = ("store", "active")


    # Admin global não é uma rota alternativa para alterar o saldo.
    readonly_fields = ("stock",)

    def get_readonly_fields(self, request, obj=None):
        return ("stock", "store", "product") if obj else ("stock",)

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            Store.objects.select_for_update().get(pk=obj.store_id)
            if change:
                obj.save(update_fields=["price", "active"])
            else:
                super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InventoryMovement)
class MovementAdmin(PlatformOnlyAdmin):
    list_display = ("offer", "kind", "delta", "balance_after", "created_at")
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
