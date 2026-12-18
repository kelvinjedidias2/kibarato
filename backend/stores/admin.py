from django.contrib import admin

from .models import Network, Store, StoreMembership, StoreProduct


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
