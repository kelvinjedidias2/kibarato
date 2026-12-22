from django.db.models import Q
from django.shortcuts import get_object_or_404

from .models import Store, StoreProduct


def visible_stores(user):
    """Sempre aplicar o escopo antes de buscar IDs vindos do navegador."""
    if not user.is_authenticated or not user.is_active:
        return Store.objects.none()
    if user.is_superuser:
        return Store.objects.all()
    return Store.objects.filter(
        Q(network__owner=user) | Q(memberships__user=user, memberships__active=True, active=True)
    ).distinct()


def manageable_stores(user):
    """Consulta reutilizável: só dono, superusuário ou gerente ativo."""
    if not user.is_authenticated or not user.is_active:
        return Store.objects.none()
    if user.is_superuser:
        return Store.objects.all()
    return Store.objects.filter(
        Q(network__owner=user)
        | Q(memberships__user=user, memberships__active=True,
            memberships__role="manager", active=True)
    ).distinct()


def managed_store(user, slug):
    return get_object_or_404(manageable_stores(user), slug=slug)


def public_stores():
    return Store.objects.filter(active=True, public=True)


def public_offers(store):
    """Não usa o preço ou estoque legado (que não pertence a uma filial)."""
    return StoreProduct.objects.filter(
        store=store, store__active=True, store__public=True,
        active=True, product__active=True,
    ).select_related("product", "product__category")


def owned_store(user, slug):
    """Somente o dono da rede (ou administrador técnico) gerencia funcionários."""
    qs = Store.objects.none()
    if user.is_authenticated and user.is_active:
        qs = Store.objects.all() if user.is_superuser else Store.objects.filter(network__owner=user)
    return get_object_or_404(qs, slug=slug)
